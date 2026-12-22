# Phase 2: Cleaning and Feature Engineering

*Started 21 December 2026. This document is the plan now; each section fills in with results as its step lands.*

Phase 1 stored the data **as recorded**. Phase 2 adds **judgements** on top, such as "this price includes a 25% fee" or "these two names are one company". Each judgement lives in a derived table, with its rule written down in a seed file or a SQL comment. The core tables never change, so every cleaned number can be traced back to its raw line.

## The plan

| Step | What | Needs | Status |
|---|---|---|---|
| 2.1 | Auction houses: decode names, group renamed companies, mark the big three | Nothing new | ✅ Done |
| 2.2 | Sizes, supports and attributions: dimensions in cm, canvas/panel/paper, "copy after" / "school of" | Nothing new | Next |
| 2.3a | Money in US dollars and constant 2025 dollars | JST and FRED (approved and downloaded) | ✅ Done |
| 2.3b | Fee basis: premium-inclusive prices back to hammer | Published fee schedules | ✅ Done |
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

1. **Fee basis to hammer (2.3b ✅).** Estimates are set on the hammer price, and Model A will predict hammer prices. The buyer's premium is added back only for display. A finding that makes this much easier: **Lee prices include the premium only from late 2006 onward**, another recording change like the buy-ins. Before that, every price is already a hammer price, so the conversion needs only the 2006–2015 fee schedules.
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

### 2.3b Hammer prices ✅

The table `hammer_price` puts every Lee price on the hammer basis and records which rule did it. `v_event_value` carries the result as `hammer_price`, `hammer_price_usd` and `hammer_price_usd_2025` (converted at the same exchange rate as the price).

| Method | Lots | Rule |
|---|---:|---|
| `recorded` | 51,437 | Lee recorded the hammer price itself (everything before late 2006) |
| `schedule` | 29,559 | The house's fee schedule for that currency and date (`seeds/premium_schedule.csv`) |
| `house_rate` | 5,074 | A house with no schedule: a flat rate fitted from its own prices (below) |
| `default_rate` | 6,338 | Everything else: 25% |
| `no_premium` | 389 | Sales that charged no premium, mostly charity auctions |

**Turning a price back into a hammer.** The big houses charge the premium in tiers. Christie's New York from June 2008: 25% of the hammer up to $50,000, 20% of the part up to $1m, 12% above. So a $50,000 hammer costs $62,500, and a $1m hammer costs $1,202,500. A price of $1,082,500 falls between the two, in the 20% tier, so the hammer is $50,000 + ($1,082,500 − $62,500) ÷ 1.2 = **$900,000**.

**How we know a schedule is right: the round-number test.** Auctioneers take bids in steps (… 800,000, 850,000, 900,000 …), so a hammer price is almost always round to two significant figures. That holds for 95% of the hammer prices Lee recorded at the big three. Premium-inclusive prices are round only 22% of the time. With the right schedule, the hammers come back round; with a wrong one, they don't. It's like working back from a restaurant bill that includes a service charge: guess the right percentage and the menu prices come out as round numbers, guess wrong and you get £23.47. The build runs this test on every schedule and stops if any turns fewer than 80% of its prices back into round hammers. Today the lowest is 85%, and the schedules average 95.6%: as round as real hammer prices.

**Where the schedules came from.**

- **Press reports**, cited in the seed: Christie's moves to 25% in September 2007, its June 2008, March 2013 and September 2013 threshold changes, and Sotheby's 2008, 2013 and 2015 changes.
- **The data**, for everything else. For each house, currency and quarter we tried hundreds of candidate schedules and kept the one that made the most hammers round. Then each change date was pinned down by scoring the sales either side of it under the old and new schedule. Things the press didn't tell us:
  - Christie's London limits were always exactly half the New York dollar amounts: $20,000 / £10,000, $50,000 / £25,000, and in mid-2013 **$75,000 / £37,500**.
  - Christie's London moved to £50,000 / £1m between its sales of 17 and 18 October 2013, three weeks after New York.
  - Phillips matched each change, weeks to months later (November 2007, June 2008, April 2013).
  - Before September 2007 the premium was 20% up to $500,000 at Christie's and $200,000 at Phillips, 12% above.
- **Validation.** Every sale near every change date agrees with the seed, except two Phillips benefit sales that no schedule fits. The top lots match published results. For example, Richter's *Abstraktes Bild* (Sotheby's London, February 2015) sold for £30,389,000, and we recover the published £27,000,000 hammer.

**Houses with no schedule.** The same test fits one flat rate per house and currency, trying every rate from 0% to 35% in half-point steps. The best rate is used if it makes at least half of at least 30 prices round; a wrong rate manages about one in five. 27 house–currency pairs qualify (5,074 lots), almost all at 24–25%. The rest (6,338 lots) get the default 25%, which is the median of the fitted rates. The build checks that the default stays within 2.5 points of that median. For these lots the hammer is an estimate, good to a few percent: many European houses add VAT to the premium, which a flat rate can't follow.

**Sales that charged no premium.** 17 sales (389 lots) were recorded "with premium", but their prices are already round. Most are benefit auctions (for the Guggenheim, MOCA, the New Museum, Artists for Haiti), where the buyer pays no premium. The price is the hammer.

**What's left.** 8 sales (190 lots) fit their house's schedule badly; the build counts them in a warning. Six are Christie's sales in Milan and Amsterdam, where VAT is added to the premium: the schedule × 1.20 (Italian VAT) or × 1.21 (Dutch VAT) fits them. The other two are charity sales with a reduced premium: Sotheby's (RED) auction in 2008 (a flat 10% fits) and Christie's *The 11th Hour* in 2013 (5%). They keep the house schedule, so their hammers are about 4% too high (the VAT sales: more premium came off than we take off) or 12–16% too low (the charity sales). That's 190 of 41,360 premium-inclusive prices.

**Check against the estimates.** Estimates are set on the hammer basis. For scheduled lots, the median price is 1.41 times the low estimate before conversion and 1.14 times after: back in line with the lots Lee recorded at hammer (1.20 times).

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
