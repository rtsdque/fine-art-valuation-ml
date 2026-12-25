# Phase 1: Database design

*21 December 2026. The database is built by one command and checked on every build:*

```
uv run python -I -m fineart.db.build
```

*It writes `data/processed/fineart.duckdb` (not in git) and [`reports/db_build_summary.md`](../reports/db_build_summary.md) (in git). The tests in [`tests/`](../tests/) build a small sample database and check every rule below. They run without the real data.*

---

## 1. The short version

| | |
|---|---|
| **Engine** | DuckDB: one file, no server, fast for analysis, plain SQL |
| **What's in it** | 198,291 events, 178,847 artworks, 5,687 artists, 10,200 auction sales, 512,243 money amounts |
| **Grain** | One **event** per raw record: an auction lot, or one entry in a dealer's stock book |
| **Modelling scope** | 113,673 events are core paintings, 26,308 are flagged works on paper, and the rest are kept but excluded *(corrected in Phase 2, with Lee's genre codes)* |

Five design decisions carry most of the weight:

1. **An artwork is not a sale.** The artwork is the object; an event is something that happened to it. One painting can be sold, bought in and resold.
2. **Every row can be traced to its raw record.** Each event keeps the source and the line number it came from.
3. **Raw sits next to clean.** Each cleaned field keeps its original text beside it, so a cleaning rule can always be checked or redone.
4. **Mappings are data, not code.** The painting line, the outcome vocabulary and the currency names live in CSV files you can read and edit.
5. **The build fails loudly.** An unmapped value or a lost row stops it, and nothing half-built is ever published.

---

## 2. The shape of the database

```mermaid
erDiagram
    SOURCE ||--o{ EVENT : "records"
    SOURCE ||--o{ SALE : "records"
    ARTIST ||--o{ ARTWORK : "first attributed to"
    ARTIST ||--o{ EVENT : "catalogued as"
    ARTIST ||--o{ ARTIST_ALIAS : "spelled as"
    ARTWORK ||--o{ EVENT : "appears in"
    SALE ||--o{ EVENT : "contains"
    EVENT ||--o{ EVENT_AMOUNT : "priced by"

    ARTWORK {
        text artwork_id PK
        text artist_id FK
        text title
        text object_category
        double height_cm
        double width_cm
    }
    EVENT {
        text event_id PK
        text source_id FK
        int source_row
        text artwork_id FK
        text artist_id FK
        text sale_id FK
        text channel
        date event_date
        text date_precision
        text outcome
        bool outcome_inferred
    }
    EVENT_AMOUNT {
        text event_id FK
        text amount_type
        double amount
        text amount_raw
        text currency
        text price_basis
    }
    ARTIST {
        text artist_id PK
        text display_name
        bigint ulan_id
        bool is_group_or_anonymous
    }
```

| Table | One row is… | Key columns |
|---|---|---|
| `source` | a dataset, with its licence and citation | `source_id` |
| `artist` | a person (or a group label like `[FRENCH]`) | `artist_id` = `ulan:<id>` when known |
| `artist_alias` | one spelling of an artist's name in one source | `('Corot', 'J.B.C. Corot', …)` |
| `sale` | one auction session (house + sale name + date) | `sale_id` |
| `artwork` | an object | `artwork_id`, `object_category` |
| `event` | something that happened to an artwork | `event_id`, `outcome`, `event_date` |
| `event_amount` | one sum of money attached to an event | `amount_type`: price, estimate_low, estimate_high or purchase_cost |
| `ref_*` | a mapping or reference table (see Section 5) | |
| `v_event`, `v_event_money` | views that join it all into one row per event | for analysis |

---

## 3. The decisions, explained

### 3.1 Artwork vs event

In finance terms, **the artwork is the security and the event is the trade.** You would never store a bond's coupon and maturity on every trade ticket. You store them once, on the instrument, and each trade points to it.

This matters for three of our four models:

- **Repeat sales (Model C):** the same painting sold twice is the purest price signal there is, because the object is held constant. That only works if both sales point to the same `artwork_id`. In the dealer books this already happens: 7,870 Goupil and 6,422 Knoedler objects appear more than once. Phase 2.4 links the Lee data's repeat sales (see [the write-up](04_cleaning_and_features.md#24-repeat-sales-)).
- **Freshness and "burned" lots:** whether a work has been offered recently, and failed, is a known price driver. You can only compute it if the work's history is attached to one ID.
- **Attribution changes:** the *artist* is stored on the event as well, because attribution is a judgement made at each sale. Knoedler stock number 12021 was entered as a **François Clouet** in 1910, went unsold, came back into stock as a **Corneille de Lyon**, and sold for $6,000 in 1912. The database keeps both. 115 Knoedler objects changed name like this, from reattributions or spelling variants.

### 3.2 Lineage

Every event stores `source_id` and `source_row`, the line of the raw file it came from. If a number looks wrong in Phase 4, you can trace it to the exact ledger entry in seconds. It's the art-data version of an **audit trail**: every figure in the database can be tied back to a source document.

The build also checks that nothing is lost on the way. Python's `csv` module counts the records in each file, DuckDB counts what it loaded, and the database counts events. All three must agree: 114,283 / 43,755 / 40,253.

### 3.3 Raw beside clean

| Clean column | Raw column kept beside it | Why |
|---|---|---|
| `amount` (a number, or NULL) | `amount_raw` | Goupil wrote "580 [rayé]" (struck through), "1720 2000", "1200?". We don't guess; Phase 2 decides with the text in front of it |
| `currency` (a code) | `currency_raw` | "francs", "dollars [+450$ tax]", "cadre compris" (which means *frame included*, not a currency) |
| `outcome` | `outcome_raw` | "Non vendu" vs "unsold" vs "." |
| `object_category` | `object_type_raw`, `medium_raw` | the painting line can be redrawn without reloading |
| `event_date` + `date_precision` | the year, month and day as written | a ledger month of 0 means *not recorded*. We keep the year and say so, rather than invent 1 January |

### 3.4 Mappings are data

Four CSV files in [`src/fineart/db/seeds/`](../src/fineart/db/seeds/) translate raw values into the database's vocabulary:

| File | Translates | Example |
|---|---|---|
| `object_category_map.csv` | object types per source | Lee `4` → painting; Goupil `Aquarelle` → work_on_paper |
| `category_scope.csv` | **the painting line** you approved | painting → core; work_on_paper → flagged; the rest → excluded |
| `outcome_map.csv` | outcomes per source | `Non vendu` → unsold_in_stock; Lee unpriced → bought_in (`inferred = true`) |
| `currency_map.csv` | currency words | `florins` → NLG; `thalers` → THALER (deliberately not an ISO code) |

One medium rule lives in SQL: a dealer "painting" whose medium says *paper* (*Papier*) is moved to work_on_paper.

**Why CSV:** a reviewer can check the painting line without reading SQL. Changing it is a one-line edit followed by a rebuild. And the tests ([`tests/test_seeds.py`](../tests/test_seeds.py)) pin the agreed line, so it can't drift by accident.

### 3.5 Fail loudly, publish atomically

Before assembling anything, the build lists every raw value that has no mapping. If the list isn't empty, it stops and names them. This caught something real on the first run (Section 4). The database is written to a temporary file and only replaces the live one after every check passes. A half-built database never reaches a model.

DuckDB also enforces the rules itself:

- **Primary and foreign keys:** every event points to a real artwork, artist and sale.
- **CHECK constraints on every vocabulary:** an outcome can only be one of nine values, so a typo can't create a tenth.

### 3.6 IDs that survive a rebuild

IDs are built from the sources' own identifiers, so they're the same on every rebuild:

- **Events:** `lee:<case_id>`, `goupil:G-1`, `knoedler:K-123`. A few Getty record numbers appear twice and get `#1` and `#2` suffixes.
- **Artworks:** Goupil's object ID; Knoedler's stock number.
- **Artists:** `ulan:<id>` wherever a ULAN ID is known, so Monet is `ulan:500019484` in both Goupil and Knoedler. His 371 events from both dealers already sit under one artist.
- **Lee sales:** a short hash of house + sale name + date.

---

## 4. What the build discovered

Building the database is also a second, stricter look at the data. It found four things the profile missed:

| Finding | Evidence | What we did |
|---|---|---|
| **`sales_id` is an artist ID**, despite its name | 842 distinct values, exactly one per artist; 775 of them spanned several dates | A sale is identified by house + sale name + date instead: 10,200 sales, median 4 lots each |
| **A currency recorded as `4` is the Chinese yuan** | 166 lots, all at Beijing and Shanghai houses; USD ÷ local price = 0.146–0.158, the yuan's rate in 2007–2012 | Added to `currency_map.csv`, with the evidence in the note |
| **Estimates are in the sale currency**, and the codebook can be inferred | For each estimate code, 100% of lots that have both a price and an estimate share one sale currency. Code 0 means USD, or no estimate | `ref_lee_est_currency`, rebuilt from data each time. The build fails if agreement drops below 99% |
| **Knoedler artists can get ULAN IDs without fuzzy matching** | The Getty uses one set of artist names across its databases, and each Goupil name maps to exactly one ULAN ID | 56.6% of Knoedler events now carry ULAN IDs (`ref_getty_authority_ulan`) |

The first two are worth remembering. **Column names lie, and the build should notice.** A model fed `sales_id` as a "sale" feature would have learned artist identity under a misleading label.

---

## 5. What it gives the models

*Updated in Phase 2, when the [model tables](04_cleaning_and_features.md#26-model-ready-tables-) were built.*

| Set | Events | Notes |
|---|---:|---|
| **Model A** (fair value): sold Lee paintings with a price | 28,584 | Auction lots by living artists; 76% from 1999–2015 |
| **Model B** (sold/unsold): Lee paintings, 2008 onward, in sales with usable results | 16,281 | 28.7% bought in (inferred) |
| **Model C** (long-run index): dealer sales of paintings with a dollar price and a year | 48,232 | From 1870, when prices can first be put in 2025 dollars. Plus the 28,584 auction sales |
| Dealer round trips: paintings with both purchase cost and sale price | 51,657 | a buy price and a sell price for the same object |

---

## 6. Deliberately left for Phase 2

The database stores facts as recorded. Judgements come next phase, each with its own documented rule:

- **Currency and inflation:** convert every amount to one currency and one year's prices. That includes the 1960 franc redenomination and the mark's several eras.
- **Price basis:** put hammer and premium prices on one basis using each house's fee schedule.
- **Goupil's cost currency:** blank in 79% of rows. It is almost certainly francs, but that's a decision to make and record, not to assume while loading.
- **Dimensions:** parse "25 X 20 1/4" and decide the units for each source.
- **Entity resolution:** link Lee artists to ULAN through Wikidata; match the remaining Knoedler names; link repeat sales in the Lee data.
- **`artist_snapshot`:** point-in-time career features (sales so far, price history, failure rate) computed *as of* 30 days before each sale, never after. That's the leakage rule from your Phase 0 quiz, built into a table. *Built in Phase 2: see the [write-up](04_cleaning_and_features.md#25-artist-track-records-).*
- **`guarantee_type`:** the column exists, but no open source records guarantees. It's there for when an auction house's own data plugs in.

---

## 7. Try it

From the repository root, after building:

```python
import duckdb
con = duckdb.connect("data/processed/fineart.duckdb", read_only=True)

# Your Vermeer
con.sql("""
    SELECT artist_name, title, outcome, event_year, price, price_currency
    FROM v_event_money
    WHERE artist_name ILIKE 'VERMEER%' AND title ILIKE '%peseuse%'
""").show()

# The sold/unsold training set: Lee paintings from 2008, by year
con.sql("""
    SELECT event_year, count(*) AS lots,
           round(avg((outcome = 'bought_in')::INT), 3) AS bought_in_share
    FROM v_event
    WHERE source_id = 'lee2024_figshare' AND scope = 'core' AND event_year >= 2008
    GROUP BY 1 ORDER BY 1
""").show()
```
