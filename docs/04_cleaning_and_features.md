# Phase 2: Cleaning and Feature Engineering

*Started 21 December 2026. This document is the plan now; each section fills in with results as its step lands.*

Phase 1 stored the data **as recorded**. Phase 2 adds **judgements** on top, such as "this price includes a 25% fee" or "these two names are one company". Each judgement lives in a derived table, with its rule written down in a seed file or a SQL comment. The core tables never change, so every cleaned number can be traced back to its raw line.

## The plan

| Step | What | Needs | Status |
|---|---|---|---|
| 2.1 | Auction houses: decode names, group renamed companies, mark the big three | Nothing new | ✅ Done |
| 2.2 | Sizes, supports and attributions: dimensions in cm, canvas/panel/paper, "copy after" / "school of" | Nothing new | |
| 2.3a | Money in US dollars and constant 2025 dollars | JST and FRED (approved and downloaded) | ✅ Done |
| 2.3b | Fee basis: premium-inclusive prices back to hammer | Published fee schedules | Next |
| 2.4 | Repeat sales: find the same painting sold twice in the Lee data | Nothing new | |
| 2.5 | `artist_snapshot`: career features as of each sale date, never after | 2.3 | |
| 2.6 | Model-ready tables for Models A, B and C, plus a second notebook | 2.2–2.5 | |
| 2.7 | Phase 2 quiz | | |

## 2.1 Auction houses ✅

Lee records 469 auction-house names. Two problems:

- **HTML codes.** 110 names (5,926 lots) came from web pages with `&` written as `&amp;` and `'` as `&#039;`. They are decoded. The build stops if any other code appears, the same way it stops on an unmapped currency.
- **One company, several names.** Phillips traded as *Phillips de Pury* in the 2000s (10,039 lots), then as *Phillips* (3,800). Bonhams appears under five names. Without grouping, a model would learn two separate "house effects" from half the data each. That's like a backtest that doesn't join a company's old and new tickers. `seeds/house_group_map.csv` lists each grouping and why (rename, subsidiary, joint venture), so 469 names become 445 companies.

**The rule:** group names only when they are the same company, or that company's own saleroom or joint venture. A house the major later *bought* keeps its own name for sales before the purchase (e.g. *Butterfields* before 2002). Groupings for small houses were added only where the history is clear; an ungrouped small house simply stays its own group.

`house_tier` marks the big three of contemporary art (Christie's, Sotheby's, Phillips). They hold 59% of Lee lots.

## 2.3 Money

Every price has to be on **one basis**, in **one currency** and at **one price level** before prices from 1872 Paris and 2012 New York can share a model. Three conversions, each kept in its own column so you can see every step:

1. **Fee basis to hammer (2.3b, next).** Estimates are set on the hammer price, and Model A will predict hammer prices. The buyer's premium is added back only for display. A finding that makes this much easier: **Lee prices include the premium only from 2006 onward**, another recording change like the buy-ins. Before 2006, every price is already a hammer price, so the conversion needs only the 2006–2015 fee schedules:
   - The big three: their published schedules, one row per change, each with a source.
   - Other houses (11,391 lots): a documented typical rate, with a flag saying the hammer price is estimated rather than exact.
2. **Currency to US dollars (2.3a ✅).**
3. **Inflation to constant 2025 dollars (2.3a ✅).**

### 2.3a Currency and inflation ✅

The table `amount_value` gives every amount its US-dollar value and its value in 2025 dollars, and records *how* each one was converted:

| Method | Used for | Rule |
|---|---|---|
| `source` | Every Lee price (92,797) | The dataset's own dollar conversion, at the sale's exchange rate |
| `usd` | Dollar amounts | Already dollars |
| `sale_implied` | Lee estimates in other currencies (109,043) | The rate the same sale's sold lots used. Every lot in a sale shares one rate: none of 7,161 sales has rates more than 2% apart. So a bought-in lot can borrow its sold neighbours' rate. |
| `jst_midyear` | Dealer amounts in francs, pounds, marks… (81,173) | JST's rate for the year. JST gives **year-end** rates (checked against known 1990, 2000 and 2020 values), so a year's rate is the geometric mean of the year-ends either side. |

Some amounts stay in their own currency. The method says why: `before_1870`, `no_date`, `no_rate` (a currency JST doesn't cover), `no_amount` (ledger text that isn't a plain number) or `unknown_currency`.

**The rules, and the evidence for each** (all in `seeds/currency_units.csv` and `seeds/currency_default.csv`):

- **Old and new francs.** JST counts in new francs (1960), so a franc before 1960 is 1/100 of a JST unit. The data shows the change: Knoedler's French purchases have a median of 1,000,000 francs in the 1950s and 10,500 in the 1960s.
- **Marks.** JST counts in Reichsmark/Deutsche Mark units. The old mark, to the 1923 currency reform, is 10⁻¹² of one. A thaler is 3 marks.
- **Goupil's "livres" are francs.** Works bought for 200, 400 and 700 livres resold for 450, 550 and 1,008 francs. If livres were pounds sterling, every trade would lose 90%.
- **Blank currencies.** Goupil's clerks left the cost currency blank 79% of the time. Where they filled it in, it is francs 99% of the time, so a blank Goupil currency is taken as francs and flagged `currency_assumed`. The build re-checks that 99% (it must be at least 95%) every time it runs. Knoedler gets no such rule: only 48% of its filled-in purchase currencies are dollars.
- **Purchase costs use the purchase year.** A Knoedler painting bought in 1904 and sold in 1905 is valued at 1904 rates and prices.
- **Inflation.** The official BLS consumer price index from 1913, and JST's US index before that, rescaled to meet BLS in 1913. A 1900 dollar is about 38 dollars of 2025; a 2008 dollar is about 1.5.

**The cross-check.** Lee's sales tell us which exchange rate each sale really used. Comparing those with JST's annual rates tests both the currency units and the mid-year rule:

| Currency | Sales | Median gap | 10th–90th percentile |
|---|---:|---:|---:|
| EUR | 2,587 | 0.0% | −7.1% to 6.7% |
| GBP | 1,436 | −0.1% | −5.7% to 5.4% |
| FRF | 741 | −2.4% | −7.7% to 4.9% |
| CHF | 349 | −1.4% | −7.2% to 5.9% |

The medians sit near zero, so the units are right. The ±7% spread is movement within the year: an annual rate can't know whether a sale was in March or November. That's why a sale's own rate is preferred whenever we have one. The build fails if any currency with 50 or more sales drifts more than 5% from JST.

**Example:** your Vermeer, *La Peseuse de perles*, sold by Knoedler for $145,000 in 1911, is **$4.93 million in 2025 dollars**.

**Left for later:** 4,532 Goupil sales before 1870 (no JST rate or US index) keep their francs. They can still enter the Phase 3 index in francs, because the franc was tied to gold.

## 2.4 Repeat sales (planned)

The same painting sold twice is the purest price signal, because the object is held constant. The Lee data has no work ID, so a match will need the same artist, a near-identical title, the same size within a small tolerance, and the same creation year where known. Ambiguous matches are left unlinked rather than guessed.

## 2.5 `artist_snapshot` (planned)

These are the features from your Phase 1 Q13, computed for each lot **strictly before its sale date, excluding the whole sale**:

- lots offered and sold so far
- bought-in rate
- median and highest real hammer price over the past 5 years
- years since the artist's first auction appearance
- age at sale

`n_prior_sales` is stored beside each feature, so the model can learn how far to trust it. A test picks lots and asserts that no input is dated on or after the sale. The Lee authors' own `prev_*` columns get the same audit before we consider them.

## Deferred, with reasons

- **Linking Lee artists to ULAN (through Wikidata).** The Lee artists are living contemporary artists, while the Getty books end in 1970, so the two barely overlap and linking adds little to the models now. It's planned for the front end, where a stable artist ID matters.
- **The Lee `materials` codes.** There's no codebook, and the question is out to the authors. The code stays as a categorical feature.
