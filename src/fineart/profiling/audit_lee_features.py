"""Audit the career columns in Lee et al.'s model table for look-ahead bias.

Usage, from the repository root:

    uv run python -I -m fineart.profiling.audit_lee_features

The table ships ready-made features such as `meanprice_year` and
`price_usd_prev_5_mean`, with no description of how they were computed. A feature
that contains the lot's own price, or later prices, makes a model look better than
it could ever be in use. So this script rebuilds each column from the raw
transactions: if a formula reproduces the published numbers, that is how they were
made, whatever the column is called.

Writes reports/lee_feature_audit.md (aggregates only, safe to commit).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fineart.paths import RAW, REPORTS
from fineart.profiling.profile_raw import pct, read_csv, to_num

FOLDER = RAW / "lee2024_figshare"
STATS = ("mean", "median", "max", "min")
CAREER_COLUMNS = (
    "ranking",
    "fest_biennal",
    "private_inst",
    "public_inst",
    "solo_show",
    "group_show",
)


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Every sold lot, and the model table with each lot's artist, sale and unit price."""
    raw, _, _ = read_csv(FOLDER / "transactions.csv")
    model, _, _ = read_csv(FOLDER / "df_for_ml_improved_up_to_2012.csv")
    lots = pd.DataFrame(
        {
            "case_id": to_num(raw["case_id"]),
            "artist": raw["artist_name"].str.strip(),
            "date": pd.to_datetime(
                raw["event date"].str.strip(), format="%B %d, %Y", errors="coerce"
            ),
            "year": to_num(raw["event_year"]),
            "country_code": raw["country"].str.strip(),
            "sale": raw["auction_house"] + "|" + raw["event name"].fillna("") + raw["event date"],
            "genre": raw["genre"].str.strip(),
            # Inflation-adjusted price per square inch: the unit the year columns are in.
            "unit_price": to_num(raw["price per inch"]),
        }
    )
    lots = lots[np.isfinite(lots["unit_price"].astype(float)) & lots["unit_price"].gt(0)]

    continents = [c for c in model if c.startswith("Continent - ")]
    keep = [f"{s}price_year" for s in ("mean", "median")] + ["max_price", "min_price"]
    keep += [f"{p}_{s}" for p in ("cnt", "cot") for s in STATS]
    keep += ["price_usd", "price_usd_prev_5_mean", *CAREER_COLUMNS]
    table = model[keep].apply(to_num).astype(float)
    table["case_id"] = to_num(model["case_id"])
    table["continent"] = model[continents].apply(to_num).idxmax(axis=1)
    return lots, table.merge(lots, on="case_id", validate="1:1")


def agreement(published: pd.Series, rebuilt: pd.Series) -> float:
    """Share of lots where the two agree to within 0.2% (the inputs are rounded)."""
    return float(np.isclose(published, rebuilt, rtol=2e-3).mean())


def year_columns(lots: pd.DataFrame, table: pd.DataFrame) -> list[str]:
    """Rebuild the yearly columns over the whole calendar year, the lot itself included."""
    coded = lots[lots["genre"].str.fullmatch(r"\d").fillna(False)]
    continent = table.groupby("country_code")["continent"].agg(lambda s: s.mode()[0])
    by_continent = lots.assign(continent=lots["country_code"].map(continent))
    families = [
        (
            "`meanprice_year`, `medianprice_year`, `max_price`, `min_price`",
            "artist",
            ["artist", "year"],
            coded,
            ["meanprice_year", "medianprice_year", "max_price", "min_price"],
        ),
        (
            "`cnt_*`",
            "artist and country",
            ["artist", "year", "country_code"],
            lots,
            [f"cnt_{s}" for s in STATS],
        ),
        (
            "`cot_*`",
            "artist and continent",
            ["artist", "year", "continent"],
            by_continent,
            [f"cot_{s}" for s in STATS],
        ),
    ]
    out = ["| Columns | Rebuilt as the year's figure per | Mean | Median | Max | Min |"]
    out.append("|---|---|---:|---:|---:|---:|")
    for name, per, keys, source, columns in families:
        rebuilt = source.groupby(keys)["unit_price"].agg(list(STATS)).reset_index()
        both = table[keys + columns].merge(rebuilt, on=keys, how="left")
        scores = [pct(agreement(both[c], both[s])) for c, s in zip(columns, STATS, strict=True)]
        out.append(f"| {name} | {per} | " + " | ".join(scores) + " |")
    own = agreement(table["cnt_mean"], table["unit_price"])
    out += [
        "",
        f"For **{pct(own)}** of lots, `cnt_mean` is simply the lot's own price per square inch.",
    ]
    return out


def honest_mean(lots: pd.DataFrame, table: pd.DataFrame) -> pd.Series:
    """The same average as cnt_mean, over the 365 days before each sale."""
    history = {
        key: (g["date"].to_numpy(), g["unit_price"].to_numpy(dtype=float))
        for key, g in lots.sort_values("date").groupby(["artist", "country_code"])
    }

    def before(artist: str, country: str, date: pd.Timestamp) -> float:
        dates, prices = history.get((artist, country), (np.array([], "datetime64[ns]"), []))
        end = np.searchsorted(dates, np.datetime64(date), "left")
        start = np.searchsorted(dates, np.datetime64(date - pd.Timedelta(days=365)), "left")
        return float(np.mean(prices[start:end])) if end > start else np.nan

    keys = zip(table["artist"], table["country_code"], table["date"], strict=True)
    return pd.Series([before(*key) for key in keys], index=table.index)


def leak_size(lots: pd.DataFrame, table: pd.DataFrame) -> list[str]:
    """How much better does the leaking column look than an honest one?"""
    honest = honest_mean(lots, table)
    in_year = lots.groupby(["artist", "year", "country_code"]).size().rename("n").reset_index()
    n = table[["artist", "year", "country_code"]].merge(in_year, how="left")["n"]
    usable = honest.gt(0) & table["cnt_mean"].gt(0)

    def r2(feature: pd.Series, rows: pd.Series) -> float:
        price = np.log(table.loc[rows, "unit_price"].astype(float))
        return float(np.corrcoef(np.log(feature[rows]), price)[0, 1] ** 2)

    out = ["| Lots | Count | `cnt_mean` | Honest version |", "|---|---:|---:|---:|"]
    groups = [("All with both", usable)]
    groups += [
        (f"{k} sold that year in that country", usable & n.eq(k).to_numpy()) for k in (1, 2, 5)
    ]
    for label, rows in groups:
        out.append(
            f"| {label} | {int(rows.sum()):,} | {r2(table['cnt_mean'], rows):.2f} "
            f"| {r2(honest, rows):.2f} |"
        )
    return out


def rolling_columns(table: pd.DataFrame) -> list[str]:
    """When an artist has two lots in one sale, does one lot's history hold the other's price?"""
    history = {
        artist: (g["date"].to_numpy(), g["price_usd"].to_numpy())
        for artist, g in table.sort_values("date", kind="stable").groupby("artist")
    }
    same_day = table.groupby(["artist", "date"])["artist"].transform("size").eq(2)
    same_sale = table.groupby(["artist", "sale"])["artist"].transform("size").eq(2)
    cases = peeks = honest = 0
    for (artist, date), pair in table[same_day & same_sale].groupby(["artist", "date"]):
        dates, prices = history[artist]
        past = prices[: np.searchsorted(dates, np.datetime64(date), "left")]
        price, published = pair["price_usd"].to_numpy(), pair["price_usd_prev_5_mean"].to_numpy()
        if len(past) == 0 or price[0] == price[1]:
            continue  # no history to compare with, or the two can't be told apart
        cases += 1
        with_other = [np.append(past, price[1 - i])[-5:].mean() for i in range(2)]
        peeks += bool(np.isclose(published, with_other, rtol=1e-4).any())
        honest += bool(np.isclose(published, past[-5:].mean(), rtol=1e-4).all())
    return [
        f"In {cases:,} sales an artist had exactly two lots. In **{pct(peeks / cases)}** of them, "
        "one lot's `price_usd_prev_5_mean` is exactly the average you get by including the other "
        f"lot's price. In {pct(honest / cases)}, both lots use only earlier sales.",
    ]


def career_columns(table: pd.DataFrame) -> list[str]:
    values = table.groupby(["artist", "year"])[list(CAREER_COLUMNS)].nunique()
    share = float((values <= 1).all(axis=1).mean())
    return [
        "`ranking`, `solo_show`, `group_show`, `fest_biennal`, `private_inst` and `public_inst` "
        f"hold one value per artist and calendar year (in {pct(share)} of artist-years). A sale in "
        "February would carry shows that opened in November. Lagged by one year they would be "
        "safe.",
    ]


def main() -> None:
    lots, table = load()
    lines = [
        "# Look-ahead audit: Lee et al.'s ready-made features",
        "",
        "*Generated by `python -I -m fineart.profiling.audit_lee_features`. Aggregates only.*",
        "",
        f"The authors' model table has {len(table):,} sold lots. Each column is rebuilt from "
        "`transactions.csv`; the percentages are the share of lots where our formula gives the "
        "published number.",
        "",
        "## Yearly columns: they include the lot's own price",
        "",
        "Rebuilt as the inflation-adjusted price per square inch over the **whole calendar year** "
        "of the sale, the lot itself and later sales included:",
        "",
        *year_columns(lots, table),
        "",
        "### How much that flatters a model",
        "",
        "R² of the log price per square inch on one feature. The honest version is the same "
        "average over the 365 days *before* the sale.",
        "",
        *leak_size(lots, table),
        "",
        "## Rolling columns: they include the same sale",
        "",
        "`price_usd_prev_5_mean` averages the artist's previous five *lots*, not five years.",
        "",
        *rolling_columns(table),
        "",
        "## Exhibition and ranking columns: whole-year figures",
        "",
        *career_columns(table),
        "",
        "## Verdict",
        "",
        "| Columns | Verdict |",
        "|---|---|",
        "| `*price_year`, `max_price`, `min_price`, `cnt_*`, `cot_*` | **Never use.** They contain "
        "the answer. |",
        "| `price_usd_prev_*`, `price_same_size_prev_*` | **Don't use.** Replaced by "
        "`artist_snapshot`. |",
        "| Exhibitions and ranking | **Not used.** Safe only with a one-year lag, and present only "
        "for sold lots up to 2012. |",
        "",
    ]
    path = REPORTS / "lee_feature_audit.md"
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
