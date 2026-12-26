# Phase 3: Exploration and the Market Index

*Planned 24 December 2026, approved 25 December. Each section fills in with results as its step lands.*

**The question:** how much did the art market itself rise or fall each year, apart from any one painting?

**Why we need it.** A painting sold for $100,000 in 2006. What is that sale worth as evidence in 2012? That depends on what the market did in between. The index answers it, and three later parts use it: the fair-value model (Phase 4), the growth rates in the valuation engine (Phase 6), and the interest-rate question from the start of the project.

**Why not just average the prices?** Because each year sells different paintings. If 2007 brings more large canvases by famous artists, the average jumps even if nothing became more valuable. An index has to compare like with like.

## The plan

| Step | What | The one idea it teaches | Status |
|---|---|---|---|
| 3.1 | Look at the data: how prices are spread, and what moves with them ([third notebook](../notebooks/03_what_moves_a_price.ipynb)) | Why art prices are read in multiples, not dollars | ✅ Done |
| 3.2 | **Like-for-like index**, auctions 1985–2013: every sale, adjusted for artist, size, material code and house ([fourth notebook](../notebooks/04_the_market_index.ipynb)) | Regression as a machine for "alike in everything else" | ✅ Done |
| 3.3 | **Repeat-sales index**, auctions 1985–2013: the same painting, sold twice | Letting each painting be its own comparison | Next |
| 3.4 | Why the two disagree, and which to trust | Survivorship, measured instead of just named | |
| 3.5 | **Dealers' index**, 1883–1970: Goupil and Knoedler | How far an old ledger can be pushed | |
| 3.6 | Use it: parts of the market side by side, and art against stocks, bonds, houses and interest rates | Return against risk | |
| 3.7 | Five puzzles, one at a time | | |

## What the data can support

Before planning, we measured how *uncertain* each index would be. We didn't look at what any of them say. That order matters: whoever sees the answer first can always find a reason to prefer the method that gave the nicer one.

| Index | Years | Built from | Typical margin of error for one year |
|---|---|---:|---|
| Like for like | 1985–2013 | 24,848 sales, 470 artists | ±7% to ±15% |
| Repeat sales | 1985–2013 | 1,595 resales | ±15% to ±32% |
| Dealers | 1883–1970 | 21,355 sales | ±12% to ±31% |

(95% margins, compared with a base year, from a quick trial. They treat sales as independent, so the real ones will be wider.)

- **Yearly is possible, but only just for repeat sales.** That index will be drawn with its band, not as a bare line.
- **The dealers' index starts in 1883.** Of 15,343 earlier sales in dollars, only 84 have a size.

## Rules, fixed before seeing any result

1. **Stop at 2013.** 2014 and 2015 are the test years, and an index that includes them would show us the answer. They are added at the end of modelling.
2. **Leave out the house's estimate.** The specialists already know where the market is, so adjusting for their estimate would remove the very movement we want to measure.
3. **Everything in 2025 dollars, on the hammer price**, as in Phase 2. Dealer prices are what the client paid.
4. **Resales within a year are left out**, and pairs held for longer count for less, because more can happen to a painting in 20 years than in two. This is the method behind the Case-Shiller house price index.
5. **No year stands on a margin wider than ±33%.** If one does, it is merged with its neighbour.
6. **Two uses, two versions.** Looking back, the index may use every year up to 2013. Anything handed to the fair-value model must be rebuilt as it stood at the time, using earlier sales only. It's the same rule as Q14 in the Phase 2 quiz.

## How we'll know it works

- **A pretend market.** We invent sales where the true index is known, then check that both methods recover it. This runs in the tests, with no downloaded data.
- **A pretend market where only winners are resold.** This shows how far survivorship alone can push the repeat-sales index, which is what 3.4 needs.
- **Published studies**, as a rough guide. They cover other artists and years, so we expect the same neighbourhood, not the same number:
  - [Renneboog and Spaenjers (2013)](https://econpapers.repec.org/RePEc:inm:ormnsc:v:59:y:2013:i:1:p:36-53), like for like: 3.97% a year after inflation, 1957–2007.
  - [Korteweg, Kräussl and Verwijmeren (2016)](https://econpapers.repec.org/RePEc:oup:rfinst:v:29:y:2016:i:4:p:1007-1038.), repeat sales, 1960–2013: 8.7% a year, falling to **6.3%** once they corrected for winners being resold. (The summary doesn't say whether that is before or after inflation. We'll check before comparing.)
  - [Mei and Moses (2002)](https://ideas.repec.org/a/aea/aecrev/v92y2002i5p1656-1668.html), repeat sales, 1875–2000: roughly comparable to government bonds, and behind US stocks.

## Known problems, stated early

- **Our artists may be survivors too.** The auction data covers living artists that the dataset's authors chose, and 249 of the 470 first appear in 2000 or later. If they were chosen *because* they did well, both auction indexes measure successful artists, not the whole market. Step 3.4 checks how they were chosen, and whether artists already selling in 1985 tell a different story from the newcomers.
- **An artist's career is not the market.** A painter who goes from unknown to famous raises prices with no help from the market. The like-for-like index can't fully separate the two.
- **Dealer prices are private**, with the dealer's margin inside. They get their own index and are never mixed with auction prices.

## Decisions, approved 25 December 2026

1. **Two lines with a gap, not one long line.** The dealers stop in 1970, and from 1971 to 1984 we have only 1,016 auction sales. Only one artist appears in both the dealers' books and the auction data: Pierre Soulages, with eight Knoedler sales from 1966 to 1970. One painter can't connect two markets. Phase 1 suggested bridging the gap with published indexes. That would be a guess drawn as a fact, so it stays open, and we say why.
2. **One new package: `statsmodels` 0.15** (from PyPI, BSD licence, 11 MB, or about 50 MB with the packages it needs). It's the standard Python library for regression. It gives margins of error and readable result tables, and Phases 4 and 5 use it too.

**No new data is needed.** Stocks, bonds, house prices and interest rates back to the 1890s or earlier are already in the database, from the JST dataset.

## 3.1 What moves a price ✅

Paintings sold up to 2012, in the [third notebook](../notebooks/03_what_moves_a_price.ipynb). It's written as puzzles: guess first, then run the cell.

**Prices need a ruler that multiplies.** The average price is $260,000, but the middle one is $48,000: 82% of paintings sold for less than "average". The top 1% took 31% of all the money. On a log scale, where each step is a multiple, the same prices form a smooth hill. So the index works in multiples, and its "typical price" is the middle of that hill.

**Much of what looks like a house effect is the artist.**

| | All paintings | Same artist |
|---|---:|---:|
| Big three against smaller houses | ×5.2 | ×2.0 |
| Evening sale against day sale | ×7.4 | ×3.7 |

What's left isn't purely the house either, because it also picks each artist's best works. Size matters less than you'd think: twice the area goes with about 1.5 times the price.

**The typical price can fall when no price does.** It dropped 47% from 2008 to 2009. But give every artist one fixed price tag for all years, and it still drops 24%, because fewer expensive artists were on offer. Setting the tags four different ways gave 20% to 24%, or 35% to 44% of the whole fall measured in multiples.

![Typical price by year, with real prices and with every artist's price frozen](figures/03_frozen_prices.png)

So a chart of yearly medians, the kind often quoted in the press, mixes two things: what happened to prices, and what people chose to sell. The index has to separate them.

**A correction to the plan.** It said the auction index would adjust for *surface* (canvas, panel, board). The auction data doesn't record surfaces, only an unexplained material code, so 3.2 uses that code instead. The uncertainty trial above had no surface in it either, so its margins stand.

## 3.2 The like-for-like index ✅

Built by `src/fineart/index`, with every year in [reports/market_index.md](../reports/market_index.md). The [fourth notebook](../notebooks/04_the_market_index.ipynb) walks through it, one puzzle at a time.

![The like-for-like index, 1985 to 2013, with its 95% margin and the typical price](figures/04_market_index.png)

**How it works.** A regression splits every price into parts that multiply together: the artist, the size, the material, the house and the year. What it gives to the year is the market. It uses 24,848 sales by 462 artists; 459 sales without a recorded size are left out.

**What it says**, after inflation:

- **6.7% a year from 1985 to 2013** (95% margin: 5.4% to 8.0%).
- **The start date changes everything.** From 1990, the top of the boom, it's 0.6% a year, and the margin includes zero.
- **The 1990s crash was worse than 2009.** Prices lost 65% from 1990 to 1996, and took until about 2006 to climb back. From 2008 to 2009 they lost 29%.

**Making it fair, one step at a time:**

| Held alike | 2008 to 2009 | Per year, 1985–2013 |
|---|---:|---:|
| Nothing (the typical price) | −46% | +3.8% |
| + the artist | −32% | +5.7% |
| + the size | −32% | +6.1% |
| + the material | −31% | +6.2% |
| + the house | **−29%** | **+6.7%** |

The same correction shrinks the crash and *raises* the long-run growth. In 2009 the expensive artists stayed away, so the typical price fell too far. Over 28 years the number of artists sold each year grew from 42 to 283. Most of the newcomers were cheaper, which held the typical price back while the market rose.

**Why we believe it:**

- **A pretend market.** In 40 invented markets with a known answer, the 95% margins contained the truth 96% of the time. Where prices really fell 42%, the index said 43% and the typical price said 67%.
- **Fixed in advance.** The method and its stress tests were committed before the first run on real sales.
- **Built twice.** A second version, with a separate column for every artist, matches it to 12 decimal places.
- **Five changes of method** give 5.6% to 6.8% a year. The lowest holds evening and day sales alike too. Sale names rarely say which it was in the 1980s, so that version partly measures record-keeping.

**The margins allow for one artist's sales moving together**, so they're wider than in the trial: 28% at most, within the 33% rule. No years had to be merged.

**What to be careful about.** 6.7% is well above the 3.97% that Renneboog and Spaenjers found for 1957–2007. The years and artists differ, but so may the artists' luck: ours may be the ones who made it. The index also counts part of each artist's rise to fame as "the market". Step 3.4 takes this on. And it's the market's return, not an owner's, because fees come out of that.

## Not in this phase

- **Forecasting.** That belongs to the valuation engine (Phase 6), which will use scenarios, not a single number.
- **Goupil before 1870.** Those 4,532 sales are still in francs and have almost no sizes, so they could only give a crude line.
