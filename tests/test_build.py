"""Build a small database from hand-made sample files and check the loading rules.

The sample rows copy the quirks found in the real data: a Windows-1252 file,
a price recorded as '.', a currency recorded as '4', a cost the Getty marked
"[rayé]", a duplicated record number, a painting on paper, a month of 0, an
auction-house name with an HTML code in it, a blank currency, a franc
before and after the 1960 redenomination, prices that include the buyer's
premium, sizes written width first or in "ft.", and a qualifier in French.

Small stand-ins for the macro files are written too, with round numbers so the
expected dollar values can be worked out by hand (see make_macro).
"""

import csv
import math
import shutil
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from fineart.db.build import DERIVED_CHECKS, BuildError, build, check_models

LEE_COLUMNS = [
    "case_id", "sales_id", "lot_num", "artist_name", "lot_title", "nationality",
    "Year of Birth", "year_of_artwork", "genre", "auction_house", "country", "lot",
    "price_usd", "event name", "event date", "event_year", "bidding_currency", "currency",
    "Ham_Prem", "estimate_min", "estimate_max", "est_currency", "materials",
    "height", "width", "depth", "provenance",
]  # fmt: skip
LEE_ROWS = [
    # Genre codes: 1 = painting, 4 = print (see object_category_map.csv).
    # A sold painting, hammer price, estimate code 0 (USD).
    ["1", "10", "501", "Pierre Soulages", "Noir lumière", "French", "1919", "1990", "1",
     "Christie", "New York", "Lot 1", "100000", "Post-War", "May 10, 2010", "2010",
     "100,000", "USD", "Hammer", "80,000", "120,000", "0", "3", "40", "30", "0", ""],
    # A painting with no price but an estimate: a bought-in lot (code 2 = GBP).
    ["2", "10", "502", "Pierre Soulages", "Peinture", "French", "1919", "1985", "1",
     "Sotheby", "London", "Lot 2", ".", "Contemporary", "June 30, 2011", "2011",
     "", "", "", "50,000", "70,000", "2", "3", "50", "40", "0", ""],
    # A print sold in GBP, buyer's premium included; this row teaches code 2 = GBP.
    ["3", "11", "503", "David Hockney", "Pool", "British", "1937", "1980", "4",
     "Sotheby", "London", "Lot 3", "2400", "Prints", "June 30, 2011", "2011",
     "1,500", "GBP", "Premium", "1,000", "1,500", "2", "8", "20", "20", "0", ""],
    # A work on paper sold in EUR, at a house whose '&' was exported as an HTML code.
    # Width 0: not recorded.
    ["4", "12", "504", "Gerhard Richter", "Ohne Titel", "German", "1932", "1999",
     "Works on Paper", "Karl &amp; Faber", "Munich", "Lot 4", "13000", "Art", "May 1, 2008",
     "2008", "10,000", "EUR", "Hammer", "8,000", "12,000", "1", "17", "10", "0", "0", ""],
    # A Beijing lot whose currency was exported as a bare '4' (yuan).
    ["5", "13", "505", "Zeng Fanzhi", "Mask", "Chinese", "1964", "1996", "1",
     "Poly International Auction", "Beijing", "Lot 5", "15000", "Spring", "June 4, 2010",
     "2010", "100,000", "4", "Premium", "90,000", "110,000", "4", "3", "70", "60", "0", ""],
    # Phillips under its 2000s name. A $400,000 hammer plus its premium: 25% of the first
    # $50,000 and 20% of the next $350,000 = $482,500.
    ["6", "14", "506", "Gerhard Richter", "Abstraktes Bild", "German", "1932", "1990", "1",
     "Phillips de Pury", "New York", "Lot 6", "482500", "Evening Sale", "November 9, 2009",
     "2009", "482,500", "USD", "Premium", "400,000", "600,000", "0", "3", "40", "30", "0", ""],
]  # fmt: skip

DATE_COLUMNS = [
    "Entry Date-Year", "Entry Date-Month", "Entry Date-Day",
    "Sale Date-Year", "Sale Date-Month", "Sale Date-Day",
]  # fmt: skip
GOUPIL_COLUMNS = [
    "PI Record No.", "goupil_object_ID", "Artist Name 1", "Art. Authority 1", "Nationality 1",
    "Attrib Mod 1", "Artist ULAN ID 1", "Title", "Genre", "Object Type", "Materials",
    "Dimensions", "Present Loc Inst", *DATE_COLUMNS, "Transaction", "Seller Name 1",
    "Buyer Name 1", "Price Amount 1", "Price Currency 1", "Cost Translation", "Cost Currency",
]  # fmt: skip
GOUPIL_ROWS = [
    ["G-1", "g-object-1", "Monet", "MONET, CLAUDE", "French", "", "500019484", "Marine",
     "Paysage", "Peinture", "", "54 X 65", "", "1872", "3", "2", "1872", "5", "14",
     "Vendu", "", "Durand", "1000", "francs", "800", "francs"],
    # Same object back in stock; month 0 = not recorded; a struck-through cost.
    # (Goupil sizes are centimetres, height first: 54 high, 65 wide.)
    ["G-2", "g-object-1", "Monet", "MONET, CLAUDE", "French", "", "500019484", "Marine",
     "Paysage", "Peinture", "", "54 X 65", "", "1880", "0", "0", "", "", "",
     "Non vendu", "", "", "", "", "580 [rayé]", ""],
    # A record number that appears twice; a "painting" whose medium is paper;
    # a cost with the currency left blank, bought before 1870; a copy ("copie d'après").
    ["G-3", "g-object-2", "Cabanel", "CABANEL, ALEXANDRE", "French", "copie d'après",
     "500017530", "Etude", "Portrait", "Peinture", "Papier", "", "", "1865", "1", "1", "", "",
     "", "Annulé", "", "", "", "", "300", ""],
    ["G-3", "g-object-2", "Cabanel", "CABANEL, ALEXANDRE", "French", "copie d'après",
     "500017530",
     "Etude", "Portrait", "Peinture", "Papier", "", "", "1865", "1", "1", "", "", "",
     "Annulé", "", "", "", "", "300", ""],
]  # fmt: skip

KNOEDLER_COLUMNS = [
    "PI Record No.", "Knoedler Number", "Artist Name 1", "Art. Authority 1", "Nationality 1",
    "Attrib Mod 1", "Title", "Genre", "Object Type", "Materials", "Dimensions",
    "Present Loc Inst", *DATE_COLUMNS, "Transaction", "Seller Name 1", "Buyer Name 1",
    "Price Amount", "Price Currency", "Purch. Amount", "Purch. Currency",
]  # fmt: skip
KNOEDLER_ROWS = [
    # No ULAN ID here: it must come from Goupil's authority names. Knoedler sizes are
    # inches, width first: 36 1/4 wide, 28 3/4 high.
    ["K-1", "100", "C. Monet", "MONET, CLAUDE", "French", "", "Haystack", "Landscape",
     "Painting", "C [canvas]", "36 1/4 x 28 3/4", "", "1904", "11", "2", "1905", "3", "2",
     "Sold", "Durand-Ruel", "Mr. X", "5000", "dollars", "3000", "francs"],
    ["K-2", "100", "Anon.", "[ANONYMOUS]", "", "school", "Haystack", "Landscape", "Painting",
     "", "", "", "1910", "1", "1", "", "", "", "Unsold", "", "", "", "", "", ""],
    ["K-3", "", "Rodin", "RODIN, AUGUSTE", "French", "", "Bust", "Portrait", "Sculpture", "",
     "", "", "1920", "6", "1", "", "", "", "Expensed", "", "", "", "", "200", "cadre compris"],
    # Bought in Paris after the 1960 redenomination: new francs. A size in "ft.": feet,
    # or framed?
    ["K-4", "200", "Dubuffet", "DUBUFFET, JEAN", "French", "", "Paysage", "Landscape",
     "Painting", "", "21 3/4 x 18 ft.", "", "1962", "3", "1", "1963", "4", "2", "Sold",
     "Galerie X", "Mr. Y", "20000", "dollars", "50000", "francs"],
]  # fmt: skip

# Stand-in macro data. JST rates are units of local currency per dollar at year end.
FRA_1872_YEAR_END = 0.0512  # 0.05 in every other year before 1960, so 1872 uses the midpoint


def jst_row(iso: str, year: int) -> dict:
    xrusd = {
        "USA": 1.0,
        "FRA": FRA_1872_YEAR_END if year == 1872 else (0.05 if year < 1960 else 5.0),
        "GBR": 0.2,
        "DEU": 4e-12 if year < 1924 else 4.0,
    }[iso]
    return {
        "year": year,
        "country": iso,
        "iso": iso,
        "cpi": 8.0,
        "xrusd": xrusd,
        "stir": 3.0,
        "ltrate": 4.0,
        "eq_tr": 0.05,
        "bond_tr": 0.03,
        "housing_tr": 0.04,
        "safe_tr": 0.02,
    }


def fred_cpi(year: int) -> float:
    """The stand-in BLS index: 10 in 1913, rising by 2 a year (234 in 2025)."""
    return 10.0 + (year - 1913) * 2


def make_macro(raw: Path) -> None:
    jst = pd.DataFrame(
        [jst_row(iso, y) for iso in ("USA", "FRA", "GBR", "DEU") for y in range(1870, 2021)]
    )
    (raw / "jst_macrohistory").mkdir(parents=True, exist_ok=True)
    jst.to_excel(raw / "jst_macrohistory/JSTdatasetR6.xlsx", index=False)
    months = [
        [f"{y}-{m:02d}-01", "" if (y, m) == (2025, 10) else f"{fred_cpi(y):.3f}"]
        for y in range(1913, 2026) for m in range(1, 13)
    ]  # fmt: skip
    write_csv(raw / "fred_cpi/CPIAUCNS.csv", ["observation_date", "CPIAUCNS"], months, "utf-8")


def write_csv(path: Path, columns, rows, encoding: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding=encoding, newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)


def make_raw(
    root: Path, goupil_rows=GOUPIL_ROWS, lee_rows=LEE_ROWS, knoedler_rows=KNOEDLER_ROWS
) -> Path:
    raw = root / "raw"
    write_csv(raw / "lee2024_figshare/transactions.csv", LEE_COLUMNS, lee_rows, "cp1252")
    write_csv(raw / "getty_goupil/goupil.csv", GOUPIL_COLUMNS, goupil_rows, "utf-8-sig")
    write_csv(raw / "getty_knoedler/knoedler.csv", KNOEDLER_COLUMNS, knoedler_rows, "utf-8-sig")
    make_macro(raw)
    return raw


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    root = tmp_path_factory.mktemp("build")
    result = build(
        raw_dir=make_raw(root),
        work_dir=root / "work",
        db_path=root / "fineart.duckdb",
        report_path=root / "summary.md",
    )
    con = duckdb.connect(str(result.db_path), read_only=True)
    yield con
    con.close()


def one(con, sql, *params):
    return con.execute(sql, list(params)).fetchone()


def test_every_raw_row_becomes_one_event(db):
    counts = dict(db.execute("SELECT source_id, count(*) FROM event GROUP BY 1").fetchall())
    assert counts == {"lee2024_figshare": 6, "getty_goupil": 4, "getty_knoedler": 4}


def test_windows_1252_text_is_decoded(db):
    assert one(db, "SELECT title FROM artwork WHERE artwork_id = 'lee:1'") == ("Noir lumière",)


def test_unpriced_lee_lot_is_an_inferred_buy_in(db):
    outcome = one(db, "SELECT outcome, outcome_inferred FROM event WHERE event_id = 'lee:2'")
    assert outcome == ("bought_in", True)
    assert one(db, "SELECT outcome_inferred FROM event WHERE event_id = 'lee:1'") == (False,)
    # No price row is invented for it, but its estimate is kept, in GBP.
    amounts = db.execute(
        "SELECT amount_type, amount, currency FROM event_amount WHERE event_id = 'lee:2' ORDER BY 1"
    ).fetchall()
    assert amounts == [("estimate_high", 70000.0, "GBP"), ("estimate_low", 50000.0, "GBP")]


def test_lee_price_keeps_original_currency_and_basis(db):
    row = one(
        db,
        "SELECT amount, currency, price_basis FROM event_amount "
        "WHERE event_id = 'lee:3' AND amount_type = 'price' AND NOT is_source_conversion",
    )
    assert row == (1500.0, "GBP", "premium")


def test_bare_4_currency_is_yuan(db):
    rows = db.execute(
        "SELECT DISTINCT currency FROM event_amount WHERE event_id = 'lee:5' "
        "AND NOT is_source_conversion"
    ).fetchall()
    assert rows == [("CNY",)]


def test_sale_is_house_name_and_date_not_sales_id(db):
    # Lots 1 and 2 share sales_id 10 (an artist ID) but are different sales.
    sql = "SELECT sale_id FROM event WHERE event_id = ?"
    assert one(db, sql, "lee:1") != one(db, sql, "lee:2")
    # Lots 2 and 3: same house, sale name differs ('Contemporary' vs 'Prints').
    assert one(db, "SELECT count(*) FROM sale") == (6,)


def test_the_painting_line(db):
    categories = dict(db.execute("SELECT artwork_id, object_category FROM artwork").fetchall())
    assert categories["lee:1"] == "painting"
    assert categories["lee:3"] == "print"
    assert categories["lee:4"] == "work_on_paper"
    assert categories["goupil:g-object-2"] == "work_on_paper"  # "Peinture" on "Papier"
    assert categories["knoedler:pi:K-3"] == "sculpture"


def test_dealer_dates_keep_their_precision(db):
    sale = "SELECT event_date::TEXT, date_precision FROM event WHERE event_id = 'goupil:G-1'"
    assert one(db, sale) == ("1872-05-14", "day")
    # Entry month 0 means "not recorded": the year is kept, the month is not invented.
    entry = "SELECT acquired_year, event_date FROM event WHERE event_id = 'goupil:G-2'"
    assert one(db, entry) == (1880, None)


def test_unparseable_amount_keeps_its_text(db):
    row = one(
        db,
        "SELECT amount, amount_raw FROM event_amount "
        "WHERE event_id = 'goupil:G-2' AND amount_type = 'purchase_cost'",
    )
    assert row == (None, "580 [rayé]")


def test_duplicate_record_numbers_get_unique_ids(db):
    ids = [r[0] for r in db.execute(
        "SELECT event_id FROM event WHERE event_id LIKE 'goupil:G-3%' ORDER BY 1"
    ).fetchall()]  # fmt: skip
    assert ids == ["goupil:G-3#1", "goupil:G-3#2"]


def test_knoedler_artist_gets_ulan_id_through_goupil(db):
    assert one(db, "SELECT artist_id FROM event WHERE event_id = 'knoedler:K-1'") == (
        "ulan:500019484",
    )
    sources = one(db, "SELECT list(DISTINCT source_id ORDER BY source_id) FROM event "
                      "WHERE artist_id = 'ulan:500019484'")[0]  # fmt: skip
    assert sources == ["getty_goupil", "getty_knoedler"]


def test_group_names_are_flagged(db):
    row = one(db, "SELECT is_group_or_anonymous FROM artist WHERE display_name = '[ANONYMOUS]'")
    assert row == (True,)


def test_one_artwork_can_have_several_events(db):
    assert one(db, "SELECT count(*) FROM event WHERE artwork_id = 'knoedler:100'") == (2,)


def test_non_currency_text_maps_to_unknown(db):
    row = one(
        db,
        "SELECT currency, currency_raw FROM event_amount "
        "WHERE event_id = 'knoedler:K-3' AND amount_type = 'purchase_cost'",
    )
    assert row == (None, "cadre compris")


def test_unmapped_value_stops_the_build(tmp_path):
    changed = [list(GOUPIL_ROWS[0])]
    changed[0][GOUPIL_COLUMNS.index("Transaction")] = "Vendu en partie"  # not in outcome_map
    db_path = tmp_path / "fineart.duckdb"
    with pytest.raises(BuildError, match="vendu en partie"):
        build(
            raw_dir=make_raw(tmp_path, goupil_rows=changed),
            work_dir=tmp_path / "work",
            db_path=db_path,
            report_path=None,
        )
    assert not db_path.exists()  # nothing half-built is published


# ---------------------------------------------------------------- Phase 2: derived tables


def house(con, venue_raw):
    return one(
        con,
        "SELECT house_name, house_group, group_relation, house_tier FROM house WHERE venue_raw = ?",
        venue_raw,
    )


def test_house_names_are_decoded_and_grouped(db):
    assert house(db, "Karl &amp; Faber") == ("Karl & Faber", "Karl & Faber", None, "other")
    assert house(db, "Phillips de Pury") == ("Phillips de Pury", "Phillips", "rename", "major")
    assert house(db, "Christie") == ("Christie", "Christie's", "display", "major")
    # The raw name on the event is never changed.
    assert one(db, "SELECT venue FROM event WHERE event_id = 'lee:4'") == ("Karl &amp; Faber",)


def test_dealers_are_not_auction_houses(db):
    assert one(db, "SELECT count(*) FROM house WHERE source_id <> 'lee2024_figshare'") == (0,)


def test_unknown_html_code_stops_the_build(tmp_path):
    changed = [list(row) for row in LEE_ROWS]
    changed[0][LEE_COLUMNS.index("auction_house")] = "Ader &eacute;tude"
    with pytest.raises(BuildError, match="HTML code"):
        build(
            raw_dir=make_raw(tmp_path, lee_rows=changed),
            work_dir=tmp_path / "work",
            db_path=tmp_path / "fineart.duckdb",
            report_path=None,
        )


def value(con, event_id, amount_type):
    return one(
        con,
        "SELECT fx_method, amount_usd, amount_usd_2025, currency, currency_assumed, value_year "
        "FROM amount_value WHERE event_id = ? AND amount_type = ?",
        event_id,
        amount_type,
    )


def test_cpi_is_bls_from_1913_and_linked_to_jst_before(db):
    assert one(db, "SELECT cpi, series FROM us_cpi WHERE year = 1913") == (10.0, "bls")
    # JST says 8.0 in 1913 and 8.0 in 1872, so 1872 is rescaled to meet BLS: 8.0 x 10/8.
    assert one(db, "SELECT cpi, series FROM us_cpi WHERE year = 1872") == (10.0, "jst_linked")
    # October 2025 was never published: the 2025 average uses 11 months.
    assert one(db, "SELECT cpi, months FROM us_cpi WHERE year = 2025") == (234.0, 11)


def test_lee_price_uses_the_datasets_own_dollars(db):
    method, usd, usd_2025, *_ = value(db, "lee:1", "price")
    assert (method, usd) == ("source", 100_000)
    assert usd_2025 == pytest.approx(100_000 * fred_cpi(2025) / fred_cpi(2010))


def test_estimates_use_the_rate_their_sale_used(db):
    # Lot 4 sold for 10,000 EUR = 13,000 USD, so its sale used 1.3 dollars per euro.
    assert value(db, "lee:4", "estimate_low")[:2] == ("sale_implied", pytest.approx(10_400))
    # Lot 5: 100,000 yuan = 15,000 USD, a currency JST doesn't cover.
    assert value(db, "lee:5", "estimate_high")[:2] == ("sale_implied", pytest.approx(16_500))


def test_bought_in_lot_with_no_sold_neighbour_uses_jst(db):
    # Lot 2 was bought in, alone in its sale: JST's pound (0.2 per dollar) gives 5 dollars.
    assert value(db, "lee:2", "estimate_high")[:2] == ("jst_midyear", pytest.approx(350_000))


def test_year_rate_is_the_midpoint_of_the_year_ends(db):
    method, usd, usd_2025, *_ = value(db, "goupil:G-1", "price")
    rate = (0.05 * FRA_1872_YEAR_END) ** 0.5  # new francs per dollar, mid-1872
    assert method == "jst_midyear"
    assert usd == pytest.approx(1000 * 0.01 / rate)  # 1,000 old francs = 10 new francs
    assert usd_2025 == pytest.approx(usd * fred_cpi(2025) / 10.0)


def test_old_and_new_francs(db):
    # 1904: 3,000 old francs = 30 new francs = 600 dollars at 0.05 new francs per dollar.
    assert value(db, "knoedler:K-1", "purchase_cost")[1] == pytest.approx(600)
    # 1962: 50,000 new francs at 5 per dollar = 10,000 dollars, not 100.
    assert value(db, "knoedler:K-4", "purchase_cost")[1] == pytest.approx(10_000)


def test_purchase_cost_belongs_to_the_purchase_year(db):
    assert value(db, "knoedler:K-1", "purchase_cost")[5] == 1904  # sold in 1905
    assert value(db, "knoedler:K-1", "price")[:2] == ("usd", 5_000)


def test_blank_goupil_currency_is_francs_and_pre_1870_stays_in_francs(db):
    method, usd, usd_2025, currency, assumed, year = value(db, "goupil:G-3#1", "purchase_cost")
    assert (currency, assumed, year) == ("FRF", True, 1865)
    assert (method, usd, usd_2025) == ("before_1870", None, None)


def test_unsupported_currency_default_stops_the_build(tmp_path):
    """If Goupil's filled-in currencies were mostly dollars, 'blank means francs' must fail."""
    changed = [list(row) for row in GOUPIL_ROWS]
    for column in ("Price Currency 1", "Cost Currency"):
        changed[0][GOUPIL_COLUMNS.index(column)] = "dollars"
    with pytest.raises(BuildError, match="currency defaults"):
        build(
            raw_dir=make_raw(tmp_path, goupil_rows=changed),
            work_dir=tmp_path / "work",
            db_path=tmp_path / "fineart.duckdb",
            report_path=None,
        )


def test_missing_macro_file_says_how_to_download_it(tmp_path):
    raw = make_raw(tmp_path)
    (raw / "fred_cpi/CPIAUCNS.csv").unlink()
    with pytest.raises(BuildError, match="--stage phase2"):
        build(raw_dir=raw, work_dir=tmp_path / "work", db_path=tmp_path / "db", report_path=None)


# ---------------------------------------------------------------- hammer prices


def hammer(con, event_id):
    return one(
        con,
        "SELECT hammer, hammer_method, schedule_from::TEXT, flat_rate FROM hammer_price "
        "WHERE event_id = ?",
        event_id,
    )


def test_premium_comes_out_by_the_house_schedule(db):
    # Phillips, New York, 2009: 25% to $50,000, 20% to $1m. $482,500 paid = $400,000 hammer.
    assert hammer(db, "lee:6") == (400_000, "schedule", "2008-06-29", None)
    # Sotheby's London, 2011: 25% of a hammer under 25,000 pounds. 1,500 paid = 1,200.
    assert hammer(db, "lee:3") == (1_200, "schedule", "2008-06-25", None)
    # In dollars, at the rate Lee used for the price: 2,400 x 1,200 / 1,500.
    row = one(db, "SELECT hammer_price_usd FROM v_event_value WHERE event_id = 'lee:3'")
    assert row == (pytest.approx(1_920),)


def test_recorded_hammer_prices_are_kept(db):
    assert hammer(db, "lee:1") == (100_000, "recorded", None, None)


def test_house_with_no_schedule_gets_the_default_rate(db):
    # Poly International has no schedule and too few lots to fit one: 25%.
    assert hammer(db, "lee:5") == (80_000, "default_rate", None, 0.25)


# Round hammer prices; with any premium added, most of them stop being round.
HAMMERS = range(41_000, 71_000, 1_000)


def lee_lot(case_id: int, house: str, sale: str, hammer: int, rate: float) -> list[str]:
    """A New York lot sold on 12 May 2010 for hammer x (1 + rate), recorded with the premium."""
    price = round(hammer * (1 + rate))
    return [
        str(case_id), "99", str(case_id), "Test Artist", f"Work {case_id}", "American", "1950",
        "2000", "1", house, "New York", f"Lot {case_id}", str(price), sale, "May 12, 2010",
        "2010", f"{price:,}", "USD", "Premium", f"{hammer * 0.8:,.0f}", f"{hammer * 1.2:,.0f}",
        "0", "3", "40", "30", "0", "",
    ]  # fmt: skip


def build_with(tmp_path, lots):
    return build(
        raw_dir=make_raw(tmp_path, lee_rows=LEE_ROWS + lots),
        work_dir=tmp_path / "work",
        db_path=tmp_path / "fineart.duckdb",
        report_path=None,
    )


@pytest.fixture(scope="module")
def premium_db(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("premium")
    charity = [lee_lot(100 + i, "Christie", "Benefit Auction", h, 0.0) for i, h in
               enumerate(HAMMERS[:8])]  # fmt: skip
    testhaus = [lee_lot(200 + i, "Testhaus", "Evening Sale", h, 0.24) for i, h in
                enumerate(HAMMERS)]  # fmt: skip
    result = build_with(tmp, charity + testhaus)
    con = duckdb.connect(str(result.db_path), read_only=True)
    yield con
    con.close()


def test_charity_sale_with_round_prices_charged_no_premium(premium_db):
    # Recorded "with premium", but every price is round: the house charged none.
    assert hammer(premium_db, "lee:100") == (41_000, "no_premium", None, None)


def test_house_rate_is_fitted_from_its_prices(premium_db):
    # 30 lots at a house with no schedule: 24% is the rate that turns them back into round
    # hammer prices.
    assert hammer(premium_db, "lee:201") == (42_000, "house_rate", None, 0.24)
    fit = one(premium_db, "SELECT lots, rate, round_share, accepted FROM premium_rate_fit "
                          "WHERE house_group = 'Testhaus'")  # fmt: skip
    assert fit == (30, 0.24, 1.0, True)


def test_wrong_premium_schedule_stops_the_build(tmp_path):
    """If Christie's had charged 20%, its 25% schedule would leave the hammers unround."""
    lots = [lee_lot(100 + i, "Christie", "Evening Sale", h, 0.20) for i, h in
            enumerate(HAMMERS[:20])]  # fmt: skip
    with pytest.raises(BuildError, match="premium schedules that do not turn"):
        build_with(tmp_path, lots)


def test_default_premium_rate_must_match_the_fitted_rates(tmp_path):
    """The 25% default is only kept while houses with enough data charge about that."""
    lots = [lee_lot(200 + i, "Testhaus", "Evening Sale", h, 0.18) for i, h in
            enumerate(HAMMERS)]  # fmt: skip
    with pytest.raises(BuildError, match="default premium rate"):
        build_with(tmp_path, lots)


# ---------------------------------------------------------------- sizes, supports, attributions


def size(con, artwork_id):
    return one(
        con,
        "SELECT round(height_cm, 2), round(width_cm, 2), orientation, size_status "
        "FROM artwork_physical WHERE artwork_id = ?",
        artwork_id,
    )


def test_each_book_is_read_in_its_own_units_and_order(db):
    # Goupil "54 X 65": centimetres, height first.
    assert size(db, "goupil:g-object-1") == (54, 65, "landscape", "parsed")
    # Knoedler "36 1/4 x 28 3/4": inches, width first. 28.75 in high, 36.25 in wide.
    assert size(db, "knoedler:100") == (73.03, 92.08, "landscape", "parsed")
    # Lee: separate columns in inches. 40 in high, 30 in wide.
    assert size(db, "lee:1") == (101.6, 76.2, "portrait", "parsed")


def test_unreadable_sizes_are_not_guessed(db):
    assert size(db, "lee:4") == (None, None, None, "unparsed")  # a width of 0
    assert size(db, "knoedler:200") == (None, None, None, "unparsed")  # "ft.": feet or framed?
    assert size(db, "goupil:g-object-2") == (None, None, None, "none")  # no size recorded


def test_support_is_read_from_the_medium(db):
    assert one(db, "SELECT support FROM artwork_physical WHERE artwork_id = 'knoedler:100'") == (
        "canvas",
    )


def test_attribution_qualifiers(db):
    sql = "SELECT attribution FROM event_attribution WHERE event_id = ?"
    assert one(db, sql, "goupil:G-3#1") == ("copy",)  # "copie d'après": accents folded
    assert one(db, sql, "knoedler:K-2") == ("school",)
    assert one(db, sql, "lee:1") == ("full",)  # no qualifier
    sql = "SELECT attribution, height_cm FROM v_event_value WHERE event_id = 'knoedler:K-1'"
    row = one(db, sql)
    assert row == ("full", pytest.approx(73.025))


def test_unknown_attribution_stops_the_build(tmp_path):
    changed = [list(row) for row in GOUPIL_ROWS]
    changed[0][GOUPIL_COLUMNS.index("Attrib Mod 1")] = "atelier de"  # workshop: no rule yet
    with pytest.raises(BuildError, match="attribution qualifiers"):
        build(
            raw_dir=make_raw(tmp_path, goupil_rows=changed),
            work_dir=tmp_path / "work",
            db_path=tmp_path / "fineart.duckdb",
            report_path=None,
        )


def test_sizes_read_the_wrong_way_round_stop_the_build(tmp_path):
    """50 Knoedler landscapes written height first would come out taller than wide."""
    landscapes = [
        [f"K-{100 + i}", "", "Anon.", "[ANONYMOUS]", "", "", f"View {i}", "Landscape",
         "Painting", "", "20 x 30", "", "1900", "1", "1", "", "", "", "Unsold", "", "", "",
         "", "", ""]
        for i in range(50)
    ]  # fmt: skip
    with pytest.raises(BuildError, match="wrong way round"):
        build(
            raw_dir=make_raw(tmp_path, knoedler_rows=KNOEDLER_ROWS + landscapes),
            work_dir=tmp_path / "work",
            db_path=tmp_path / "fineart.duckdb",
            report_path=None,
        )


# ---------------------------------------------------------------- Lee's category codes


def lee_row(case_id, artist, title, genre, sale):
    """One sold Lee lot, of the given genre code, in the given sale."""
    return [
        str(case_id), "", str(case_id), artist, title, "", "1950", "1990", genre, "Sotheby",
        "New York", f"Lot {case_id}", "5000", sale, "May 12, 2010", "2010", "5,000", "USD",
        "Hammer", "4,000", "6,000", "0", "3", "20", "30", "0", "",
    ]  # fmt: skip


def test_a_famous_work_in_the_wrong_category_stops_the_build(tmp_path):
    """Lee's own table calls code 1 "Photography". Richter's Abstraktes Bild says otherwise."""
    mislabelled = lee_row(47161, "Gerhard Richter", "Abstraktes Bild", "4", "Evening Sale")
    with pytest.raises(BuildError, match="well-known works in the wrong category"):
        build_with(tmp_path, [mislabelled])


def test_a_photograph_sale_full_of_paintings_stops_the_build(tmp_path):
    lots = [lee_row(200 + i, "A. Artist", f"View {i}", "1", "Photographs") for i in range(100)]
    with pytest.raises(BuildError, match="sales named for one medium"):
        build_with(tmp_path, lots)


# ---------------------------------------------------------------- repeat sales


def offer(case_id, title, date, hammer=None, *, artist="Rita Resale", year="1990", genre="1",
          size=("40", "30"), sale=None, provenance="", house="Christie",
          estimate=("4,000", "6,000")):  # fmt: skip
    """A New York lot on `date`, at a hammer price in USD (None: bought in)."""
    price = [f"{hammer:,}", "USD", "Hammer"] if hammer else ["", "", ""]
    return [
        str(case_id), "", str(case_id), artist, title, "", "1950", year, genre, house,
        "New York", f"Lot {case_id}", str(hammer or "."), sale or f"Sale of {date}", date,
        date[-4:], *price, *estimate, "0", "4", *size, "0", provenance,
    ]  # fmt: skip


@pytest.fixture(scope="module")
def repeat_db(tmp_path_factory):
    lots = [
        # Cited: the title was translated, but the provenance names the sale and lot.
        offer(301, "Le Patron", "May 12, 2002", 100_000),
        offer(302, "The Boss", "November 9, 2010", 300_000,
              provenance="Private collection. Anon. sale; Christie&#039;s, New York, "
                         "12 May 2002, lot 301. Acquired at the above sale."),
        # Matched by title, with a failed offer in between and sizes rounded differently.
        offer(311, "Harbour at Dawn", "May 12, 2002", 50_000),
        offer(312, "Harbour at Dawn", "May 12, 2006", None, size=("39.4", "30.3")),
        offer(313, "HARBOUR AT DAWN.", "May 12, 2010", 80_000, size=("39.4", "30.3")),
        # Sister works: twice in one sale, so no two of the three can be told apart.
        offer(321, "Blue Edition", "May 12, 2002", 5_000),
        offer(322, "Blue Edition", "May 12, 2008", 6_000),
        offer(323, "Blue Edition", "May 12, 2008", 7_000),
        # Back within a year of being sold: probably a sister work too.
        offer(331, "Quick Flip", "May 12, 2008", 5_000),
        offer(332, "Quick Flip", "November 9, 2008", 6_000),
        # The same, except that the first offer failed: the owner tried again.
        offer(341, "Second Try", "May 12, 2008", None),
        offer(342, "Second Try", "November 9, 2008", 6_000),
        # Two impressions of a print: the same details, different objects.
        offer(351, "Etching", "May 12, 2002", 5_000, genre="4"),
        offer(352, "Etching", "May 12, 2006", 6_000, genre="4"),
        # A pair sold together, then split up. Both halves cite the pair.
        offer(361, "Two Studies", "May 12, 2002", 90_000, size=("20", "20")),
        *[offer(i, f"Study {i}", "May 12, 2009", 60_000, size=("20", "20"), sale="Split",
                provenance="Christie's, New York, May 12, 2002, lot 361") for i in (362, 363)],
        # The same, with the halves sold in different sales. The second doesn't cite the first.
        offer(365, "Abstract Pair", "May 12, 2002", 90_000, size=("22", "22")),
        offer(366, "Abstract", "May 12, 2009", 60_000, size=("22", "22"),
              provenance="Christie's, New York, May 12, 2002, lot 365"),
        offer(367, "Abstract 2", "May 12, 2011", 70_000, size=("22", "22"),
              provenance="Christie's, New York, May 12, 2002, lot 365"),
        # A title that says the lot held several works.
        offer(368, "Moons (Two Works)", "May 12, 2002", 90_000, size=("24", "24")),
        offer(369, "Moon", "May 12, 2009", 60_000, size=("24", "24"),
              provenance="Christie's, New York, May 12, 2002, lot 368"),
        # A different year: a different work.
        offer(371, "Garden", "May 12, 2002", 5_000, year="1980"),
        offer(372, "Garden", "May 12, 2006", 6_000, year="1985"),
        # "Untitled" is used by five artists, so three matching lots are too many...
        *[offer(380 + i, "Untitled", "May 12, 2002", 5_000, artist=f"Artist {i}")
          for i in range(5)],
        *[offer(386 + i, "Untitled", f"May 12, {2002 + 3 * i}", 5_000, size=("70", "70"))
          for i in range(3)],
        # ...but exactly two, with the same size and year, are accepted.
        offer(391, "Untitled", "May 12, 2002", 5_000, size=("55", "25")),
        offer(392, "Untitled", "May 12, 2007", 9_000, size=("55", "25")),
    ]  # fmt: skip
    result = build_with(tmp_path_factory.mktemp("repeat"), lots)
    con = duckdb.connect(str(result.db_path), read_only=True)
    yield con
    con.close()


def link(con, case_id):
    return one(
        con,
        "SELECT object_id, prev_event_id, link_rule FROM artwork_link WHERE event_id = ?",
        f"lee:{case_id}",
    )


def alone(case_id):
    return (f"lee:{case_id}", None, None)


def test_provenance_links_a_retitled_painting(repeat_db):
    assert link(repeat_db, 302) == ("lee:301", "lee:301", "citation")


def test_same_title_year_and_size_is_one_painting(repeat_db):
    assert link(repeat_db, 312) == ("lee:311", "lee:311", "title")
    assert link(repeat_db, 313) == ("lee:311", "lee:312", "title")


def test_series_and_editions_are_left_unlinked(repeat_db):
    for case_id in (321, 322, 323, 331, 332, 351, 352, 371, 372, 386, 387, 388):
        assert link(repeat_db, case_id) == alone(case_id), case_id


def test_a_quick_return_after_a_failed_sale_is_the_same_painting(repeat_db):
    assert link(repeat_db, 342) == ("lee:341", "lee:341", "title")


def test_two_untitled_works_match_only_as_a_pair(repeat_db):
    assert link(repeat_db, 392) == ("lee:391", "lee:391", "weak_title")


def test_parts_of_a_broken_set_are_not_the_set(repeat_db):
    for case_id in (362, 363, 366, 367, 369):
        assert link(repeat_db, case_id) == alone(case_id), case_id
    found = one(
        repeat_db,
        "SELECT found_event_id, is_part_of_set, matched_event_id FROM cited_sale "
        "WHERE event_id = 'lee:362'",
    )
    assert found == ("lee:361", True, None)


def test_repeat_sale_return_is_real_and_skips_failed_offers(repeat_db):
    row = one(
        repeat_db,
        "SELECT first_event_id, failed_offers_between, round(years_held, 2), real_log_return "
        "FROM repeat_sale WHERE second_event_id = 'lee:313'",
    )
    # 50,000 to 80,000 in money; the stand-in price index went from 188 to 204.
    growth = math.log(80_000 / 50_000 * fred_cpi(2002) / fred_cpi(2010))
    assert row == ("lee:311", 1, 8.0, pytest.approx(growth))


def test_every_offering_of_an_object_shares_its_object_id(repeat_db):
    rows = repeat_db.execute(
        "SELECT event_id FROM v_event_value WHERE object_id = 'lee:311' ORDER BY event_date"
    ).fetchall()
    assert rows == [("lee:311",), ("lee:312",), ("lee:313",)]


def test_matching_that_provenance_contradicts_stops_the_build(tmp_path):
    """50 paintings whose sister work, not the painting itself, sold in between."""
    lots = []
    for i in range(50):
        first, title = 1000 + 3 * i, f"Mural Number {chr(65 + i % 26)}{i}"
        lots += [
            offer(first, title, "May 12, 2000", 5_000),
            offer(first + 1, title, "May 12, 2005", 6_000),
            offer(first + 2, title, "May 12, 2010", 7_000,
                  provenance=f"Christie's, New York, 12 May 2000, lot {first}"),
        ]  # fmt: skip
    with pytest.raises(BuildError, match="provenance contradicts"):
        build_with(tmp_path, lots)


# ---------------------------------------------------------------- artist track records

HISTORY = [
    # (case ID, title, date, hammer, extra)
    (401, "Too Old", "March 1, 2005", 10_000, {}),  # over five years before lot 410
    (402, "Sold", "May 12, 2009", 20_000, {}),
    (403, "Failed", "May 12, 2009", None, {}),
    (404, "A Print", "June 12, 2009", 500, {"genre": "4"}),
]
TARGET = (410, "Target", "May 12, 2010", 50_000, {})
UNKNOWABLE = [
    (405, "Two Weeks Before", "April 28, 2010", 30_000, {}),
    (411, "Same Sale", "May 12, 2010", 70_000, {}),
    (412, "The Next Day", "May 13, 2010", None, {}),
    (413, "Next Year", "May 12, 2011", 90_000, {}),
]


def snapshots(tmp_path, lots, until=410):
    result = build_with(tmp_path, [offer(i, t, d, h, artist="Theo Track", **extra)
                                   for i, t, d, h, extra in lots])  # fmt: skip
    con = duckdb.connect(str(result.db_path), read_only=True)
    rows = con.execute(
        "SELECT * FROM artist_snapshot WHERE event_id IN "
        f"(SELECT 'lee:' || i FROM range(401, {until + 1}) r(i)) ORDER BY event_id"
    ).fetchall()
    names = [c[0] for c in con.description]
    con.close()
    return {row[0]: dict(zip(names, row, strict=True)) for row in rows}


def test_track_record_counts_only_what_was_known(tmp_path):
    s = snapshots(tmp_path, [*HISTORY, TARGET, *UNKNOWABLE])["lee:410"]
    assert str(s["as_of_date"]) == "2010-04-12"
    assert (s["prior_lots"], s["prior_lots_same_kind"]) == (4, 3)  # not the four unknowable ones
    assert s["artist_age"] == 60
    assert s["years_since_first_lot"] == pytest.approx(5.2, abs=0.01)
    assert s["days_since_last_lot"] == 365
    # One price in five years: 20,000 in 2009, in 2025 dollars.
    assert s["prices_5y"] == 1
    assert s["median_hammer_5y"] == pytest.approx(20_000 * fred_cpi(2025) / fred_cpi(2009))
    # Two paintings offered since 2008, one of them unsold.
    assert (s["offered_5y"], s["bought_in_share_5y"]) == (2, 0.5)
    first = snapshots(tmp_path / "first", [HISTORY[0]])["lee:401"]
    assert (first["prior_lots"], first["median_hammer_5y"], first["bought_in_share_5y"]) == (
        0, None, None,
    )  # fmt: skip


def test_changing_the_future_never_changes_the_past(tmp_path):
    """Rewrite every result the valuer couldn't have known. No track record may move."""

    def flip(lot):
        case_id, title, date, hammer, extra = lot
        return (case_id, title, date, None if hammer else 9_000_000, extra)

    before = snapshots(tmp_path / "a", [*HISTORY, TARGET, *UNKNOWABLE])
    future = [flip(lot) for lot in (TARGET, *UNKNOWABLE)]
    after = snapshots(tmp_path / "b", [*HISTORY, *future])
    assert after == before
    # The test can fail: rewriting something the valuer did know moves the record.
    past = [*HISTORY[:1], flip(HISTORY[1]), *HISTORY[2:]]
    assert snapshots(tmp_path / "c", [*past, TARGET, *UNKNOWABLE])["lee:410"] != before["lee:410"]

    def features(folder):
        con = duckdb.connect(str(tmp_path / folder / "fineart.duckdb"), read_only=True)
        row = model_row(con, "model_b_sell_through", 410)
        con.close()
        row.pop("sold")
        return row

    # The same holds for everything else Model B is told about the lot.
    assert features("a") == features("b") != features("c")


def test_a_leaking_track_record_would_stop_the_build(repeat_db, tmp_path):
    label = next(k for k in DERIVED_CHECKS if k.startswith("artist track records"))
    assert repeat_db.execute(DERIVED_CHECKS[label]).fetchall() == []
    path = repeat_db.execute("SELECT path FROM duckdb_databases() WHERE NOT internal").fetchone()[0]
    copy = tmp_path / "leaky.duckdb"
    shutil.copy(path, copy)
    con = duckdb.connect(str(copy))
    con.execute("UPDATE artist_snapshot SET prior_lots = prior_lots + 1 WHERE event_id = 'lee:313'")
    assert [row[0] for row in con.execute(DERIVED_CHECKS[label]).fetchall()] == ["lee:313"]
    con.close()


# ---------------------------------------------------------------- which results can be trusted


def sale(first_id, n, date, *, house, hammer=5_000, failed=0):
    """A sale of n paintings by different artists, the first `failed` of them unsold."""
    return [
        offer(first_id + i, f"Work {first_id + i}", date, None if i < failed else hammer,
              artist=f"Artist {i}", house=house)
        for i in range(n)
    ]  # fmt: skip


@pytest.fixture(scope="module")
def record_db(tmp_path_factory):
    lots = [
        # A house that lists no failures in 2010, over 30 lots in two sales, but does in 2011.
        *sale(1000, 15, "May 3, 2010", house="Silent House"),
        *sale(1100, 15, "October 4, 2010", house="Silent House"),
        *sale(1200, 30, "May 2, 2011", house="Silent House", failed=9),
        # 40 lots and not one failure, at a house that records them elsewhere that year.
        *sale(1300, 40, "June 7, 2011", house="Silent House"),
        # Nothing "sold": the results never arrived. Seven of seven could be a bad day.
        *sale(1400, 8, "June 1, 2012", house="Early Export", failed=8),
        *sale(1500, 7, "June 2, 2012", house="Early Export", failed=7),
        # Prices a tenth of the estimates, in every lot.
        *sale(1600, 4, "June 3, 2012", house="Decimal House", hammer=500),
        # Before 2008.
        *sale(1700, 5, "June 4, 2007", house="Silent House", failed=2),
    ]
    result = build_with(tmp_path_factory.mktemp("records"), lots)
    con = duckdb.connect(str(result.db_path), read_only=True)
    yield con
    con.close()


def record(con, case_id):
    return con.execute(
        "SELECT failures_recorded, results_complete, prices_usable FROM sale_record "
        "JOIN event USING (sale_id) WHERE event_id = ?",
        [f"lee:{case_id}"],
    ).fetchone()


def test_sales_with_impossible_results_are_marked(record_db):
    assert record(record_db, 1000) == record(record_db, 1100) == (False, True, True)
    assert record(record_db, 1200) == (True, True, True)
    assert record(record_db, 1300) == (False, True, True)
    assert record(record_db, 1400) == (True, False, True)
    assert record(record_db, 1500) == (True, True, True)
    assert record(record_db, 1600) == (True, True, False)
    assert record(record_db, 1700) == (False, True, True)


def test_unusable_prices_have_no_hammer_price(record_db):
    assert hammer(record_db, "lee:1600")[0] is None
    assert one(record_db, "SELECT price FROM v_event_value WHERE event_id = 'lee:1600'") == (500,)


def test_model_b_learns_only_from_usable_results(record_db):
    rows = record_db.execute("SELECT event_id, sold FROM model_b_sell_through").fetchall()
    by_sale = {}
    for event_id, sold in rows:
        case_id = int(event_id.removeprefix("lee:"))
        if case_id >= 1000:
            by_sale.setdefault(case_id // 100, []).append(sold)
    # Sale 16 stays: its prices are wrong, but the lots did sell.
    assert {k: (len(v), sum(v)) for k, v in by_sale.items()} == {
        12: (30, 21), 15: (7, 0), 16: (4, 4),
    }  # fmt: skip


# ---------------------------------------------------------------- the model tables


def model_row(con, table, case_id):
    cursor = con.execute(f"SELECT * FROM {table} WHERE event_id = ?", [f"lee:{case_id}"])
    names = [c[0] for c in cursor.description]
    row = cursor.fetchone()
    return row and dict(zip(names, row, strict=True))


@pytest.fixture(scope="module")
def model_db(tmp_path_factory):
    lots = [
        # One painting: sold in 2005, failed in 2011, sold in 2013.
        offer(2001, "Red Room", "May 11, 2005", 20_000, size=("30", "20")),
        offer(2002, "Red Room", "May 11, 2011", None, size=("30", "20")),
        offer(2003, "Red Room", "May 15, 2013", 45_000, size=("30", "20"),
              sale="Contemporary Art Evening Sale", estimate=("20,000", "80,000")),
        # The last and first days of each split.
        offer(2011, "Last Train", "December 31, 2012", 5_000, sale="Part II"),
        offer(2012, "First Check", "January 1, 2013", 5_000, sale="Art, Vente du Soir"),
        offer(2013, "First Test", "January 1, 2014", 5_000, sale="Post-War Afternoon Session"),
        # Titles.
        offer(2021, "Ohne Titel (zwei)", "May 12, 2010", 5_000),
        offer(2022, "Six works: Untitled", "May 12, 2010", 5_000),
        # Not for the models: a print, and a sold lot with no estimate (Model A only).
        offer(2031, "A Print", "May 12, 2010", 5_000, genre="4"),
        offer(2032, "Estimate on Request", "May 12, 2010", 5_000, estimate=("", "")),
        # Made when the artist was 5: a data error.
        offer(2033, "Early Work", "May 12, 2010", 5_000, year="1955"),
    ]  # fmt: skip
    result = build_with(tmp_path_factory.mktemp("model"), lots)
    con = duckdb.connect(str(result.db_path), read_only=True)
    yield con
    con.close()


def test_a_model_row_knows_the_paintings_own_history(model_db):
    a = model_row(model_db, "model_a_fair_value", 2003)
    assert a["times_offered_before"] == 2
    assert a["years_since_last_offered"] == pytest.approx(2.0, abs=0.02)
    assert a["last_offer_failed"] is True
    # The last price is from 2005: the 2011 offer failed.
    real_2005 = 20_000 * fred_cpi(2025) / fred_cpi(2005)
    assert a["last_hammer_usd_2025"] == pytest.approx(real_2005)
    assert a["log_hammer"] == pytest.approx(math.log(45_000 * fred_cpi(2025) / fred_cpi(2013)))
    assert (a["split"], a["sale_type"], a["sale_currency"]) == ("validation", "evening", "USD")
    # The middle of 20,000 and 80,000 on a log scale is 40,000.
    assert a["estimate_mid_usd_2025"] == pytest.approx(40_000 * fred_cpi(2025) / fred_cpi(2013))
    assert (a["work_age"], a["artist_age_when_made"]) == (23, 40)
    first = model_row(model_db, "model_a_fair_value", 2001)
    assert (first["times_offered_before"], first["last_hammer_usd_2025"]) == (0, None)
    assert model_row(model_db, "model_a_fair_value", 2002) is None  # unsold: no price to learn
    assert model_row(model_db, "model_b_sell_through", 2002)["sold"] is False


def test_the_split_is_by_date(model_db):
    splits = [model_row(model_db, "model_b_sell_through", i) for i in (2011, 2012, 2013)]
    assert [r["split"] for r in splits] == ["train", "validation", "test"]
    assert [r["sale_type"] for r in splits] == ["part_two", "evening", "day"]


def test_what_goes_into_each_model(model_db):
    assert model_row(model_db, "model_a_fair_value", 2031) is None
    assert model_row(model_db, "model_a_fair_value", 2032) is not None
    assert model_row(model_db, "model_b_sell_through", 2032) is None
    flags = [model_row(model_db, "model_a_fair_value", i) for i in (2021, 2022, 2003)]
    assert [r["is_untitled"] for r in flags] == [True, True, False]
    assert [r["is_several_works"] for r in flags] == [False, True, False]
    assert model_row(model_db, "model_a_fair_value", 2033)["artist_age_when_made"] is None
    # Model B must not be able to see a price, or anything worked out from one afterwards.
    columns = {c[0] for c in model_db.execute("DESCRIBE model_b_sell_through").fetchall()}
    assert not columns & {"hammer_price_usd_2025", "log_hammer", "hammer_method", "outcome"}


def test_a_dealer_sale_entered_twice_counts_once(tmp_path):
    first = GOUPIL_ROWS[0]
    again = ["G-9", *first[1:]]
    later = ["G-10", *first[1:]]
    later[GOUPIL_COLUMNS.index("Sale Date-Year")] = "1890"
    result = build(
        raw_dir=make_raw(tmp_path, goupil_rows=[*GOUPIL_ROWS, again, later]),
        work_dir=tmp_path / "work",
        db_path=tmp_path / "fineart.duckdb",
        report_path=None,
    )
    con = duckdb.connect(str(result.db_path), read_only=True)
    rows = con.execute(
        "SELECT event_year, count(*) FROM model_c_index WHERE source_id = 'getty_goupil' "
        "GROUP BY 1 ORDER BY 1"
    ).fetchall()
    con.close()
    assert rows == [(1872, 1), (1890, 1)]


def writable_copy(con, tmp_path):
    path = con.execute("SELECT path FROM duckdb_databases() WHERE NOT internal").fetchone()[0]
    shutil.copy(path, tmp_path / "copy.duckdb")
    return duckdb.connect(str(tmp_path / "copy.duckdb"))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("ALTER TABLE model_b_sell_through ADD COLUMN price DOUBLE", "only in the table"),
        ("UPDATE model_a_fair_value SET split = 'train' WHERE split = 'test'", "past the start"),
        ("UPDATE model_a_fair_value SET max_hammer_5y = exp(log_hammer)", "alone explains"),
        ("UPDATE model_b_sell_through SET year_created = NULL WHERE sold", "is blank"),
        ("UPDATE model_b_sell_through SET house_group = 'X' WHERE sold", "house_group = X"),
    ],
)
def test_a_giveaway_stops_the_build(record_db, model_db, tmp_path, monkeypatch, change, message):
    monkeypatch.setattr("fineart.db.build.ONE_SIDED_LOTS", 10)
    monkeypatch.setattr("fineart.db.build.BLANK_LOTS", 5)
    con = writable_copy(model_db if "split" in change else record_db, tmp_path)
    con.execute("UPDATE model_b_sell_through SET house_group = event_id, sale_type = event_id")
    con.execute(change)
    with pytest.raises(BuildError, match=message):
        check_models(con)
    con.close()
