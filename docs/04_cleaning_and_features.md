# Phase 2: Cleaning and Feature Engineering

*Started 21 December 2026. This document is the plan now; each section fills in with results as its step lands.*

Phase 1 stored the data **as recorded**. Phase 2 adds **judgements** on top, such as "this price includes a 25% fee" or "these two names are one company". Each judgement lives in a derived table, with its rule written down in a seed file or a SQL comment. The core tables never change, so every cleaned number can be traced back to its raw line.

## The plan

| Step | What | Needs | Status |
|---|---|---|---|
| 2.1 | Auction houses: decode names, group renamed companies, mark the big three | Nothing new | ✅ Done |
| 2.2 | Sizes, supports and attributions: dimensions in cm, canvas/panel/paper, "copy after" / "school of" | Nothing new | ✅ Done |
| 2.3a | Money in US dollars and constant 2025 dollars | JST and FRED (approved and downloaded) | ✅ Done |
| 2.3b | Fee basis: premium-inclusive prices back to hammer | Published fee schedules | ✅ Done |
| 2.4 | Repeat sales: find the same painting sold twice in the Lee data | Nothing new | ✅ Done |
| 2.5 | `artist_snapshot`: each artist's track record as of each sale, never after | 2.3 | ✅ Done |
| 2.6 | Model-ready tables for Models A, B and C, plus a second notebook | 2.2–2.5 | ✅ Done |
| 2.7 | [Phase 2 quiz](../learning/phase_02_quiz.md) | | ✅ Done |

## 2.1 Auction houses ✅

Lee records 469 auction-house names. Two problems:

- **HTML codes.** 110 names (5,926 lots) came from web pages with `&` written as `&amp;` and `'` as `&#039;`. They are decoded. The build stops if any other code appears, the same way it stops on an unmapped currency.
- **One company, several names.** Phillips traded as *Phillips de Pury* in the 2000s (10,039 lots), then as *Phillips* (3,800). Bonhams appears under five names. Without grouping, a model would learn two separate "house effects" from half the data each. That's like a backtest that doesn't join a company's old and new tickers. `seeds/house_group_map.csv` lists each grouping and why (rename, subsidiary, joint venture), so 469 names become 445 companies.

**The rule:** group names only when they are the same company, or that company's own saleroom or joint venture. A house the major later *bought* keeps its own name for sales before the purchase (e.g. *Butterfields* before 2002). Groupings for small houses were added only where the history is clear; an ungrouped small house simply stays its own group.

`house_tier` marks the big three of contemporary art (Christie's, Sotheby's, Phillips). They hold 59% of Lee lots.

## Correction: Lee's genre codes

*Found on 22 December 2026, while starting 2.4. It changes figures published in Phase 1.*

Lee's `genre` column mostly holds numbers, with no codebook. In Phase 1 we took the meanings from the authors' own model table, whose columns matched the codes with zero disagreements. **Those column names are wrong, so our "paintings" were prints.** The works themselves show it:

| Code | Authors' column | Really | Evidence |
|---|---|---|---|
| 1 | Photography | **painting** | Richter's *Abstraktes Bild* ($46M), Ruscha's *Smash*, Hockney's *Beverly Hills Housewife* |
| 2 | Print | **photograph** | Sugimoto, Sherman, Goldin; 36% of its lots are in sales named only for photographs, against 0.2–0.3% for the others |
| 3 | Sculpture | **work on paper** | Pettibon and Hockney drawings, Johns's *Zero through Nine*; not one of 24,624 lots has a depth |
| 4 | Painting | **print** | Hockney and Johns lithographs; 52% of its lots are in print and edition sales |
| 5, 6 | Others | **ceramics, rugs** | Grayson Perry pots; Robert Indiana's LOVE rugs |

| | Before | After |
|---|---:|---:|
| Lee paintings | 19,342 | **33,625** |
| Model A training lots (sold, priced) | 15,344 | **28,607** |
| Model B lots (2008 on) | 13,946 | **17,369** |
| Lee works on paper (flagged) | 342 | **24,966** |

**Why we missed it.** "Zero disagreements" felt like proof, but the authors' columns were made *from* the codes. Comparing them compared the same fact with itself. It's like confirming a trade against a report generated from your own blotter: it will always tie out. A check only counts if it could have failed, so the new evidence is all independent of the codes: what the sale was called, whether a lot has a depth, and famous works whose medium anyone can look up.

**Now the build would catch it.** `seeds/known_work.csv` lists nine famous works that must land in the right category, and sales named for photographs or prints must hold at least 80% of them (on the real data, 98% and 85%). Swap two codes, and the build stops.

**What it didn't affect.** Dollars, hammer prices, house names and sizes were worked out over every lot, whatever its category, so they stand.

**A limit that remains.** The source files works by technique. So a few unique canvases made with inkjet printing are coded as prints or photographs, such as Richard Prince's *Nurses* and Wade Guyton's untitled works. They stay excluded for now.

## 2.2 Sizes, supports and attributions ✅

Two derived tables, `artwork_physical` and `event_attribution`, built by `sql/derive/40_artwork.sql`. `v_event_value` carries `height_cm`, `width_cm`, `area_cm2`, `orientation`, `shape`, `support` and `attribution`.

### Sizes

Size is one of the strongest price drivers there is: a bigger canvas by the same artist sells for more. Each source writes it its own way, and two of the three ways were not documented anywhere. They're now written down, with the evidence, in `seeds/dimension_format.csv`:

| Source | Written as | Unit | Order | Evidence |
|---|---|---|---|---|
| Lee | two columns | inches | height, width | The authors' model table has `size_inchsqr` = height × width for 99.98% of lots. Richter's *Abstraktes Bild* ([catalogue raisonné 599](https://www.gerhard-richter.com/en/art/paintings/abstracts/abstracts-19851989-30/abstract-painting-6628)) is 118.31 × 98.62 in, which is its published 300 × 250 cm. *(First published here as no. 809-4, a different painting.)* |
| Goupil | "54 X 65", "85 1/2 X 59 1/2" | **centimetres** | height × width | Its fractions are halves, quarters, tenths and thirds: of about 3,400, only 2 are in the eighths and sixteenths of an inch ruler. Landscapes come out wider than tall (74%). |
| Knoedler | "36 1/4 x 28 3/4" | inches | **width × height** | Fractions in quarters, eighths and sixteenths. Read height-first, 79% of its landscapes would be taller than wide and 88% of its portraits wider than tall: clearly backwards. |

**The cross-check on units.** 58 artists have 10 or more sized paintings in *both* dealer books. Read as raw numbers, their Goupil sizes are 2.4 times their Knoedler sizes. With Goupil in centimetres and Knoedler in inches, the ratio is **0.94**. The same painters worked on the same sizes of canvas; only the ruler differed. The build re-runs both checks: it stops if the orientation test or the same-artist ratio (0.8–1.25) fails.

**Your Vermeers come out at their museum sizes.** Knoedler's *La Peseuse de perles* (*Woman Holding a Balance*) reads as 42.9 × 38.1 cm. The [National Gallery of Art](https://www.nga.gov/artworks/1236-woman-holding-balance) gives 42.5 × 38 cm for its stretcher (the painted surface is 39.7 × 35.5 cm; the canvas was extended at some point). *Young Girl with a Flute* reads as 20.0 × 17.8 cm, exactly the [museum's figure](https://www.nga.gov/artworks/1237-girl-flute).

**A rule that is right on average, not row by row.** *Officer and Laughing Girl* comes out 45.7 × 50.8 cm, but the [Frick's canvas](https://en.wikipedia.org/wiki/Officer_and_Laughing_Girl) is 50.5 × 46 cm. That clerk wrote height first. The order holds for 75–85% of each book in every decade from the 1880s to the 1960s, so there is no date at which it switched, and no way to tell which rows are the exceptions. This matters for features: **area does not depend on the order**, so it is reliable; orientation is right for most dealer rows, not all.

**Reading the text.** The first "A x B" pair is used. So "Toile seule 150 X 92#Avec cadre 172 X 112" gives the canvas, not the frame. Decimals ("38.5", "29,5") and fractions ("20 1/2") are read. These are left unread rather than guessed (all counted in a build warning):

- a sculpture's single height ("14 1/4 H")
- sizes ending "ft." or "f." (feet, or framed?)
- garbled fractions ("19 4/3", "54 1/1")
- sizes no painting could have (under 1 cm, over 10 m, or ten times longer than wide; mostly typing slips such as "29 X 451")
- Lee sizes of 0

Most dealer paintings have no size at all: the books recorded one for 39% of them. Of those, 99% are read.

### Supports

Only the dealer books name the support, for about 360 paintings: mostly Knoedler panels (240), then canvas (40), board (30), canvas laid on panel (25), porcelain (20), glass and copper. That is too few to be a model feature on its own, but panel is a useful flag for Old Masters later. Lee's `materials` is a number with no codebook. It's one of the questions in the email to the authors, and stays a plain category until they answer.

### Attributions

The catalogue qualifier on each event becomes a category (`seeds/attribution_map.csv`), following the cataloguing language in [the project overview](00_project_overview.md) (section 2.5):

| Category | Goupil | Knoedler | Examples |
|---|---:|---:|---|
| `full` (no qualifier) | 43,385 | 40,033 | the named artist; "peint par" |
| `copy` | 209 | 41 | "copie d'après", "copie par", "copy after" |
| `school` | 11 | 87 | "école de", "school" |
| `attributed` | 29 | 48 | "attribué à", "attributed" |
| `collaboration` | 41 | 34 | "et Verboeckhoven": two named painters, e.g. animals added to someone else's landscape |
| `uncertain` | 69 | 3 | "?", "possibly by", "or Batoni" |
| `follower` | 4 | 5 | "manner of", "style of", "follower of" |
| `reattributed` | 7 | 2 | "changed from", "re-attributed to Diepenbeeck" |

Every Lee lot is `full`: Lee has no qualifier field, and a living artist's lot is catalogued under their name.

**Attribution is a judgement made at a date.** Knoedler sold *Young Girl with a Flute* as a Vermeer, so its record is `full`. Today the National Gallery of Art catalogues it as more likely by a studio associate of Vermeer. The database keeps what the dealer said at the time, because that is what the buyer paid for. Using today's attribution to explain a 1920s price would be look-ahead bias. Each qualifier must match exactly one rule, or the build stops, the same as an unmapped currency. A new qualifier such as "atelier de" can't slip through as `full`.

**Why it matters:** a copy after Corot is not a Corot. Phase 3 will keep copies out of the artist's price history and the long-run index, and use the category as a feature elsewhere.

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
| `recorded` | 51,378 | Lee recorded the hammer price itself (everything before late 2006) |
| `schedule` | 29,559 | The house's fee schedule for that currency and date (`seeds/premium_schedule.csv`) |
| `house_rate` | 5,067 | A house with no schedule: a flat rate fitted from its own prices (below) |
| `default_rate` | 6,332 | Everything else: 25% |
| `no_premium` | 389 | Sales that charged no premium, mostly charity auctions |
| `unusable` | 72 | Sales recorded in the wrong units, found in [2.6](#26-model-ready-tables-): no hammer price |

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

**Houses with no schedule.** The same test fits one flat rate per house and currency, trying every rate from 0% to 35% in half-point steps. The best rate is used if it makes at least half of at least 30 prices round; a wrong rate manages about one in five. 27 house–currency pairs qualify (5,067 lots), almost all at 24–25%. The rest (6,332 lots) get the default 25%, which is the median of the fitted rates. The build checks that the default stays within 2.5 points of that median. For these lots the hammer is an estimate, good to a few percent: many European houses add VAT to the premium, which a flat rate can't follow.

**Sales that charged no premium.** 17 sales (389 lots) were recorded "with premium", but their prices are already round. Most are benefit auctions (for the Guggenheim, MOCA, the New Museum, Artists for Haiti), where the buyer pays no premium. The price is the hammer.

**What's left.** 8 sales (190 lots) fit their house's schedule badly; the build counts them in a warning. Six are Christie's sales in Milan and Amsterdam, where VAT is added to the premium: the schedule × 1.20 (Italian VAT) or × 1.21 (Dutch VAT) fits them. The other two are charity sales with a reduced premium: Sotheby's (RED) auction in 2008 (a flat 10% fits) and Christie's *The 11th Hour* in 2013 (5%). They keep the house schedule, so their hammers are about 4% too high (the VAT sales: more premium came off than we take off) or 12–16% too low (the charity sales). That's 190 of 41,360 premium-inclusive prices.

**Check against the estimates.** Estimates are set on the hammer basis. For scheduled lots, the median price is 1.41 times the low estimate before conversion and 1.14 times after: back in line with the lots Lee recorded at hammer (1.20 times).

## 2.4 Repeat sales ✅

The same painting sold twice is the purest price signal there is, because the object is held constant. It's the art market's version of a matched-pair trade: whatever changed, it wasn't the painting. Lee has no artwork ID, so the pairs have to be found.

**Result: 2,012 holding periods for 1,873 paintings**, each with a hammer price at both ends, plus 920 for works on paper. 18% of Lee's painting lots belong to a painting offered more than once. They're built by `sql/derive/50_repeat.sql` into `artwork_link` (which object each lot is) and `repeat_sale` (one row per holding period). `v_event_value` gains `object_id`.

### Two kinds of evidence

**1. Provenance.** Catalogues often name a lot's last auction: "Anon. sale; Sotheby's, New York, 16 May 2007, lot 271". Artist, date and lot number point to exactly one lot. Of the sales that paintings' provenance cites, **88% are in our data**. This finds pairs no title match could, because titles get translated: *Le patron* became *The boss*, and *Tree* became *Baum mit Panzer*.

**2. Matching.** Same artist, title and year, with height and width within one inch (older sizes were rounded to the inch). It runs only on paintings and works on paper. Two impressions of a print would match perfectly and still be two objects.

### The trap: sister works

Artists make series. Many works can share a title, a year and a size, and matching would "resell" one painting again and again. So a matched group is thrown out if it does something one object can't:

- **It appears twice in one sale.**
- **It comes back within a year of being sold.** Documented repeats almost never do (about 1%); series do it constantly. A quick return after a *failed* sale is fine: the owner is trying again.
- **An undistinctive title matches more than two lots.** That means a title used by five or more artists ("Untitled"), or by one artist for five or more different works ("Abstraktes Bild").

Whatever fails stays unlinked. A missed pair costs a little data; a false pair puts a made-up return into the index.

**Prices are never used to decide a match.** Rejecting pairs because "that price jump looks wrong" would delete the big winners and losers, which are exactly what the index should measure.

### How good are the matches?

**Test 1: grade them against the provenance.** Matching runs without seeing the citations. Then, where a lot names its last sale, does matching pick the same one?

| Rule | Agrees | Contradicts | Agreement |
|---|---:|---:|---:|
| Same distinctive title | 536 | 9 | **98%** |
| Similar or undistinctive title | 128 | 4 | **97%** |

The build stops if agreement falls below 90%. Matching alone finds just under half of the documented pairs, so the two kinds of evidence complement each other.

**Test 2: check them against prices.** Since prices weren't used, they can test the result. This is the spread of price changes over 1 to 6 years:

| Pairs of paintings | Spread (log points) |
|---|---:|
| Repeats named in provenance | 0.60 |
| Repeats found by matching | 0.65 |
| Different works: same artist, size and year | 0.79 |

Matched pairs behave much more like documented repeats than like sister works. They aren't identical, so **a minority of the matches may still be sister works**. The 98% is measured only where provenance exists, which is mostly at the big houses. Every link keeps its `link_rule`, so Phase 3 can build the index twice, once on documented pairs only, and see whether the answer changes.

### Broken sets: Eric Clapton's Richters

The first results had one Richter gaining 20% a year from 2001 to 2012, then losing 38% in a year. Neither happened. In 2001 Eric Clapton [bought three *Abstraktes Bild* canvases as one lot](https://www.bloomberg.com/news/articles/2012-09-13/clapton-to-sell-richter-for-20-million-20-times-price) for $3.4M. He sold one in 2012 and [another in 2013](https://en.wikipedia.org/wiki/Abstraktes_Bild_%28809-1%29). Both cite the 2001 lot truthfully, but comparing the price of three paintings with the price of one is like computing a return across a stock split without adjusting for it.

A cited lot now counts as a broken set, and is left unlinked, if two lots of one sale both cite it, if two differently titled lots cite it and the second doesn't mention that the first was sold, or if its own title says it held several works. That covers 13 sets. One gap remains: a set with no such title, from which only one part ever came back, looks like an ordinary resale.

### Reading the returns

The headline example is real. Richter's *Abstraktes Bild* (599) hammered at $550,000 in 1999 and £27M in 2015: **28.6% a year after inflation, for almost 16 years**.

It isn't typical. The median painting gained **4.7% a year in real terms, and 34% of resales lost money** (held for a year or more). Even that flatters the market:

- **Winners get resold.** Owners tend to sell what has gone up, and an artist whose market collapsed can't get a lot accepted. This is survivorship bias. Phase 3 compares this index with a hedonic one to size it.
- **Fees aren't in it.** Hammer to hammer measures the *market*. An investor also paid the buyer's premium going in and a seller's commission coming out.
- **Failed attempts are recorded, not averaged in.** `failed_offers_between` counts the times a painting was offered and didn't sell between two sales.

### A side finding: categories aren't perfect

Among repeat sales documented by provenance that involve a painting, about 10% call the same object a painting at one sale and something else, usually a work on paper, at the other. That gives a rough error rate for the category field, which the painting filter depends on.

## 2.5 Artist track records ✅

The best single clue to a painting's price is what the artist's other paintings have sold for. It's also the easiest place to cheat by accident, because the database knows how everything turned out. `artist_snapshot` has one row for each of the 114,283 Lee lots, holding only what was known **30 days before the sale**.

| Feature | Meaning |
|---|---|
| `artist_age`, `years_since_first_lot` | Where the artist is in their career |
| `prior_lots`, `prior_lots_same_kind` | How much auction history there is, in all media and in this one |
| `days_since_last_lot` | How recently the artist's market was tested |
| `median_hammer_5y`, `max_hammer_5y` | The usual and the highest price in the last five years, in 2025 dollars |
| `median_hammer_per_cm2_5y` | The usual price for the size |
| `bought_in_share_5y` | The share of the artist's lots that failed to sell |
| `prices_5y`, `offered_5y` | How many lots those figures rest on, so a model can learn how far to trust them |

### Three choices

- **The clock stops 30 days early, not the day before.** The big houses hold their sales in the same week, after the catalogues are printed. For a third of paintings, the artist's last one sold within 7 days, too late to use in a valuation. Waiting costs almost nothing: in a quick test on 7,498 paintings sold from 2011, price variation explained was 0.707 with a one-day gap and 0.706 with 30 days.
- **Like is compared with like.** A painting's history is the artist's other paintings. In the same test, size plus the artist's median explained 0.62 of price variation using paintings only, and 0.41 when prints and photographs were mixed in.
- **Failures count only where they were recorded**: from 2008, and not in sales with missing results (see [2.6](#26-model-ready-tables-)). Counting the rest would make artists look as if they never failed.

(That test trained on sales before 2011 and scored later ones. It ignores any overall shift in price level, so read it as a comparison between features, not as the accuracy of a finished model.)

### Proof that nothing leaks

1. **The rule is in the window itself.** Every calculation ends 30 days before the lot's own date, so the lot, the rest of its sale and everything later are never in view.
2. **A second count.** Each build recounts about 2,000 lots a different way (a plain join with a date filter) and stops if any number differs.
3. **Rewriting the future.** A test changes every result the valuer couldn't have known, turning sales into failures and failures into $9 million sales. No track record may move. Then it changes one result the valuer *did* know and checks that the record does move, so the test is able to fail.

### Does it say anything?

By itself, the artist's median price explains 45–49% of the variation in painting prices, about twice as much as size (19–24%). Still, guessing that median is within a factor of two of the real price only 48% of the time (artists with five or more recent prices). The rest is the painting itself, which is Phase 3's job.

A record of failing also predicts failing. These are paintings offered from 2010, by artists with ten or more offered in the years before:

| Failed before | Paintings | Failed this time |
|---|---:|---:|
| under 10% | 616 | 16.9% |
| 10–20% | 2,405 | 15.8% |
| 20–30% | 3,192 | 26.9% |
| 30–40% | 2,526 | 30.2% |
| 40% or more | 2,241 | 39.2% |

**Cold starts:** 844 paintings (2.5%) have no price history at all, and 2,407 more have fewer than five prices. Those need other evidence, such as size, medium, house and estimate.

### The authors' own features fail the audit

Lee's model table ships with ready-made career features and no description of how they were made. So [`audit_lee_features.py`](../src/fineart/profiling/audit_lee_features.py) rebuilds them from the raw sales; if a formula gives back the published numbers, that's how they were made. The full result is in the [audit report](../reports/lee_feature_audit.md).

| Columns | What they really are | Verdict |
|---|---|---|
| `meanprice_year`, `cnt_*`, `cot_*` and similar | Averages over the whole calendar year, **including the lot's own price** and later sales (99–100% of lots reproduced) | Never use |
| `price_usd_prev_5_mean` and similar | The artist's previous five lots, **including others in the same sale** (in 78% of two-lot sales, one lot's history contains the other's price) | Replaced by `artist_snapshot` |
| Exhibitions and ranking | One figure per calendar year, so a February sale can include November's shows | Not used; safe only with a one-year lag |

The first group matters most. When an artist sold one work in a country that year, `cnt_mean` *is* that work's price per square inch, so it "predicts" it perfectly (R² 1.00). An honest version, using the year before the sale, scores 0.27. Over all lots it's 0.37 against 0.25.

*Finance analogy:* it's like testing a trading rule on 2 January with that year's average price as an input. The backtest looks brilliant and can't be traded.

This says how the columns were made. It doesn't say the authors' published results are wrong: we haven't checked which columns their models used.

## 2.6 Model-ready tables ✅

Three tables, one row per example, built by [`95_model.sql`](../src/fineart/db/sql/derive/95_model.sql). The second notebook, [02_meet_the_training_data](../notebooks/02_meet_the_training_data.ipynb), walks through them.

| Table | One row is | Train (to 2012) | Validation (2013) | Test (2014–15) |
|---|---|---:|---:|---:|
| `model_a_fair_value` | a sold Lee painting | 24,376 | 1,965 | 2,243 |
| `model_b_sell_through` | a Lee painting offered from 2008, sold or not | 10,684 | 2,704 | 2,893 |
| `model_c_index` | a painting sale, dealer (48,232) or auction (28,584) | | | |

Model C's repeat-sales index uses `repeat_sale` directly: 2,012 painting resales.

### Sales whose results can't be true

Lee has no "unsold" flag. A lot with an estimate and no price is *read* as unsold, which only works where the source recorded the whole sale. Building Model B showed three gaps, now marked in `sale_record`:

| Gap | Example | Rule | From 2008 |
|---|---|---|---:|
| Failures not recorded | Christie's in 2008: 8 unsold of 1,375, in a financial crisis. Farsetti Arte: almost none in any year | Under 3% unsold in a house's year of 25 or more lots, or none in a sale of 40 or more | 120 sales, 2,259 lots |
| Results not in yet | Christie's, 14 April 2015: 72 of 72 "unsold", in the data's last weeks | Nothing sold in a sale of 8 or more lots | 20 sales, 408 lots |
| Prices in the wrong units | Two Danish sales: every price is about a tenth of its estimate | Usual price under a fifth of the estimate, 3 or more lots | 7 sales, 72 prices |

Left in, the first gap would teach Model B that "Christie's in 2008" and "Farsetti Arte" mean *sold*. Phase 1 found this trap for the years before 2007. It reaches further than we thought.

**The cost of the rules:** they judge a sale by its results, so a few genuine sell-outs go too, probably including Sotheby's (AUCTION) RED charity sale of February 2008. **What they miss:** mistakes in single lots. A Varejão painting in 2013 has a price of 1,450 reais against an estimate of 700,000–900,000. Phase 3 should use methods that one bad row can't pull around.

*This also corrects 2.5.* Artists' failure rates counted those sales as if nothing had failed. The table in 2.5 is updated; its pattern is unchanged.

### Choices

- **Split by date, never at random.** Train on the past, choose on 2013, grade once on 2014–15. *Finance analogy:* a walk-forward backtest.
- **`event_year` is not a feature.** A model has never seen a future year, and the year also encodes changes in what was recorded. `market_level_1y` does the job instead: whether paintings sold in the past year went above or below their artists' records. It was +0.46 in 2007 and −0.08 in 2009.
- **Model B needs an estimate.** An unsold lot is only in the data *because* it had an estimate, so "no estimate" would always mean "sold".
- **Three levels of information.** Columns are grouped as the work and artist, the sale it was placed in, and the estimate. Phase 3 can then ask what each adds. Being chosen for an evening sale is already a specialist's opinion.
- **Dealer sales count once.** The stock books enter 742 sales twice: one object, one year, usually the same price and buyer. The dealers have very few genuine resales, so the repeat-sales index rests on Lee.

### Checks that the answer isn't in the question

[`model_column.csv`](../src/fineart/db/seeds/model_column.csv) lists every column, what it means and whether a model may use it. The build stops if:

- a table and the list differ, or the splits overlap in time;
- one feature alone explains over 98% of the price;
- a feature is blank much more often for sold lots than unsold ones (over 5 points; the widest real gap is 2.8);
- any house, currency or other category with 100+ lots sold over 97% of the time. This is the check that would have caught Farsetti Arte.

The "rewriting the future" test from 2.5 now covers every Model B feature as well.

### The score to beat

Scored on 2013 only, for paintings with a price history, a size and an estimate:

| Guess | Typical miss | Within a factor of 2 |
|---|---:|---:|
| The artist's five-year median | ×1.91 | 53% |
| Three inputs and a straight line (notebook, section 5) | ×1.70 | 61% |
| The middle of the house's estimate | **×1.30** | **87%** |

A typical miss of ×1.30 means half the guesses are within a factor of 1.30 of the hammer price. The specialists are very good, and they've seen the painting. Two cautions: only sold lots are scored, which flatters estimates that were too high, and bidders read estimates too.

**One early result for Model B:** a painting that failed last time sold 60% of the time, against 71% for one that sold last time. That's although its estimate was typically about 30% lower than before. The trade calls such works *burned*. But is it the failure, or were they different paintings to begin with? For each failed painting we found others alike in more and more ways, with no earlier failure that we know of (notebook, section 7):

| Alike in | Failed before: sold | Others: sold | Gap |
|---|---:|---:|---:|
| nothing (everyone) | 60% | 72% | 12 points |
| artist | 60% | 67% | 7 |
| + size, within a factor of 1.5 | 61% | 67% | 6 |
| + made within 5 years | 62% | 65% | 4 |
| + big three or smaller house | 62% | 64% | **3** |

(Gaps are worked out before rounding.) The last gap is about the size of its own margin of error (±2.6 points, one standard error), so it could be luck. Most of the "burned" effect is about which paintings fail and where they're offered next: more than half come back at smaller houses, where everything sells less. Condition isn't in the data, and provenance is mostly missing for smaller houses, so neither could be matched.

## Deferred, with reasons

- **Linking Lee artists to ULAN (through Wikidata).** The Lee artists are living contemporary artists, while the Getty books end in 1970, so the two barely overlap and linking adds little to the models now. It's planned for the front end, where a stable artist ID matters.
- **The Lee `materials` codes.** There's no codebook, and the question is out to the authors. The code stays as a categorical feature.
