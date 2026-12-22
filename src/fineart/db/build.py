"""Build the project database from the raw downloads.

Usage, from the repository root:

    uv run python -I -m fineart.db.build

What it does, in order:

1. Converts each raw CSV to UTF-8 in data/interim/, counting records with
   Python's csv module as an independent cross-check.
2. Loads the reference mappings (src/fineart/db/seeds/*.csv), the raw files and
   the macroeconomic series (consumer prices, exchange rates, interest rates)
   into a fresh DuckDB database.
3. Maps each source onto a shared staging layout (src/fineart/db/sql/1*-3*.sql).
4. Stops with a clear message if any raw value has no mapping. Nothing is ever
   dropped or guessed silently.
5. Assembles the core tables (sql/90_assemble.sql) and runs integrity checks.
6. Derives the Phase 2 tables (sql/derive/*.sql), such as cleaned auction-house
   names, dollar values, hammer prices, repeat sales, artist track records and the
   tables the models train on, and checks them. The core tables keep the facts as
   recorded; derived tables hold the judgements, each with its rule in a seed file
   or SQL comment.
7. Writes reports/db_build_summary.md (aggregates only, safe to commit).

The database is built in a temporary file and only replaces
data/processed/fineart.duckdb once every check has passed.
"""

from __future__ import annotations

import argparse
import csv
import io
import itertools
import os
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import pandas as pd

from fineart.ingest.sources import get_source
from fineart.paths import DB, INTERIM, RAW, REPORTS

HERE = Path(__file__).parent
SQL_DIR = HERE / "sql"
DERIVE_DIR = SQL_DIR / "derive"
SEED_DIR = HERE / "seeds"


@dataclass(frozen=True)
class RawTable:
    table: str  # name of the temporary table in DuckDB
    source_id: str  # key in fineart.ingest.sources
    file: str
    encoding: str
    channel: str  # "auction" or "dealer"


RAW_TABLES = (
    RawTable("raw_lee", "lee2024_figshare", "transactions.csv", "cp1252", "auction"),
    RawTable("raw_goupil", "getty_goupil", "goupil.csv", "utf-8-sig", "dealer"),
    RawTable("raw_knoedler", "getty_knoedler", "knoedler.csv", "utf-8-sig", "dealer"),
)


# Macroeconomic inputs (stage phase2 of the downloader).
JST_FILE = ("jst_macrohistory", "JSTdatasetR6.xlsx")
JST_COLUMNS = [
    "iso", "year", "cpi", "xrusd", "stir", "ltrate", "eq_tr", "bond_tr", "housing_tr", "safe_tr",
]  # fmt: skip
FRED_CPI_FILE = ("fred_cpi", "CPIAUCNS.csv")


class BuildError(RuntimeError):
    """A check failed. The message says what to fix."""


@dataclass
class BuildResult:
    db_path: Path
    csv_records: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- helpers


def sql_path(path: Path) -> str:
    """A file path as a SQL string literal."""
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def run_sql_file(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    con.execute(path.read_text(encoding="utf-8"))


def scalar(con: duckdb.DuckDBPyConnection, sql: str) -> object:
    return con.execute(sql).fetchone()[0]


def to_utf8(src: Path, dst: Path, encoding: str) -> int:
    """Re-encode src as UTF-8 (no byte-order mark) and return its number of CSV records."""
    text = src.read_bytes().decode(encoding)  # strict: fails loudly on bad bytes
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8", newline="")
    return sum(1 for _ in csv.reader(io.StringIO(text, newline=""))) - 1  # minus the header


# ---------------------------------------------------------------- build steps


def load_inputs(
    con: duckdb.DuckDBPyConnection, raw_dir: Path, work_dir: Path, result: BuildResult
) -> None:
    run_sql_file(con, HERE / "schema.sql")

    for seed in sorted(SEED_DIR.glob("*.csv")):
        con.execute(
            f"CREATE TABLE ref_{seed.stem} AS "
            f"SELECT * FROM read_csv({sql_path(seed)}, header = true, all_varchar = true)"
        )

    for raw in RAW_TABLES:
        src = raw_dir / raw.source_id / raw.file
        if not src.exists():
            raise BuildError(
                f"Missing {src}. Download it first:\n"
                "  uv run python -m fineart.ingest.download --stage phase1"
            )
        utf8 = work_dir / raw.source_id / raw.file
        result.csv_records[raw.table] = to_utf8(src, utf8, raw.encoding)
        con.execute(
            f"CREATE TEMP TABLE {raw.table} AS "
            f"SELECT * FROM read_csv({sql_path(utf8)}, header = true, all_varchar = true, "
            "delim = ',', quote = '\"', escape = '\"')"
        )

        info = get_source(raw.source_id)
        con.execute(
            "INSERT INTO source VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                info.key,
                info.title,
                info.licence,
                info.citation,
                info.landing_page,
                info.wing,
                raw.channel,
            ],
        )

    load_macro(con, raw_dir)


def load_macro(con: duckdb.DuckDBPyConnection, raw_dir: Path) -> None:
    """Load the JST macro panel and the US CPI as temporary raw tables."""
    jst, fred = raw_dir.joinpath(*JST_FILE), raw_dir.joinpath(*FRED_CPI_FILE)
    for path in (jst, fred):
        if not path.exists():
            raise BuildError(
                f"Missing {path}. Download it first:\n"
                "  uv run python -m fineart.ingest.download --stage phase2"
            )
    panel = pd.read_excel(jst, usecols=JST_COLUMNS)  # noqa: F841 (read by DuckDB below)
    con.execute("CREATE TEMP TABLE raw_jst AS SELECT * FROM panel")
    con.execute(
        "CREATE TEMP TABLE raw_fred_cpi AS "
        "SELECT observation_date::DATE AS month, nullif(trim(CPIAUCNS), '')::DOUBLE AS cpi "
        f"FROM read_csv({sql_path(fred)}, header = true, all_varchar = true)"
    )


UNMAPPED_CHECKS = {
    "object types with no object_category_map.csv entry": """
        SELECT s.source_id, s.object_type_key AS raw_key, count(*) AS n
        FROM stg s
        ANTI JOIN ref_object_category_map c
            ON c.source_id = s.source_id AND c.raw_key = s.object_type_key
        GROUP BY ALL ORDER BY n DESC""",
    "outcomes with no outcome_map.csv entry": """
        SELECT s.source_id, s.outcome_key AS raw_key, count(*) AS n
        FROM stg s
        ANTI JOIN ref_outcome_map o ON o.source_id = s.source_id AND o.raw_key = s.outcome_key
        GROUP BY ALL ORDER BY n DESC""",
    "currencies with no currency_map.csv entry": """
        SELECT fold(raw) AS raw_key, count(*) AS n
        FROM (SELECT price_currency_raw AS raw FROM stg
              UNION ALL SELECT cost_currency_raw FROM stg)
        WHERE raw IS NOT NULL
          AND NOT regexp_full_match(trim(raw), '[A-Z]{3}')
          AND fold(raw) NOT IN (SELECT raw_key FROM ref_currency_map)
        GROUP BY ALL ORDER BY n DESC""",
    "object categories with no category_scope.csv entry": """
        SELECT DISTINCT object_category AS raw_key
        FROM ref_object_category_map
        WHERE object_category NOT IN (SELECT object_category FROM ref_category_scope)""",
}


def check_mappings(con: duckdb.DuckDBPyConnection) -> None:
    """Refuse to continue if any raw value has no mapping."""
    problems = []
    for label, sql in UNMAPPED_CHECKS.items():
        rows = con.execute(sql).fetchall()
        if rows:
            listed = "\n".join(f"    {row}" for row in rows[:20])
            problems.append(f"  {label}:\n{listed}")
    if problems:
        raise BuildError(
            "Unmapped raw values. Add them to src/fineart/db/seeds/ and rebuild.\n"
            + "\n".join(problems)
        )


def check_integrity(con: duckdb.DuckDBPyConnection, result: BuildResult) -> None:
    """Checks that must pass for the database to be published."""
    errors = []

    for raw in RAW_TABLES:
        in_csv = result.csv_records[raw.table]
        in_duckdb = scalar(con, f"SELECT count(*) FROM {raw.table}")
        in_event = scalar(con, f"SELECT count(*) FROM event WHERE source_id = '{raw.source_id}'")
        if not in_csv == in_duckdb == in_event:
            errors.append(
                f"{raw.source_id}: {in_csv:,} CSV records, {in_duckdb:,} loaded, "
                f"{in_event:,} events. These must be equal."
            )

    orphans = scalar(con, "SELECT count(*) FROM artwork ANTI JOIN event USING (artwork_id)")
    if orphans:
        errors.append(f"{orphans:,} artworks have no event.")

    weak_codes = con.execute(
        "SELECT code, currency, n_lots, agreement FROM ref_lee_est_currency "
        "WHERE n_lots >= 20 AND agreement < 0.99"
    ).fetchall()
    if weak_codes:
        errors.append(f"Lee est_currency codes with under 99% agreement: {weak_codes}")

    if errors:
        raise BuildError("Integrity checks failed:\n  " + "\n  ".join(errors))


DERIVED_CHECKS = {
    "well-known works in the wrong category (known_work.csv): the source's category codes are "
    "probably mislabelled in object_category_map.csv": """
        SELECT k.event_id, k.artist, k.title, k.object_category AS should_be,
               a.object_category AS is_now, a.object_type_raw
        FROM ref_known_work k
        JOIN event e USING (event_id)
        JOIN artwork a USING (artwork_id)
        WHERE a.object_category <> k.object_category""",
    "sales named for one medium that hold mostly something else (photograph sales under 80% "
    "photographs, or print sales under 80% prints; 100+ lots)": """
        WITH named AS (
            SELECT a.object_category,
                   CASE WHEN fold(s.sale_name) LIKE '%photo%' THEN 'photograph'
                        ELSE 'print' END AS expected
            FROM event e
            JOIN sale s USING (sale_id)
            JOIN artwork a USING (artwork_id)
            WHERE (fold(s.sale_name) LIKE '%photo%')
                  <> regexp_matches(fold(s.sale_name), 'print|multiple|edition|gra(f|ph)i[ck]')
              AND NOT regexp_matches(fold(s.sale_name), 'painting|drawing|works on paper')
        )
        SELECT expected, count(*) AS lots,
               avg((object_category = expected)::INTEGER) AS expected_share
        FROM named GROUP BY 1
        HAVING count(*) >= 100 AND expected_share < 0.8""",
    "house names with an HTML code the build does not decode": """
        SELECT source_id, house_name FROM house
        WHERE regexp_matches(house_name, '&#?[A-Za-z0-9]+;')""",
    "auction events with no row in the house table": """
        SELECT e.source_id, e.venue, count(*) FROM event e
        ANTI JOIN house h ON h.source_id = e.source_id AND h.venue_raw = e.venue
        WHERE e.channel = 'auction' AND e.venue IS NOT NULL
        GROUP BY ALL""",
    "years 1870-2025 missing from the US consumer price index": """
        SELECT y FROM range(1870, 2026) t(y) ANTI JOIN us_cpi ON us_cpi.year = t.y""",
    "currency defaults the data does not support (under 95% of filled-in currencies)": """
        SELECT d.source_id, d.currency, avg((m.currency = d.currency)::INTEGER) AS share
        FROM ref_currency_default d
        JOIN event e ON e.source_id = d.source_id
        JOIN event_amount m USING (event_id)
        WHERE m.currency IS NOT NULL AND NOT m.is_source_conversion
        GROUP BY ALL HAVING avg((m.currency = d.currency)::INTEGER) < 0.95""",
    "JST exchange rates more than 5% from the rates Lee's sales used (median, 50+ sales)": """
        SELECT r.currency, count(*) AS sales,
               median(r.usd_per_unit / f.usd_per_unit - 1) AS median_gap
        FROM sale_fx r
        JOIN sale s USING (sale_id)
        JOIN fx_year f ON f.currency = r.currency AND f.year = year(s.sale_date)
        GROUP BY 1
        HAVING count(*) >= 50 AND abs(median(r.usd_per_unit / f.usd_per_unit - 1)) > 0.05""",
    "house_tier.csv groups that no house_group_map.csv entry or house name produces": """
        SELECT house_group FROM ref_house_tier
        WHERE house_group NOT IN (SELECT house_group FROM ref_house_group_map)
          AND house_group NOT IN (SELECT house_name FROM house)""",
    "premium schedules that do not turn prices back into round hammers "
    "(under 80% round, 20+ lots)": """
        SELECT house_group, currency, schedule_from, count(*) AS lots,
               avg(hammer_is_round::INTEGER) AS round_share
        FROM hammer_price WHERE hammer_method = 'schedule'
        GROUP BY ALL HAVING count(*) >= 20 AND avg(hammer_is_round::INTEGER) < 0.8""",
    "attribution qualifiers matching no rule, or more than one, in attribution_map.csv": """
        SELECT attribution_raw, rules FROM attribution_match WHERE rules <> 1""",
    "sizes read the wrong way round: landscapes taller than wide, or portraits wider than "
    "tall, for more than a third of 50+ paintings (check first_number in "
    "dimension_format.csv)": """
    WITH sized AS (
        SELECT e.source_id, e.artist_id, p.*, fold(a.subject_raw) AS subject
        FROM artwork_physical p
        JOIN artwork a USING (artwork_id)
        JOIN (SELECT DISTINCT artwork_id, source_id, artist_id FROM event) e USING (artwork_id)
        WHERE a.object_category = 'painting' AND p.height_cm IS NOT NULL
    )
        SELECT source_id, CASE WHEN subject LIKE 'portrait%' THEN 'portrait' ELSE 'landscape' END
                   AS kind,
               count(*) AS paintings,
               avg((orientation = CASE WHEN subject LIKE 'portrait%' THEN 'landscape'
                                       ELSE 'portrait' END)::INTEGER) AS wrong_way_share
        FROM sized
        WHERE subject LIKE 'paysage%' OR subject LIKE 'landscape%' OR subject LIKE 'portrait%'
        GROUP BY ALL
        HAVING count(*) >= 50 AND wrong_way_share > 1 / 3""",
    "the same artists' paintings differ in size between two sources by more than a quarter "
    "(median, 20+ artists with 10+ paintings in each; check the units in "
    "dimension_format.csv)": """
    WITH sized AS (
        SELECT e.source_id, e.artist_id, p.*, fold(a.subject_raw) AS subject
        FROM artwork_physical p
        JOIN artwork a USING (artwork_id)
        JOIN (SELECT DISTINCT artwork_id, source_id, artist_id FROM event) e USING (artwork_id)
        WHERE a.object_category = 'painting' AND p.height_cm IS NOT NULL
    ),
    per_artist AS (
        SELECT source_id, artist_id, median(greatest(height_cm, width_cm)) AS long_side
        FROM sized WHERE artist_id LIKE 'ulan:%'
        GROUP BY ALL HAVING count(*) >= 10
    )
        SELECT a.source_id, b.source_id, count(*) AS artists,
               median(a.long_side / b.long_side) AS median_ratio
        FROM per_artist a
        JOIN per_artist b ON a.artist_id = b.artist_id AND a.source_id < b.source_id
        GROUP BY ALL
        HAVING count(*) >= 20 AND median(a.long_side / b.long_side) NOT BETWEEN 0.8 AND 1.25""",
    "one object offered twice in the same sale (check 50_repeat.sql)": """
        SELECT k.object_id, e.sale_id, count(*) AS lots
        FROM artwork_link k JOIN event e USING (event_id)
        GROUP BY ALL HAVING count(*) > 1""",
    "repeat-sale matching that the lots' own provenance contradicts (under 90% agreement, "
    "50+ lots)": """
        SELECT sum(agree) AS agree, sum(contradict) AS contradict,
               sum(agree) / sum(agree + contradict) AS agree_share
        FROM repeat_match_grade
        HAVING sum(agree + contradict) >= 50 AND agree_share < 0.9""",
    # The snapshot uses window frames; this recounts about 2,000 lots with a plain join and an
    # explicit date filter. The two would have to be wrong in the same way to agree.
    "artist track records that differ from a direct recount of the lots known 30 days before "
    "the sale": """
        WITH lee AS (
            SELECT event_id, source_row, artist_id, object_category, event_date, outcome,
                   outcomes_usable,
                   CASE WHEN outcome = 'sold' THEN hammer_price_usd_2025 END AS hammer
            FROM v_event_value JOIN sale_record USING (sale_id)
            WHERE source_id = 'lee2024_figshare'
        ),
        recount AS (
            SELECT x.event_id, count(e.event_id) AS prior_lots,
                   count(e.hammer) FILTER (WHERE e.object_category = x.object_category
                       AND e.event_date >= x.event_date - INTERVAL 5 YEARS) AS prices_5y,
                   median(e.hammer) FILTER (WHERE e.object_category = x.object_category
                       AND e.event_date >= x.event_date - INTERVAL 5 YEARS) AS median_hammer_5y,
                   count(*) FILTER (WHERE e.object_category = x.object_category
                       AND e.event_date >= x.event_date - INTERVAL 5 YEARS
                       AND e.outcomes_usable AND e.outcome = 'bought_in') AS bought_in
            FROM lee x
            LEFT JOIN lee e ON e.artist_id = x.artist_id
                           AND date_diff('day', e.event_date, x.event_date) >= 30
            WHERE x.source_row % greatest(1, (SELECT count(*) // 2000 FROM lee)) = 0
            GROUP BY ALL
        )
        SELECT r.event_id, r.prior_lots, s.prior_lots AS snapshot_lots,
               r.median_hammer_5y, s.median_hammer_5y AS snapshot_median
        FROM recount r LEFT JOIN artist_snapshot s USING (event_id)
        WHERE r.prior_lots IS DISTINCT FROM s.prior_lots
           OR r.prices_5y IS DISTINCT FROM s.prices_5y
           OR r.bought_in <> round(coalesce(s.bought_in_share_5y * s.offered_5y, 0))
           OR abs(r.median_hammer_5y / s.median_hammer_5y - 1) > 1e-9
           OR (r.median_hammer_5y IS NULL) <> (s.median_hammer_5y IS NULL)""",
    "default premium rate more than 2.5 points from the median rate fitted for houses": """
        SELECT s.rate_1 AS default_rate, median(f.rate) AS median_fitted_rate
        FROM premium_schedule s CROSS JOIN premium_rate_fit f
        WHERE s.house_group = '*' AND f.accepted
        GROUP BY ALL HAVING abs(s.rate_1 - median(f.rate)) > 0.025""",
}


def check_derived(con: duckdb.DuckDBPyConnection) -> None:
    """Checks on the Phase 2 derived tables. Any row returned is an error."""
    problems = []
    for label, sql in DERIVED_CHECKS.items():
        rows = con.execute(sql).fetchall()
        if rows:
            listed = "\n".join(f"    {row}" for row in rows[:20])
            problems.append(f"  {label}:\n{listed}")
    if problems:
        raise BuildError("Derived-table checks failed:\n" + "\n".join(problems))


MODEL_TABLES = {"model_a": "model_a_fair_value", "model_b": "model_b_sell_through"}
# A category this large that nearly always sells says how the data was recorded, not how the
# market works. (Farsetti Arte "sold" 99% of its lots because its failures weren't recorded.)
ONE_SIDED_LOTS, ONE_SIDED_SHARE = 100, 0.97
# The largest gap allowed between how often a feature is blank for sold and unsold lots.
BLANK_GAP, BLANK_LOTS = 0.05, 1000
# No honest feature explains nearly all of the price.
GIVEAWAY_R2 = 0.98


def model_columns(con: duckdb.DuckDBPyConnection, model: str, role: str) -> list[str]:
    """Columns of one model's table with a given role, from seeds/model_column.csv."""
    return [
        row[0]
        for row in con.execute(
            f"SELECT column_name FROM ref_model_column WHERE {model} = 'yes' AND role = ?", [role]
        ).fetchall()
    ]


def check_models(con: duckdb.DuckDBPyConnection) -> None:
    """Look for ways the model tables could give the answer away."""
    problems = []
    for model, table in MODEL_TABLES.items():
        actual = {row[0] for row in con.execute(f"DESCRIBE {table}").fetchall()}
        listed = {
            row[0]
            for row in con.execute(
                f"SELECT column_name FROM ref_model_column WHERE {model} = 'yes'"
            ).fetchall()
        }
        if actual != listed:
            problems.append(
                f"{table} and seeds/model_column.csv differ: only in the table "
                f"{sorted(actual - listed)}, only in the list {sorted(listed - actual)}"
            )
            continue
        spans = {
            row[0]: row[1:]
            for row in con.execute(
                f"SELECT split, min(event_date), max(event_date) FROM {table} GROUP BY 1"
            ).fetchall()
        }
        in_order = [name for name in ("train", "validation", "test") if name in spans]
        problems += [
            f"{table}: {early} runs to {spans[early][1]}, past the start of {late}"
            for early, late in itertools.pairwise(in_order)
            if spans[early][1] >= spans[late][0]
        ]
    if problems:
        raise BuildError("Model-table checks failed:\n  " + "\n  ".join(problems))

    kinds = dict(
        con.execute("SELECT column_name, column_type FROM (DESCRIBE model_b_sell_through)")
        .fetchall()
    )  # fmt: skip
    numeric = ("DOUBLE", "INTEGER", "BIGINT")
    for name in model_columns(con, "model_a", "feature"):
        if kinds[name] in numeric:
            r2 = con.execute(
                f"SELECT greatest(corr({name}, log_hammer) ** 2, corr(CASE WHEN {name} > 0 "
                f"THEN ln({name}) END, log_hammer) ** 2) FROM model_a_fair_value"
                f" HAVING count({name}) >= {BLANK_LOTS}"
            ).fetchone()
            if r2 and r2[0] is not None and r2[0] > GIVEAWAY_R2:
                problems.append(f"Model A: {name} alone explains {r2[0]:.1%} of the log price")
    for name in model_columns(con, "model_b", "feature"):
        gap = con.execute(
            f"SELECT avg(({name} IS NULL)::INTEGER) FILTER (WHERE sold)"
            f" - avg(({name} IS NULL)::INTEGER) FILTER (WHERE NOT sold) FROM model_b_sell_through"
            f" HAVING least(count(*) FILTER (WHERE sold), count(*) FILTER (WHERE NOT sold))"
            f" >= {BLANK_LOTS}"
        ).fetchone()
        if gap and abs(gap[0]) > BLANK_GAP:
            problems.append(f"Model B: {name} is blank {gap[0]:+.1%} more often for sold lots")
        if kinds[name] in ("VARCHAR", "BOOLEAN"):
            problems += [
                f"Model B: {name} = {value}: {share:.1%} of {lots:,} lots sold"
                for value, lots, share in con.execute(
                    f"SELECT {name}, count(*), avg(sold::INTEGER) FROM model_b_sell_through"
                    f" GROUP BY 1 HAVING count(*) >= {ONE_SIDED_LOTS}"
                    f" AND avg(sold::INTEGER) NOT BETWEEN {1 - ONE_SIDED_SHARE}"
                    f" AND {ONE_SIDED_SHARE}"
                ).fetchall()
            ]
    if problems:
        raise BuildError(
            "Model features that may give the answer away:\n  " + "\n  ".join(problems)
        )


WARNING_CHECKS = {
    "amounts that are not a plain number (kept as text in amount_raw)": """
        SELECT e.source_id, m.amount_type, count(*)
        FROM event_amount m JOIN event e USING (event_id)
        WHERE m.amount IS NULL GROUP BY ALL ORDER BY ALL""",
    "amounts with an unknown currency": """
        SELECT e.source_id, m.amount_type, count(*)
        FROM event_amount m JOIN event e USING (event_id)
        WHERE m.currency IS NULL GROUP BY ALL ORDER BY ALL""",
    "sold events with no usable date": """
        SELECT source_id, count(*) FROM event
        WHERE outcome = 'sold' AND event_year IS NULL GROUP BY ALL ORDER BY ALL""",
    "amounts that could not be put in US dollars (method, count)": """
        SELECT source_id, amount_type, fx_method, count(*) FROM amount_value
        WHERE fx_method IN ('unknown_currency', 'no_rate')
        GROUP BY ALL ORDER BY ALL""",
    "Lee sales whose lots imply exchange rates more than 2% apart": """
        SELECT count(*) FROM sale_fx WHERE rate_spread > 0.02 HAVING count(*) > 0""",
    "sales a premium schedule fits badly, probably special terms or VAT on the premium "
    "(sales, lots; 8+ lots, under 50% round)": """
        SELECT count(*), sum(lots) FROM (
            SELECT sale_id, count(*) AS lots FROM hammer_price
            WHERE hammer_method = 'schedule' GROUP BY sale_id
            HAVING count(*) >= 8 AND avg(hammer_is_round::INTEGER) < 0.5)
        HAVING count(*) > 0""",
    "paintings whose size text could not be read (source, status, count)": """
        SELECT e.source_id, p.size_status, count(*)
        FROM artwork_physical p
        JOIN artwork a USING (artwork_id)
        JOIN (SELECT DISTINCT artwork_id, source_id FROM event) e USING (artwork_id)
        WHERE a.object_category = 'painting' AND p.size_status IN ('unparsed', 'implausible')
        GROUP BY ALL ORDER BY ALL""",
    "house_group_map.csv entries that match no house in the data": """
        SELECT list(house_name ORDER BY house_name) FROM ref_house_group_map
        WHERE house_name NOT IN (SELECT house_name FROM house)
        HAVING count(*) > 0""",
}


def collect_warnings(con: duckdb.DuckDBPyConnection, result: BuildResult) -> None:
    for label, sql in WARNING_CHECKS.items():
        rows = con.execute(sql).fetchall()
        if rows:
            result.warnings.append(f"{label}: {rows}")


# ---------------------------------------------------------------- report


def md_table(con: duckdb.DuckDBPyConnection, sql: str) -> str:
    """Run a query and format the result as a Markdown table."""
    cursor = con.execute(sql)
    headers = [d[0] for d in cursor.description]
    rows = cursor.fetchall()

    def fmt(name: str, value: object) -> str:
        if value is None:
            return ""
        if isinstance(value, bool):
            return "yes" if value else "no"
        if isinstance(value, float):
            if "share" in name or name.endswith("rate"):
                return f"{value:.1%}"
            return f"{value:.2f}" if name.endswith("ratio") else f"{value:,.1f}"
        if isinstance(value, int):
            return str(value) if "year" in name or name == "code" else f"{value:,}"
        return str(value).replace("|", "/")

    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for row in rows:
        cells = (fmt(h, v) for h, v in zip(headers, row, strict=True))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


REPORT_SECTIONS = [
    (
        "Tables",
        "Row counts of the core tables.",
        """
        SELECT 'source' AS "table", count(*) AS rows FROM source
        UNION ALL SELECT 'artist', count(*) FROM artist
        UNION ALL SELECT 'artist_alias', count(*) FROM artist_alias
        UNION ALL SELECT 'sale', count(*) FROM sale
        UNION ALL SELECT 'artwork', count(*) FROM artwork
        UNION ALL SELECT 'event', count(*) FROM event
        UNION ALL SELECT 'event_amount', count(*) FROM event_amount""",
    ),
    (
        "Events by outcome",
        "`inferred` marks outcomes deduced rather than recorded (the Lee bought-in lots).",
        """
        SELECT source_id, outcome, outcome_inferred AS inferred, count(*) AS events
        FROM event GROUP BY ALL ORDER BY source_id, events DESC""",
    ),
    (
        "The painting line",
        "Events by scope (`src/fineart/db/seeds/category_scope.csv`). Core = paintings; "
        "flagged = works on paper; excluded = everything else, kept but not modelled.",
        """
        SELECT source_id,
               count(*) FILTER (WHERE scope = 'core')     AS core,
               count(*) FILTER (WHERE scope = 'flagged')  AS flagged,
               count(*) FILTER (WHERE scope = 'excluded') AS excluded,
               count(*)                                   AS total,
               avg((scope = 'core')::INTEGER)             AS core_share
        FROM v_event GROUP BY source_id ORDER BY source_id""",
    ),
    (
        "Events by object category",
        "",
        """
        SELECT source_id, object_category, scope, count(*) AS events
        FROM v_event GROUP BY ALL ORDER BY source_id, events DESC""",
    ),
    (
        "Training sets this gives us",
        "The tables the models train on (`sql/derive/95_model.sql`; columns in "
        "`seeds/model_column.csv`). The split is by date. The test years are for the end.",
        """
        SELECT 'Model A: fair value' AS "set", split, count(*) AS events,
               min(event_date) AS first_sale, max(event_date) AS last_sale,
               NULL::DOUBLE AS unsold_share
        FROM model_a_fair_value GROUP BY split
        UNION ALL
        SELECT 'Model B: sold or unsold', split, count(*), min(event_date), max(event_date),
               avg((NOT sold)::INTEGER)
        FROM model_b_sell_through GROUP BY split
        UNION ALL
        SELECT 'Model C: index, ' || channel || ' sales', 'all', count(*),
               make_date(min(event_year), 1, 1), make_date(max(event_year), 12, 31), NULL
        FROM model_c_index GROUP BY channel
        UNION ALL
        SELECT 'Model C: painting resales', 'all', count(*), min(r.first_date),
               max(r.second_date), NULL
        FROM repeat_sale r JOIN v_event e ON e.event_id = r.second_event_id
        WHERE e.object_category = 'painting'
        ORDER BY 1, 4""",
    ),
    (
        "Which sales' results can be trusted",
        "Lee sales by whether failures were recorded, results were complete and prices are in "
        "the right units (`sale_record`). `unsold_share` counts every kind of work.",
        """
        SELECT CASE WHEN sale_year < 2008 THEN '1. before 2008: failures hardly recorded'
                    WHEN NOT failures_recorded THEN '2. from 2008: no failures recorded'
                    WHEN NOT results_complete THEN '3. from 2008: results missing'
                    ELSE '4. from 2008: usable' END AS sales_group,
               count(*) AS sales, sum(lots)::BIGINT AS lots,
               sum(failed_lots) / sum(lots) AS unsold_share,
               count(*) FILTER (WHERE NOT prices_usable) AS sales_with_unusable_prices
        FROM sale_record GROUP BY ALL ORDER BY 1""",
    ),
    (
        "Yardsticks for Model A",
        "Two guesses that need no model, scored on the validation year (2013) only. A typical "
        "miss of 1.30 means half the guesses are within a factor of 1.30 of the hammer price.",
        """
        WITH guess AS (
            SELECT log_hammer, unnest([
                {'name': 'the artist''s five-year median', 'log': ln(median_hammer_5y)},
                {'name': 'the middle of the house''s estimate', 'log': ln(estimate_mid_usd_2025)}
            ]) AS g
            FROM model_a_fair_value
            WHERE split = 'validation' AND median_hammer_5y > 0 AND estimate_mid_usd_2025 > 0
        )
        SELECT g.name AS guess, count(*) AS paintings,
               exp(median(abs(log_hammer - g.log))) AS typical_miss_ratio,
               avg((abs(log_hammer - g.log) < ln(2))::INTEGER) AS within_a_factor_of_2_share
        FROM guess GROUP BY 1 ORDER BY 3 DESC""",
    ),
    (
        "Dealer round trips",
        "Paintings with both a purchase cost and a sale price.",
        """
        SELECT source_id, count(*) AS paintings
        FROM v_event_money
        WHERE channel = 'dealer' AND scope = 'core' AND outcome = 'sold'
          AND price IS NOT NULL AND purchase_cost IS NOT NULL
        GROUP BY 1 ORDER BY 1""",
    ),
    (
        "Money",
        "One row per amount, in its original currency. `parsed_share` is the share stored as "
        "a number; the rest keep their text in `amount_raw` for Phase 2.",
        """
        SELECT e.source_id, m.amount_type, m.is_source_conversion AS source_conversion,
               count(*) AS amounts,
               avg((m.amount IS NOT NULL)::INTEGER) AS parsed_share,
               avg((m.currency IS NOT NULL)::INTEGER) AS currency_known_share,
               mode(m.currency) AS main_currency
        FROM event_amount m JOIN event e USING (event_id)
        GROUP BY ALL ORDER BY ALL""",
    ),
    (
        "Currencies",
        "",
        """
        SELECT currency, count(*) AS amounts FROM event_amount
        GROUP BY ALL ORDER BY amounts DESC LIMIT 15""",
    ),
    (
        "Artists",
        "",
        """
        SELECT count(*) AS artists,
               count(ulan_id) AS with_ulan_id,
               count(*) FILTER (WHERE is_group_or_anonymous) AS group_or_anonymous,
               count(*) FILTER (WHERE is_unidentified) AS unidentified
        FROM artist""",
    ),
    (
        "ULAN coverage by source",
        "Knoedler rows get ULAN IDs through the Getty's shared authority names (via Goupil).",
        """
        SELECT e.source_id, avg((a.ulan_id IS NOT NULL)::INTEGER) AS events_with_ulan_share
        FROM event e JOIN artist a USING (artist_id)
        GROUP BY ALL ORDER BY ALL""",
    ),
    (
        "Attribution changes",
        "Artworks whose events name more than one artist: re-attributions, or name variants "
        "the Getty did not merge.",
        """
        SELECT source_id, count(*) AS artworks FROM (
            SELECT any_value(source_id) AS source_id FROM event
            GROUP BY artwork_id HAVING count(DISTINCT artist_id) > 1)
        GROUP BY ALL ORDER BY ALL""",
    ),
    (
        "Repeat appearances",
        "Artworks with more than one event in the same source (dealer objects re-entering "
        "stock). Lee repeat sales are linked in Phase 2.",
        """
        SELECT source_id, count(*) AS artworks_with_2plus_events FROM (
            SELECT any_value(source_id) AS source_id FROM event
            GROUP BY artwork_id HAVING count(*) > 1)
        GROUP BY ALL ORDER BY ALL""",
    ),
    (
        "Auction houses",
        "Raw names are decoded (`&amp;` becomes `&`) and grouped by company "
        "(`seeds/house_group_map.csv`). The ten largest groups:",
        """
        SELECT house_group, house_tier, count(*) AS names, sum(events) AS events,
               string_agg(house_name, '; ' ORDER BY events DESC) AS names_in_data
        FROM house GROUP BY ALL ORDER BY events DESC LIMIT 10""",
    ),
    (
        "Auction-house name cleaning",
        "",
        """
        SELECT count(*) AS raw_names,
               count(*) FILTER (WHERE house_name <> venue_raw) AS names_decoded,
               sum(events) FILTER (WHERE house_name <> venue_raw) AS events_decoded,
               count(DISTINCT house_name) AS decoded_names,
               count(DISTINCT house_group) AS house_groups
        FROM house""",
    ),
    (
        "Money in US dollars",
        "How each amount was converted (`sql/derive/20_money.sql`). `source` = the dataset's own "
        "conversion; `sale_implied` = the rate the same sale's sold lots used; `jst_midyear` = "
        "JST's exchange rate for the year. Other methods say why an amount stays in its own "
        "currency.",
        """
        SELECT source_id, amount_type, fx_method, count(*) AS amounts,
               count(*) FILTER (WHERE currency_assumed) AS currency_assumed,
               count(amount_usd_2025) AS in_2025_dollars
        FROM amount_value GROUP BY ALL ORDER BY ALL""",
    ),
    (
        "Exchange rates: JST against the rates Lee's sales used",
        "For each Lee sale, the dollar rate its sold lots imply, compared with JST's rate for "
        "the year. A small median gap checks both the JST currency units and the mid-year rule.",
        """
        SELECT r.currency, count(*) AS sales,
               median(r.usd_per_unit / f.usd_per_unit - 1) AS median_gap_share,
               quantile_cont(r.usd_per_unit / f.usd_per_unit - 1, 0.1) AS p10_gap_share,
               quantile_cont(r.usd_per_unit / f.usd_per_unit - 1, 0.9) AS p90_gap_share
        FROM sale_fx r
        JOIN sale s USING (sale_id)
        JOIN fx_year f ON f.currency = r.currency AND f.year = year(s.sale_date)
        GROUP BY 1 HAVING count(*) >= 20 ORDER BY sales DESC""",
    ),
    (
        "US consumer prices",
        "`factor_to_2025` turns a dollar of that year into 2025 dollars.",
        """
        SELECT c.year, c.series, c.months, c.cpi, ref.cpi / c.cpi AS factor_to_2025
        FROM us_cpi c CROSS JOIN (SELECT cpi FROM us_cpi WHERE year = 2025) ref
        WHERE c.year IN (1870, 1880, 1900, 1913, 1920, 1929, 1933, 1950, 1970, 1980, 1990,
                         2000, 2008, 2015, 2025)
        ORDER BY c.year""",
    ),
    (
        "Hammer prices",
        "Lee prices from late 2006 include the buyer's premium; `sql/derive/30_hammer.sql` "
        "takes it back out. `round_share` is the share of hammer prices that are round to two "
        "significant figures, as real hammer prices almost always are: the test that a rule "
        "is right. Premium-inclusive prices are round about 22% of the time.",
        """
        SELECT price_basis, hammer_method, count(*) AS lots,
               avg(hammer_is_round::INTEGER) AS round_share,
               median(premium_share) AS median_premium_share
        FROM hammer_price GROUP BY ALL ORDER BY price_basis, lots DESC""",
    ),
    (
        "Premium schedules against the data",
        "One row per line of `seeds/premium_schedule.csv` (rates as shares of the hammer: "
        "rate 1 up to limit 1, rate 2 up to limit 2, rate 3 above). `evidence`: `press` = a "
        "press report gives the schedule; `data` = found by fitting sales.",
        """
        SELECT s.house_group, s.currency, s.valid_from::TEXT AS valid_from,
               s.valid_to::TEXT AS valid_to,
               concat_ws(' / ', format('{}%', round(s.rate_1 * 100, 1)),
                         format('{}%', round(s.rate_2 * 100, 1)),
                         format('{}%', round(s.rate_3 * 100, 1))) AS rates,
               concat_ws(' / ', format('{:,}', s.up_to_1::BIGINT),
                         format('{:,}', s.up_to_2::BIGINT)) AS limits,
               s.evidence, count(h.event_id) AS lots,
               avg(h.hammer_is_round::INTEGER) AS round_share
        FROM premium_schedule s
        LEFT JOIN hammer_price h
               ON h.hammer_method = 'schedule' AND h.house_group = s.house_group
              AND h.currency = s.currency AND h.schedule_from = s.valid_from
        WHERE s.house_group <> '*'
        GROUP BY ALL ORDER BY 1, 2, 3""",
    ),
    (
        "Premium rates fitted for houses with no schedule",
        "The flat rate that turns the most prices round, used when it does so for at least "
        "half of at least 30 prices. The 15 largest:",
        """
        SELECT house_group, currency, lots, rate AS fitted_rate, round_share, accepted
        FROM premium_rate_fit ORDER BY lots DESC LIMIT 15""",
    ),
    (
        "Sizes",
        "Paintings only. Each source writes sizes its own way "
        "(`seeds/dimension_format.csv`): Lee in inches, Goupil in centimetres height first, "
        "Knoedler in inches **width first**. `sql/derive/40_artwork.sql` reads them all into "
        "centimetres, height and width.",
        """
        SELECT e.source_id, f.unit, f.first_number, count(*) AS paintings,
               avg((p.height_cm IS NOT NULL)::INTEGER) AS sized_share,
               count(*) FILTER (WHERE p.size_status = 'unparsed') AS unparsed,
               count(*) FILTER (WHERE p.size_status = 'implausible') AS implausible,
               median(p.height_cm) AS median_height_cm, median(p.width_cm) AS median_width_cm
        FROM artwork_physical p
        JOIN artwork a USING (artwork_id)
        JOIN (SELECT DISTINCT artwork_id, source_id FROM event) e USING (artwork_id)
        JOIN ref_dimension_format f ON f.source_id = e.source_id
        WHERE a.object_category = 'painting'
        GROUP BY ALL ORDER BY 1""",
    ),
    (
        "Sizes: which way round",
        "Landscapes should come out wider than tall and portraits taller than wide. This is "
        "how we know Knoedler writes the width first.",
        """
        WITH sized AS (
            SELECT e.source_id, e.artist_id, p.*, fold(a.subject_raw) AS subject
            FROM artwork_physical p
            JOIN artwork a USING (artwork_id)
            JOIN (SELECT DISTINCT artwork_id, source_id, artist_id FROM event) e USING (artwork_id)
            WHERE a.object_category = 'painting' AND p.height_cm IS NOT NULL
        )
        SELECT source_id, subject, count(*) AS paintings,
               avg((orientation = 'landscape')::INTEGER) AS landscape_share,
               avg((orientation = 'portrait')::INTEGER) AS portrait_share
        FROM sized
        WHERE subject IN ('paysage', 'landscape', 'portrait', 'marine')
        GROUP BY ALL HAVING count(*) >= 50 ORDER BY 1, 3 DESC""",
    ),
    (
        "Sizes: the same artists in two books",
        "For artists with 10 or more sized paintings in both dealer books, the median long side "
        "in Goupil divided by the median in Knoedler, once both are in centimetres. Near 1 "
        "means the units are right; had Goupil been inches too, it would be about 2.5.",
        """
        WITH sized AS (
            SELECT e.source_id, e.artist_id, p.*, fold(a.subject_raw) AS subject
            FROM artwork_physical p
            JOIN artwork a USING (artwork_id)
            JOIN (SELECT DISTINCT artwork_id, source_id, artist_id FROM event) e USING (artwork_id)
            WHERE a.object_category = 'painting' AND p.height_cm IS NOT NULL
        ),
        per_artist AS (
            SELECT source_id, artist_id, median(greatest(height_cm, width_cm)) AS long_side
            FROM sized WHERE artist_id LIKE 'ulan:%'
            GROUP BY ALL HAVING count(*) >= 10
        )
        SELECT a.source_id AS source_a, b.source_id AS source_b, count(*) AS artists,
               median(a.long_side / b.long_side) AS median_ratio,
               quantile_cont(a.long_side / b.long_side, 0.25) AS q25_ratio,
               quantile_cont(a.long_side / b.long_side, 0.75) AS q75_ratio
        FROM per_artist a
        JOIN per_artist b ON a.artist_id = b.artist_id AND a.source_id < b.source_id
        GROUP BY ALL""",
    ),
    (
        "Repeat sales: what the provenance cites",
        "A Lee lot's provenance often names an earlier auction by date and lot number. This is "
        "how many of those we find in the data, by the kind of object. Lots from a set that was "
        "later broken up are found but not linked.",
        """
        SELECT a.object_category, count(DISTINCT c.event_id) AS lots_citing_a_sale,
               count(*) AS citations,
               avg((c.found_event_id IS NOT NULL)::INTEGER) AS found_share,
               count(*) FILTER (WHERE c.is_part_of_set) AS parts_of_sets
        FROM cited_sale c JOIN event e USING (event_id) JOIN artwork a USING (artwork_id)
        GROUP BY ALL ORDER BY citations DESC""",
    ),
    (
        "Repeat sales: matching graded by provenance",
        "Matching (same artist, title, year and size) is run without the citations, then "
        "compared with them. *agree*: it picks the sale the provenance names as the last one. "
        "*contradict*: it picks a later sale the provenance doesn't mention. *older*: it only "
        "finds an earlier one.",
        """
        SELECT rule, agree, contradict, older,
               agree / (agree + contradict) AS agree_share,
               lots_citing_a_known_sale
        FROM repeat_match_grade ORDER BY agree DESC""",
    ),
    (
        "Repeat sales: the result",
        "Links by their strongest evidence (`artwork_link`), and the holding periods with a "
        "price at both ends (`repeat_sale`). Real returns are on hammer prices in 2025 dollars, "
        "for periods of a year or more.",
        """
        SELECT a.object_category, k.link_rule, count(*) AS linked_lots,
               count(r.second_event_id) AS priced_pairs,
               median(r.years_held) AS median_years_held,
               median(exp(r.real_log_return / r.years_held) - 1)
                   FILTER (WHERE r.years_held >= 1) AS median_real_annual_rate
        FROM artwork_link k
        JOIN event e USING (event_id)
        JOIN artwork a USING (artwork_id)
        LEFT JOIN repeat_sale r ON r.second_event_id = k.event_id
        WHERE k.prev_event_id IS NOT NULL
        GROUP BY ALL HAVING count(*) >= 20 ORDER BY 1, 3 DESC""",
    ),
    (
        "Repeat sales: a test on prices",
        "Prices are never used to make a match, so they can test one. Spread of the log price "
        "change over 1 to 6 years for paintings (interquartile range ÷ 1.349, which a few "
        "extremes can't distort). A true repeat holds the object constant, so its spread should "
        "be well below that of two different works by one artist, of the same size and year.",
        """
        WITH sold AS (
            SELECT e.event_id, e.source_row, e.artist_id, e.event_date, a.year_created,
                   p.area_cm2, k.object_id,
                   m.amount_usd_2025 * h.hammer / h.price AS usd
            FROM event e
            JOIN artwork a USING (artwork_id)
            JOIN artwork_physical p USING (artwork_id)
            JOIN artwork_link k USING (event_id)
            JOIN hammer_price h USING (event_id)
            JOIN amount_value m ON m.event_id = e.event_id AND m.amount_type = 'price'
            WHERE a.object_category = 'painting' AND m.amount_usd_2025 * h.hammer > 0
        ),
        change AS (
            SELECT CASE r.link_rule WHEN 'citation' THEN '1. repeats named in provenance'
                                    ELSE '2. repeats found by matching' END AS pairs,
                   r.real_log_return AS x, r.years_held AS years
            FROM repeat_sale r JOIN sold s ON s.event_id = r.second_event_id
            UNION ALL
            SELECT '3. different works, same artist, size and year', ln(b.usd / a.usd),
                   date_diff('day', a.event_date, b.event_date) / 365.25
            FROM sold a
            JOIN sold b ON a.artist_id = b.artist_id AND a.event_date < b.event_date
                       AND a.year_created = b.year_created AND a.object_id <> b.object_id
                       AND abs(a.area_cm2 / b.area_cm2 - 1) < 0.05
        )
        SELECT pairs, count(*) AS n,
               (quantile_cont(x, 0.75) - quantile_cont(x, 0.25)) / 1.349 AS spread_ratio
        FROM change WHERE years BETWEEN 1 AND 6
        GROUP BY ALL ORDER BY 1""",
    ),
    (
        "Artist track records",
        "`artist_snapshot`: what was known about the artist 30 days before each Lee painting's "
        "sale. *R² of log price* is the share of price variation that each number explains by "
        "itself.",
        """
        SELECT CASE WHEN v.event_year < 1995 THEN '1. to 1994'
                    WHEN v.event_year < 2005 THEN '2. 1995-2004'
                    ELSE '3. 2005-2015' END AS sold,
               count(*) AS paintings,
               avg((s.prices_5y = 0)::INTEGER) AS no_price_history_share,
               median(s.prices_5y) AS median_prices_5y,
               corr(ln(nullif(v.hammer_price_usd_2025, 0)), ln(s.median_hammer_5y)) ** 2
                   AS artist_median_r2_ratio,
               corr(ln(nullif(v.hammer_price_usd_2025, 0)), ln(v.area_cm2)) ** 2 AS size_r2_ratio
        FROM artist_snapshot s JOIN v_event_value v USING (event_id)
        WHERE v.object_category = 'painting'
        GROUP BY ALL ORDER BY 1""",
    ),
    (
        "Artist track records: does a history of failing predict failing?",
        "Paintings offered from 2010, by the share of the artist's paintings that failed to sell "
        "in the years before (artists with 10 or more offered, in sales whose results are "
        "usable).",
        """
        SELECT CASE WHEN s.bought_in_share_5y < 0.1 THEN '1. under 10%'
                    WHEN s.bought_in_share_5y < 0.2 THEN '2. 10-20%'
                    WHEN s.bought_in_share_5y < 0.3 THEN '3. 20-30%'
                    WHEN s.bought_in_share_5y < 0.4 THEN '4. 30-40%'
                    ELSE '5. 40% or more' END AS failed_before,
               count(*) AS paintings,
               avg((e.outcome = 'bought_in')::INTEGER) AS failed_this_time_share
        FROM artist_snapshot s JOIN event e USING (event_id) JOIN sale_record q USING (sale_id)
        WHERE s.object_category = 'painting' AND s.offered_5y >= 10 AND e.event_year >= 2010
          AND q.outcomes_usable
        GROUP BY ALL ORDER BY 1""",
    ),
    (
        "Supports",
        "Read from the dealer books' medium text, for the few works where it is recorded. "
        "Lee's materials are an uncoded number.",
        """
        SELECT a.object_category, p.support, count(*) AS artworks
        FROM artwork_physical p JOIN artwork a USING (artwork_id)
        WHERE p.support IS NOT NULL
        GROUP BY ALL ORDER BY 1, 3 DESC""",
    ),
    (
        "Attributions",
        "Catalogue qualifiers on each event, in categories (`seeds/attribution_map.csv`). No "
        "qualifier means the work is given to the named artist in full.",
        """
        SELECT x.attribution, count(*) FILTER (WHERE e.source_id = 'getty_goupil') AS goupil,
               count(*) FILTER (WHERE e.source_id = 'getty_knoedler') AS knoedler,
               count(*) FILTER (WHERE e.source_id = 'lee2024_figshare') AS lee,
               array_to_string(list(DISTINCT x.attribution_raw
                                    ORDER BY x.attribution_raw)[1:4], '; ') AS examples
        FROM event_attribution x JOIN event e USING (event_id)
        GROUP BY ALL ORDER BY goupil + knoedler + lee DESC""",
    ),
    (
        "Dates",
        "",
        """
        SELECT source_id, date_precision, count(*) AS events,
               min(event_year) AS first_year, max(event_year) AS last_year
        FROM event GROUP BY ALL ORDER BY source_id, events DESC""",
    ),
    (
        "Lee estimate-currency codebook (inferred)",
        "Built from lots with both a price and an estimate. `agreement` is the share of those "
        "lots whose sale currency matches.",
        """
        SELECT code, currency, n_lots, agreement AS agreement_share
        FROM ref_lee_est_currency ORDER BY n_lots DESC LIMIT 15""",
    ),
]


def write_report(con: duckdb.DuckDBPyConnection, result: BuildResult, path: Path) -> None:
    lines = [
        "# Database build summary (generated)",
        "",
        "*Generated by `src/fineart/db/build.py`. Aggregates only. Rebuild with "
        "`uv run python -I -m fineart.db.build`. Design: "
        "[docs/03_database_design.md](../docs/03_database_design.md).*",
        "",
        "## Checks",
        "",
        "Passed: every raw value mapped; for each source, CSV records = rows loaded = events; "
        "every artwork has an event; primary and foreign keys enforced by DuckDB; "
        "Lee estimate-currency codes agree with sale currencies at 99% or more; "
        "every auction event has a decoded house name with no HTML codes left; "
        "every premium schedule turns at least 80% of its prices back into round hammers; "
        "every attribution qualifier matches exactly one rule; dealer landscapes come out "
        "wider than tall and portraits taller than wide; the same artists' paintings are the "
        "same size in both dealer books; no object is offered twice in one sale; the repeat-sale "
        "matching agrees with the lots' own provenance at least 90% of the time; artist track "
        "records match a direct recount of what was known 30 days before the sale; nine well-known "
        "works are in the right category, and photograph and print sales hold at least 80% of "
        "them; the model tables hold only the columns listed in `seeds/model_column.csv`, their "
        "splits don't overlap in time, and no feature gives the answer away (by explaining over "
        "98% of the price, by being blank mostly for one outcome, or through a category that "
        "always sells).",
        "",
    ]
    if result.warnings:
        lines += ["**Warnings** (expected; handled in Phase 2):", ""]
        lines += [f"- {w}" for w in result.warnings]
        lines.append("")
    for title, note, sql in REPORT_SECTIONS:
        lines += [f"## {title}", ""]
        if note:
            lines += [note, ""]
        lines += [md_table(con, sql), ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------- main


def build(
    raw_dir: Path = RAW,
    work_dir: Path = INTERIM,
    db_path: Path = DB,
    report_path: Path | None = REPORTS / "db_build_summary.md",
) -> BuildResult:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_name(db_path.name + ".tmp")
    for leftover in (tmp, Path(str(tmp) + ".wal")):
        leftover.unlink(missing_ok=True)

    result = BuildResult(db_path=db_path)
    con = duckdb.connect(str(tmp))
    try:
        load_inputs(con, raw_dir, work_dir, result)
        for step in sorted(SQL_DIR.glob("[0-3]*.sql")):
            run_sql_file(con, step)
        check_mappings(con)
        run_sql_file(con, SQL_DIR / "90_assemble.sql")
        check_integrity(con, result)
        for step in sorted(DERIVE_DIR.glob("*.sql")):
            run_sql_file(con, step)
        check_derived(con)
        check_models(con)
        collect_warnings(con, result)
        if report_path is not None:
            write_report(con, result, report_path)
        con.execute("CHECKPOINT")
    finally:
        con.close()

    os.replace(tmp, db_path)  # publish only after every check has passed
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--db", type=Path, default=DB, help="where to write the database")
    args = parser.parse_args()
    try:
        result = build(db_path=args.db)
    except BuildError as err:
        raise SystemExit(f"Build failed.\n{err}") from None
    print(f"Built {result.db_path}")
    for table, n in result.csv_records.items():
        print(f"  {table}: {n:,} records")
    for warning in result.warnings:
        print(f"  warning: {warning}")


if __name__ == "__main__":
    main()
