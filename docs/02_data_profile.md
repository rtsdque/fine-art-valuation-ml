# Phase 1: First look at the data

*20 December 2026. This is the plain-language summary. Every number here is reproduced in the generated report, [`reports/data_profile_raw.md`](../reports/data_profile_raw.md), which you can rebuild with:*

```
uv run python -m fineart.ingest.download --stage phase1
uv run python -I -m fineart.profiling.profile_raw
```

---

## 1. The short version

1. **We have 198,291 transaction records across 1846–2015**, all on open licences. About half of them (99,426) are paintings.
2. **The contemporary data contains unsold lots after all.** That is the most important finding. The audit expected sold lots only. In fact 21,486 rows have no price but do have a pre-sale estimate, and their pattern matches bought-in lots. So the sold/unsold model (Model B) gets a modern training set, not just a historical one.
3. **That unsold data only starts in 2007.** Before 2007 the source recorded almost no unsold lots. That is a change in what was *recorded*, not in the market, and it's a trap for a classifier (Section 3.2).
4. **The historical wing is dealer data, not auction data.** Goupil and Knoedler were art dealers, so their "unsold" means "still in stock", which is a different thing from "bought in at auction". The schema has to keep the two apart.
5. **Your artists are in it.** Knoedler has 12 records under the name Vermeer (a few belong to other painters of that name), including *La Peseuse de perles* (the old French title of *Woman Holding a Balance*), sold in 1911 for $145,000. Goupil and Knoedler together have 41 Cabanel records, along with hundreds of Monet, Degas, Renoir, Bouguereau and Gérôme records.

---

## 2. What we downloaded

| File | Source | Licence | Rows | Years | Size | Integrity check |
|---|---|---|---:|---|---:|---|
| `transactions.csv` | Lee et al. (2024), figshare | CC BY 4.0 | 114,283 | sales 1960–2015, 90% from 1996 | 56.5 MB | MD5 matched publisher |
| `df_for_ml_improved_up_to_2012.csv` | Lee et al. (2024), figshare | CC BY 4.0 | 34,200 | sales 1996–2012 | 21.3 MB | MD5 matched publisher |
| `goupil.csv` | Getty Provenance Index | CC0 | 43,755 | stock entries 1846–1918 | 55.0 MB | SHA-256 recorded |
| `knoedler.csv` | Getty Provenance Index | CC0 | 40,253 | stock entries 1871–1970 | 18.1 MB | SHA-256 recorded |

Every file's size, MD5 and SHA-256 hashes are in [`data/checksums.json`](../data/checksums.json). If a source quietly changes a file, the downloader refuses to overwrite our copy. The raw files themselves never go into git.

**Why checksums matter:** a model is only reproducible if its training data is fixed. Think of the hash as the CUSIP of a dataset. It tells you exactly which instrument you're holding.

---

## 3. Contemporary wing: Lee et al. (2024)

### 3.1 What a row is

One auction lot by one of 842 living contemporary artists, for example *Lot 135, Contemporary Asian Art, Sotheby's New York*. Christie's (25%) and Sotheby's (22%) make up nearly half the rows, followed by Phillips (12%), Dorotheum, Lempertz and Bonhams.

| | |
|---|---|
| Rows | 114,283 (each `lot_num` unique) |
| Sale years | 1960–2015, but thin early: 90% of rows are from 1996 onward, 59% from 2008 onward |
| Paintings | 33,625 rows (29%). The rest are works on paper, photographs, prints and sculpture. *(Corrected in Phase 2: first published as 19,342, which were really prints. See below.)* |
| Price recorded | 81.2% of rows. Median $13,634; 90th percentile $170,000; top price $46.4M |
| Pre-sale estimate | 86.5% have a low estimate and 80.9% a high estimate |
| Price basis | 45% hammer, 36% with premium, 19% missing (exactly the unpriced rows) |
| Provenance text | 33.7% |

The authors' model table (`df_for_ml_improved…`) is a cleaned subset: 34,200 **sold** lots from 1996–2012, with artist-career features added. That's the "34,200 sales" quoted in the paper. The full transaction file is three times larger.

### 3.2 The unsold lots, and the 2007 trap

The price column holds a `.` in 21,486 rows. That's how Stata, the statistics package the authors used, writes a missing value. Three checks point to these being **bought-in lots**:

1. **99.2% of them still have a pre-sale estimate.** The lot was catalogued and offered; it just didn't sell.
2. **The rate looks like a buy-in rate.** From 2008 onward, 20.6% of Christie's rows and 23.8% of Sotheby's are unpriced, against 39% for smaller houses. Real buy-in rates have the same shape: the top houses sell more of what they offer.
3. **The price-basis flag is missing on exactly these rows.** That's expected, since there's no price to describe.

But look at *when* they appear:

| Sale years | Rows | Share unpriced |
|---|---:|---:|
| Before 2007 | 39,686 | 0.1% |
| 2007 | 6,758 | 11.3% |
| 2008–2015 | 67,839 | 30.5% |

The market didn't go from selling everything to failing to sell 30% overnight. What changed in 2007 was **the data source's recording policy**: it started logging bought-in lots.

**Why this is a trap.** Train a sold/unsold classifier on every year and it will learn "sale year before 2007 → sold" and score brilliantly on paper. It has learned the database's history, not the market's. This is a cousin of leakage: a feature that predicts the label because of *how the data was collected*. The fix is simple. **Model B trains on 2008–2015 only.** *Updated in Phase 2:* some sales from 2008 have the same problem, such as all of Christie's in 2008. Without them, Model B has 16,281 paintings, 28.7% of them unsold; see [2.6](04_cleaning_and_features.md#26-model-ready-tables-).

*Status: highly likely, not yet confirmed. We've asked the dataset's corresponding author to confirm (Section 6).*

### 3.3 Things to clean in Phase 2

| Issue | Detail | Plan |
|---|---|---|
| **Coded fields with no codebook** | `genre`, `country`, `materials` and `est_currency` mostly hold numbers (e.g. genre `4`) | **Genre: 1 = painting, 2 = photograph, 3 = work on paper, 4 = print, 5 = ceramics, 6 = rugs.** *Corrected in Phase 2.* We first copied the labels from the model table's columns (1 = Photography, 2 = Print, 3 = Sculpture, 4 = Painting), because they matched with zero disagreements. They're shifted; see [the Phase 2 write-up](04_cleaning_and_features.md#correction-lees-genre-codes). Ask the authors about the others |
| **Which currency the estimates are in** | Sale-currency USD rows all have `est_currency` 0, but so do some GBP and EUR rows | Verify before comparing price with estimate. The price-vs-estimate shares in the generated report are provisional until then |
| **Hammer vs premium mix** | 45% of prices are hammer, 36% include the buyer's premium | Convert everything to one basis using each house's historical premium schedule. Otherwise the model learns the fee table, not the art |
| **Old file encoding** | The file is Windows-1252, not UTF-8 | Read it with an explicit encoding, then store as UTF-8 |
| **Artist features in the model table** | Columns like `price_usd_prev_5_mean` summarise an artist's earlier sales | **Audited in Phase 2: they leak.** The yearly columns include the lot's own price, and the `prev_*` columns include other lots in the same sale. We use [our own](04_cleaning_and_features.md#25-artist-track-records-) instead |
| **Images** | `img_link` points to a third-party image host | Not ours to redistribute. Don't download them; see the [audit](01_data_source_audit.md) |

---

## 4. Historical wing: Goupil and Knoedler stock books

### 4.1 What a row is

These are **dealers' ledgers**, not auction records. Each row is one entry in a stock book: the dealer acquired a work (entry date, purchase cost), held it and, usually, sold it (sale date, sale price, buyer).

| | Goupil & Cie (Paris) | M. Knoedler & Co. (New York) |
|---|---|---|
| Rows | 43,755 | 40,253 |
| Distinct objects | 32,783 (some works entered stock more than once) | 26,573 |
| Stock entries | 1846–1918, peak in the 1870s | 1871–1970, spread across the century |
| Sales | 1850s–1921 | 1873–1970s |
| Paintings | 98% | 92% |
| Outcome | Sold 74%; not sold 26% | Sold 67%; unsold 30%; also returned, exchanged, lost, stolen |
| Sale price recorded | 73% (francs, 73% of rows) | 64% (dollars 56%, pounds 6%, francs 2%) |
| Purchase cost recorded | 97% (already decoded by the Getty from the dealer's private price code) | 87% (dollars, francs, pounds, marks, thalers) |
| Artist ID | 99.9% carry a Getty ULAN ID | Standardised names only, no ULAN ID |

**"Unsold" means something different here.** At auction, a bought-in lot was offered on one day and failed to reach its reserve. In a dealer's book, "unsold" means the work never sold *from stock*. It may have hung in the gallery for years, gone back to the artist, or been written off. These are **different events**, and the schema will record the event type (`auction` or `dealer_sale`) so a model never mixes them up.

**What the dealer data offers in return:** a buy price *and* a sell price for the same object, plus the holding period. That's a dealer's gross margin, and a real holding-period return. In finance terms it's closer to a trade blotter than to a market tape.

### 4.2 Things to clean in Phase 2

| Issue | Detail | Plan |
|---|---|---|
| **Empty columns** | Goupil ships 995 columns, 886 of them entirely empty | Drop at load; keep the column list in the report |
| **Byte-order mark** | Both files start with a UTF-8 BOM | Read as `utf-8-sig` so the first column name is clean |
| **Spelling variants** | e.g. "Non vendu" vs "Non Vendu", "Annulé" vs "Annule", "Echangé" vs "Échange" | Map to one controlled vocabulary |
| **Impossible dates** | 157 Goupil rows have sale year 0 | Treat as missing |
| **Artist names** | Ledger spellings vary ("Corot", "J.B.C. Corot"). Use the Getty authority name (Goupil: 4,285 written forms → 2,266 artists; Knoedler: 8,174 → 3,605) | Link Knoedler names to ULAN IDs through Wikidata in Phase 2 |
| **19th-century currencies** | Francs, florins, livres, thalers, pounds, dollars | Convert with historical exchange rates and deflate to a common base year. This is the Phase 6 macro work |

### 4.3 Your watch list

Rows whose standardised artist name contains the name:

| Artist | Goupil | Knoedler |
|---|---:|---:|
| Vermeer | 0 | 12 |
| Cabanel | 29 | 12 |
| Bouguereau | 437 | 245 |
| Gérôme | 438 | 96 |
| Monet | 214 | 188 |
| Degas | 54 | 202 |
| Corot | 1,015 | 469 |

The full list (Manet, Renoir, Pissarro, Sisley, Cézanne, Gauguin, Van Gogh, Rembrandt, Picasso, Matisse and others) is in the generated report. A substring match can catch the wrong artist. "Vermeer" also matches a 20th-century Jan Vermeer (III), so Phase 2 will match on ULAN IDs instead.

---

## 5. The honest timeline

```mermaid
gantt
    title What the open data covers
    dateFormat YYYY
    axisFormat %Y
    section Historical wing
    Goupil dealer sales (Paris)        :1850, 1921
    Knoedler dealer sales (New York)   :1873, 1975
    section Contemporary wing
    Lee et al. auction sales           :1990, 2015
    Unsold lots recorded               :crit, 2008, 2015
```

Two gaps remain, and the write-up will state them plainly:

- **1971–1986:** thin, about 2,800 records across both wings. The long-run index leaves this gap open: joining the two wings would be a guess drawn as a fact (see [Phase 3](05_market_index.md)).
- **2016 to today:** no open auction data at scale. This is why the [audit](01_data_source_audit.md) frames the project as *a pipeline that an auction house's own records would plug straight into*.

**Modern & Contemporary coverage:** Modern masters (Impressionists through Picasso and Matisse) appear in the Knoedler books up to 1970. Living contemporary artists appear in the Lee data, densely from 1996. That two-wing shape is exactly what Option C planned.

---

## 6. What changes in the plan

| Before profiling | After profiling |
|---|---|
| Model B (sold/unsold) trains on historical Getty auction data only | **Model B trains on 2008–2015 contemporary lots** (67,839 rows), with the Getty Sales Catalogs as a historical extension |
| Gap: "modern data contains sold lots only" | Gap downgraded: unsold lots are present from 2007; pre-2007 years are excluded from Model B |
| The contemporary wing covers 1996–2012 | It covers 1960–2015, dense from 1996 (the authors' 34,200-lot table is a sold-only subset: none of its rows is unpriced) |
| One "transaction" concept | Two event types, auction lot and dealer sale, with different meanings of "unsold" |

**Questions for the dataset's corresponding author** (drafted privately, for you to send):

1. Do the unpriced rows in `transactions.csv` represent bought-in lots, and did the underlying source start recording them in 2007?
2. Is there a codebook for `country`, `materials` and `est_currency`?
3. Are the estimates in the sale currency?
4. Are the `prev_*` artist features computed only from earlier sales? *(Answered in Phase 2: no. They include other lots in the same sale; see the [audit](../reports/lee_feature_audit.md).)*

---

## 7. Next in Phase 1

1. **Schema design.** Source-agnostic tables:
   - `artist`, with ULAN ID
   - `artwork`
   - `event` (auction lot or dealer sale)
   - `price` (amount, currency, basis)
   - `estimate`
   - `artist_snapshot` (point-in-time career features)
   - plus `source` and `licence` on every row.
2. **DuckDB ingestion** of the three files into that schema.
3. **Phase 1 summary and quiz.**
