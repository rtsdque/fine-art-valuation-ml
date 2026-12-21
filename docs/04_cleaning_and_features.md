# Phase 2: Cleaning and Feature Engineering

*Started 21 December 2026. This document is the plan now; each section fills in with results as its step lands.*

Phase 1 stored the data **as recorded**. Phase 2 adds **judgements** on top, such as "this price includes a 25% fee" or "these two names are one company". Each judgement lives in a derived table, with its rule written down in a seed file or a SQL comment. The core tables never change, so every cleaned number can be traced back to its raw line.

## The plan

| Step | What | Needs | Status |
|---|---|---|---|
| 2.1 | Auction houses: decode names, group renamed companies, mark the big three | Nothing new | ✅ Done |
| 2.2 | Sizes, supports and attributions: dimensions in cm, canvas/panel/paper, "copy after" / "school of" | Nothing new | Next |
| 2.3 | Money on one basis: hammer price, US dollars, constant 2025 dollars | Two small downloads (below) | Needs your approval |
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

## 2.3 Money: decisions and data

Three conversions, in this order:

1. **Fee basis → hammer.** Estimates are set on the hammer price, and Model A will predict hammer prices. The buyer's premium is added back only for display. A finding that makes this much easier: **Lee prices include the premium only from 2006 onward** (another recording change, like the buy-ins). Before 2006, every price is already a hammer price. So the conversion needs only the 2006–2015 fee schedules:
   - The big three: their published schedules, one row per change, each with a source.
   - Other houses (11,391 lots): a documented typical rate, with a flag saying the hammer price is estimated rather than exact.
2. **Currency → US dollars.**
   - **Lee:** the dataset already gives every price in dollars. We use that, and test it against our own exchange rates.
   - **Getty dealers:** use annual exchange rates from 1870. Before 1870, use the fixed gold and silver parities of the time (e.g. 5.18 francs to the dollar), written in a seed file with their source.
   - **The franc redenomination:** in 1960, 100 old francs became 1 new franc. This matters for Knoedler's French purchases, which continue to 1969.
3. **Inflation → constant 2025 dollars**, using the US consumer price index.
   - **Before 1870:** 4,540 Goupil sales are left without a real price for now. They can still enter the Phase 3 index in francs, because the franc was tied to gold.

### Downloads requested

| File | Source | Size | Licence | Gives us |
|---|---|---|---|---|
| `JSTdatasetR6.xlsx` | [Jordà-Schularick-Taylor Macrohistory Database](https://www.macrohistory.net/database/), release 6 | 1.4 MB | CC BY-NC-SA 4.0 | Consumer prices, dollar exchange rates, and short- and long-term interest rates for 18 countries, 1870–2020 |
| `CPIAUCNS.csv` | [FRED](https://fred.stlouisfed.org/series/CPIAUCNS) (US Bureau of Labor Statistics) | About 30 KB | Public domain | US consumer prices, monthly, 1913–2025, to extend the series past 2020 |

**On the JST licence:** "NC" means non-commercial use only, which fits a student project. As with all our data, the file is never committed. If the project ever became commercial, this one file would need replacing. The interest rates matter later: they are the macro inputs for Model B and the discount rates for the valuation engine. That's your original point 3, inflation and interest rates over very long periods.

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
