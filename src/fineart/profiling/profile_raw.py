"""Profile the raw Phase 1 downloads and write reports/data_profile_raw.md.

Usage, from the repository root:

    uv run python -I -m fineart.profiling.profile_raw

It reads data/raw/ and writes only aggregate statistics (counts, ranges and
shares) and a few titles, never whole raw rows, so the report is safe to commit. ``-I`` runs Python
in isolated mode, a precaution for scripts that read downloaded files.

Why profile before cleaning? You can't design a schema or a cleaning rule for
data you haven't measured. This report answers questions such as "are unsold
lots present?", "how many rows are paintings?" and "which currencies appear?",
and those answers drive the Phase 1 schema and the Phase 2 cleaning.
"""

from __future__ import annotations

import csv
import unicodedata
from pathlib import Path

import pandas as pd

from fineart.paths import RAW, REPORTS

# Artists we care about across both wings. Matching ignores accents and case.
WATCHLIST = [
    "Monet", "Manet", "Degas", "Renoir", "Pissarro", "Sisley", "Cezanne", "Gauguin", "Gogh",
    "Cabanel", "Bouguereau", "Gerome", "Meissonier", "Corot", "Millet",
    "Rembrandt", "Vermeer", "Picasso", "Matisse",
]  # fmt: skip


# What Lee's numeric genre codes mean: one source of truth, shared with the database build.
CATEGORY_MAP = Path(__file__).parents[1] / "db" / "seeds" / "object_category_map.csv"
with CATEGORY_MAP.open(encoding="utf-8", newline="") as f:
    GENRE_CODES = {
        r["raw_key"]: r["object_category"].replace("_", " ")
        for r in csv.DictReader(f)
        if r["source_id"] == "lee2024_figshare"
    }


# ---------------------------------------------------------------- utilities


def read_csv(path: Path) -> tuple[pd.DataFrame, str, int]:
    """Read every column as text, trying UTF-8 then Windows-1252.

    Returns (frame, encoding, number of entirely empty columns dropped).
    Reading as text first means nothing is silently converted: we decide how to
    parse numbers and dates later, deliberately.
    """
    for encoding in ("utf-8", "cp1252"):
        try:
            frame = pd.read_csv(path, encoding=encoding, dtype=str, low_memory=False)
        except UnicodeDecodeError:
            continue
        before = frame.shape[1]
        frame = frame.dropna(axis=1, how="all")
        return frame, encoding, before - frame.shape[1]
    raise ValueError(f"{path}: not UTF-8 or Windows-1252")


def to_num(series: pd.Series) -> pd.Series:
    """'1,234.5' -> 1234.5; anything unparseable -> NaN."""
    cleaned = series.astype("string").str.replace(",", "", regex=False).str.strip()
    return pd.to_numeric(cleaned, errors="coerce")


def fold(text: str) -> str:
    """Lowercase and strip accents: 'Gérôme' -> 'gerome'."""
    decomposed = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def pct(x: float) -> str:
    return f"{x:.1%}"


class Report:
    """Collects Markdown lines."""

    def __init__(self) -> None:
        self.lines: list[str] = []

    def add(self, text: str = "") -> None:
        self.lines.append(text)

    def kv(self, rows: list[tuple[str, object]]) -> None:
        self.add("| Measure | Value |")
        self.add("|---|---|")
        for key, value in rows:
            self.add(f"| {key} | {value} |")
        self.add()

    def counts(self, series: pd.Series, title: str, top: int = 10) -> None:
        values = series.fillna("(missing)").astype(str).str.strip()
        counts = values.value_counts()
        total = len(values)
        self.add(f"**{title}** ({counts.size:,} distinct)")
        self.add()
        self.add("| Value | Rows | Share |")
        self.add("|---|---:|---:|")
        for value, n in counts.head(top).items():
            shown = value.replace("|", "/")[:60]
            self.add(f"| {shown} | {n:,} | {pct(n / total)} |")
        if counts.size > top:
            rest = counts.iloc[top:].sum()
            self.add(f"| *other {counts.size - top:,} values* | {rest:,} | {pct(rest / total)} |")
        self.add()

    def years(self, series: pd.Series, title: str) -> None:
        years = to_num(series).dropna().astype(int)
        if years.empty:
            self.add(f"**{title}:** no parseable years")
            self.add()
            return
        decades = (years // 10 * 10).value_counts().sort_index()
        self.add(f"**{title}:** {years.min()} to {years.max()} ({len(years):,} rows with a year)")
        self.add()
        self.add("| Decade | Rows |")
        self.add("|---|---:|")
        for decade, n in decades.items():
            self.add(f"| {decade}s | {n:,} |")
        self.add()

    def watchlist(self, names: pd.Series, title: str) -> None:
        folded = names.fillna("").map(fold)
        self.add(f"**{title}**")
        self.add()
        self.add("| Name contains | Rows |")
        self.add("|---|---:|")
        for name in WATCHLIST:
            n = int(folded.str.contains(fold(name), regex=False).sum())
            if n:
                self.add(f"| {name} | {n:,} |")
        self.add()

    def coverage(self, frame: pd.DataFrame, columns: list[str]) -> None:
        self.add("| Column | Filled |")
        self.add("|---|---:|")
        for column in columns:
            if column in frame.columns:
                self.add(f"| `{column}` | {pct(frame[column].notna().mean())} |")
        self.add()


# ---------------------------------------------------------------- sources


def profile_lee(report: Report) -> None:
    folder = RAW / "lee2024_figshare"
    tx, encoding, dropped = read_csv(folder / "transactions.csv")
    tx["genre"] = tx["genre"].str.strip()
    report.add("## Lee et al. (2024): `transactions.csv` (contemporary wing)")
    report.add()

    price = to_num(tx["price_usd"])
    shared_lot = int(tx["lot_num"].duplicated(keep=False).sum())
    # A price of "." with an estimate present is how a bought-in (unsold) lot looks.
    no_price = tx["price_usd"].str.strip().eq(".")
    no_price_with_estimate = (no_price & tx["estimate_min"].notna()).sum() / max(no_price.sum(), 1)
    report.kv(
        [
            ("Rows", f"{len(tx):,}"),
            ("Columns (after dropping empty ones)", f"{tx.shape[1]} ({dropped} empty dropped)"),
            ("Encoding", encoding),
            ("Distinct artists", f"{tx['artist_name'].str.strip().nunique():,}"),
            ("Distinct lot IDs (`lot_num`)", f"{tx['lot_num'].nunique():,}"),
            ("Rows sharing a `lot_num` with another row", f"{shared_lot:,}"),
            ("`price_usd` parseable", pct(price.notna().mean())),
            ("`price_usd` equal to 0", f"{int((price == 0).sum()):,}"),
            ("`price_usd` recorded as '.'", f"{no_price.sum():,} ({pct(no_price.mean())})"),
            ("...of which have a pre-sale estimate", pct(no_price_with_estimate)),
            ("`price_usd` median", f"${price.median():,.0f}"),
            ("`price_usd` 90th percentile", f"${price.quantile(0.9):,.0f}"),
            ("`price_usd` maximum", f"${price.max():,.0f}"),
        ]
    )  # fmt: skip

    report.add("### Field coverage")
    report.add()
    report.coverage(
        tx,
        [
            "year_of_artwork", "genre", "auction_house", "country", "event date",
            "bidding_currency", "currency", "Ham_Prem", "estimate_min", "estimate_max",
            "materials", "height", "width", "depth", "provenance", "img_link",
        ],
    )  # fmt: skip

    report.years(tx["event_year"], "Sale years")

    report.add("### When do unpriced rows appear?")
    report.add()
    report.add(
        "If unpriced rows are bought-in lots, their share should look like a buy-in rate "
        "(roughly 20-35%) and be lower at the major houses. If it jumps suddenly, the data "
        "source changed what it recorded, not the market."
    )
    report.add()
    year = to_num(tx["event_year"])
    by_year = no_price.groupby(year).agg(["size", "mean"])
    report.add("| Sale year | Rows | Share unpriced |")
    report.add("|---|---:|---:|")
    for y, row in by_year[by_year["size"] >= 500].iterrows():
        report.add(f"| {int(y)} | {int(row['size']):,} | {pct(row['mean'])} |")
    report.add()
    recent = year >= 2008
    majors = ["Christie", "Sotheby", "Phillips de Pury", "Phillips", "Bonhams"]
    house = tx["auction_house"].str.strip()
    report.add("| Auction house (sales 2008 onward) | Rows | Share unpriced |")
    report.add("|---|---:|---:|")
    for name in majors:
        m = recent & house.eq(name)
        report.add(f"| {name} | {int(m.sum()):,} | {pct(no_price[m].mean())} |")
    m = recent & ~house.isin(majors)
    report.add(f"| All other houses | {int(m.sum()):,} | {pct(no_price[m].mean())} |")
    report.add()

    report.counts(tx["genre"], "Genre")
    report.counts(tx["auction_house"], "Auction house")
    report.counts(tx["country"], "Country or city")
    report.counts(tx["currency"], "Sale currency")
    report.counts(tx["Ham_Prem"], "Price basis (`Ham_Prem`)")

    report.add("### Price relative to the pre-sale estimate")
    report.add()
    report.add(
        "Compares the price in the sale currency (`bidding_currency`) with `estimate_min` and "
        "`estimate_max`. *Assumes the estimates are in the sale currency; "
        "Phase 2 will verify this.*"
    )
    report.add()
    local = to_num(tx["bidding_currency"])
    low, high = to_num(tx["estimate_min"]), to_num(tx["estimate_max"])
    ok = local.gt(0) & low.gt(0) & high.ge(low)
    basis = tx["Ham_Prem"].fillna("(missing)")
    report.add("| Price basis | Lots with estimate | Below low | Within range | Above high |")
    report.add("|---|---:|---:|---:|---:|")
    for name in ["Hammer", "Premium", "(missing)"]:
        m = ok & basis.eq(name)
        n = int(m.sum())
        if n:
            below = (local[m] < low[m]).mean()
            above = (local[m] > high[m]).mean()
            within = 1 - below - above
            report.add(f"| {name} | {n:,} | {pct(below)} | {pct(within)} | {pct(above)} |")
    report.add()

    report.add("### Coded fields")
    report.add()
    report.add(
        "`genre`, `country`, `materials` and `est_currency` mostly hold numeric codes, and the "
        "dataset ships no codebook. Their distributions:"
    )
    report.add()
    report.counts(tx["materials"], "`materials` codes", top=8)
    report.counts(tx["est_currency"], "`est_currency` codes", top=6)

    hosts = tx["img_link"].fillna("").str.extract(r"src=\"https?://([^/\"]+)", expand=False)
    report.counts(hosts, "Image host (in `img_link`)", top=5)
    report.counts(tx["artist_name"].str.strip(), "Most frequent artists", top=15)

    ml, encoding, dropped = read_csv(folder / "df_for_ml_improved_up_to_2012.csv")
    report.add("## Lee et al. (2024): `df_for_ml_improved_up_to_2012.csv` (authors' model table)")
    report.add()
    train_share = to_num(ml["train"]).eq(1).mean() if "train" in ml.columns else float("nan")
    report.kv(
        [
            ("Rows", f"{len(ml):,}"),
            ("Columns", f"{ml.shape[1]}"),
            ("Rows flagged `train` = 1", pct(train_share)),
        ]
    )
    report.years(ml["year"], "Sale years")

    # The model table has one-hot Genre___* columns, and both files share case_id, so joining
    # them shows which column the authors gave each code. That is only what they *called* it:
    # the names turn out to be shifted, so test them against evidence that doesn't depend on
    # the codes (what the sale was called, whether lots have a depth, the dearest work).
    genre_cols = [c for c in ml.columns if c.startswith("Genre___")]
    labels = ml[genre_cols].apply(to_num).idxmax(axis=1).str.replace("Genre___", "", regex=False)
    joined = tx[["case_id", "genre"]].merge(
        pd.DataFrame({"case_id": ml["case_id"], "label": labels}), on="case_id"
    )
    table = pd.crosstab(joined["genre"], joined["label"])
    report.add("**What the `genre` codes mean**")
    report.add()
    report.add(
        f"The authors' column for each code comes from {len(joined):,} rows joined on `case_id`, "
        "with no disagreements. **But the column names are shifted.** The columns to the right "
        "don't depend on the codes: sales named for photographs hold code 2, print sales hold "
        "code 4, and codes 1 to 4 never have a depth, so none of them is sculpture. (The dearest "
        "works in codes 2 and 4 are unique canvases made with inkjet printing, which the source "
        "files by technique.) The meanings we use are in "
        "`src/fineart/db/seeds/object_category_map.csv`."
    )
    report.add()
    sale = tx["event name"].fillna("").str.lower()
    photo = sale.str.contains("photo")
    prints = sale.str.contains(r"print|multiple|edition|gra(?:f|ph)i[ck]")
    usd = to_num(tx["price_usd"])
    report.add(
        "| Code | Authors' column | We use | Lots | In photo-only sales | In print-only sales "
        "| With a depth | Dearest work |"
    )
    report.add("|---|---|---|---:|---:|---:|---:|---|")
    for code, row in table.iterrows():
        lots = tx["genre"].eq(code)
        top = tx.loc[usd.where(lots).idxmax()]
        report.add(
            f"| {code} | {row.idxmax()} | {GENRE_CODES[code]} | {int(lots.sum()):,} "
            f"| {pct((photo & ~prints)[lots].mean())} | {pct((prints & ~photo)[lots].mean())} "
            f"| {pct(to_num(tx['depth'])[lots].gt(0).mean())} "
            f"| {top['artist_name'].strip()}, *{top['lot_title'].strip()}* |"
        )
    report.add()
    paintings = tx["genre"].isin(["1", "Paintings"])
    report.add(
        f"That gives **{int(paintings.sum()):,} painting rows** in `transactions.csv` "
        f"({pct(paintings.mean())}), counting code 1 and rows labelled 'Paintings' in text."
    )
    report.add()
    report.add(
        "Columns such as `price_usd_prev_5_mean` summarise an artist's earlier sales. Phase 2 must "
        "check they use **only sales before** each lot's date. If they don't, they leak future "
        "information into the model."
    )
    report.add()


def profile_getty(report: Report, key: str, file: str, label: str) -> None:
    frame, encoding, dropped = read_csv(RAW / key / file)
    report.add(f"## {label}")
    report.add()
    object_id = "goupil_object_ID" if "goupil_object_ID" in frame.columns else "Knoedler Number"
    ulan = frame.get("Artist ULAN ID 1")
    rows = [
        ("Rows (transactions)", f"{len(frame):,}"),
        ("Columns (after dropping empty ones)", f"{frame.shape[1]} ({dropped} empty dropped)"),
        ("Encoding", encoding),
        (f"Distinct objects (`{object_id}`)", f"{frame[object_id].nunique():,}"),
        ("Distinct artists", f"{frame['Artist Name 1'].nunique():,}"),
    ]
    if ulan is not None:
        rows.append(("Rows with a Getty ULAN artist ID", pct(to_num(ulan).notna().mean())))
    report.kv(rows)

    report.add("### Field coverage")
    report.add()
    report.coverage(
        frame,
        [
            "Dimensions", "Entry Date-Year", "Sale Date-Year", "Purch. Amount", "Purch. Currency",
            "Cost Translation", "Cost Currency", "Price Amount 1", "Price Currency 1",
            "Price Amount", "Price Currency", "Buyer Name 1", "Seller Name 1", "Present Loc Inst",
        ],
    )  # fmt: skip

    report.counts(frame["Transaction"], "Transaction type")
    report.years(frame["Entry Date-Year"], "Year the work entered stock")
    report.years(frame["Sale Date-Year"], "Year the work was sold")
    for column in ["Price Currency 1", "Price Currency", "Purch. Currency", "Cost Currency"]:
        if column in frame.columns:
            report.counts(frame[column], f"Currency (`{column}`)", top=6)
    report.counts(frame["Genre"], "Genre")
    report.counts(frame["Object Type"], "Object type", top=6)

    # "Art. Authority 1" is the Getty's standardised artist name. "Artist Name 1" is
    # the name as written in the ledger (e.g. "Corot", "J.B.C. Corot").
    authority = frame["Art. Authority 1"]
    damaged = authority.fillna("").str.contains("\ufffd", regex=False).mean()
    report.add(
        f"Artist names as written in the ledger: {frame['Artist Name 1'].nunique():,} distinct. "
        f"Standardised authority names: {authority.nunique():,} distinct. "
        f"Authority names containing a damaged character (U+FFFD): {pct(damaged)}."
    )
    report.add()
    report.counts(authority, "Most frequent artists (authority name)", top=15)
    report.watchlist(authority, "Watch-list artists (authority name)")


# ---------------------------------------------------------------- main


def main() -> None:
    report = Report()
    report.add("# Raw data profile (generated)")
    report.add()
    report.add(
        "*Generated by `src/fineart/profiling/profile_raw.py` from the files in `data/raw/`. "
        "Aggregates only. Re-run after any new download; don't edit by hand.*"
    )
    report.add()
    profile_lee(report)
    for key, file, label in [
        ("getty_goupil", "goupil.csv", "Getty: Goupil stock books (historical wing)"),
        ("getty_knoedler", "knoedler.csv", "Getty: Knoedler stock books (historical wing)"),
    ]:
        profile_getty(report, key, file, label)

    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / "data_profile_raw.md"
    out.write_text("\n".join(report.lines), encoding="utf-8")
    print(f"Wrote {out.relative_to(REPORTS.parent)} ({len(report.lines)} lines)")


if __name__ == "__main__":
    main()
