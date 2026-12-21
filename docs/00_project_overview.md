# Fine Art Valuation with Machine Learning

## Phase 0: Project Overview, Market Primer and Roadmap

*Written 20 December 2026. Market figures are the latest published on that date. Check them again before quoting them in a presentation.*

---

## 1. Verdict on the idea

This is a strong project, and it tackles a real problem. Economists have been modelling art prices since the 1970s. Auction houses and data firms (Artnet, Artprice, MutualArt) run their own versions. A 2023 *Journal of Finance* paper ("Biased Auctioneers") showed that machine learning on images and catalogue text can predict where auction-house estimates go wrong. That helps us in two ways: there is research to build on, and there are hard, honest benchmarks to measure against.

Four adjustments turn this from "a price predictor" into something a Christie's specialist would take seriously:

1. **A painting has no cash flows, so a literal DCF doesn't apply.** The art version works like this: take the expected future sale price, subtract selling costs and holding costs (insurance, storage, conservation), and discount the result at a rate that reflects risk and illiquidity. The growth rate comes from a forecast of the art market index, not from company earnings. Section 4.5 sets this out.
2. **Sold vs unsold is central, not a side model.** We only see prices for lots that sold. A price model trained only on sold lots, with no correction, is biased upward, and the bias is worst for the riskiest works. The two models have to be connected (selection bias, Section 4.3).
3. **Inflation and interest rates belong in the time dimension.** Every painting sold in New York in May 2026 faced the same interest rate. So rates can't explain why one painting sold for more than another that week. They explain how the whole market moves over time. We therefore adjust prices for inflation, build a market index, and let macro variables drive the index forecast.
4. **Data is the hardest part and the biggest risk.** Auction records are scattered and partly behind paywalls, and their terms of use often forbid automated scraping. A narrow, deep, well-documented dataset beats a broad, messy one. We should choose a market segment first.

**The pitch to someone at Christie's:** *"This model values a lot without seeing your specialists' estimate. It says how confident it is and why, predicts the chance the lot goes unsold, and shows where house estimates have historically been too high or too low."* That is what makes the project professional.

---

## 2. The art market in fifteen minutes

### 2.1 Size and structure

| Measure | 2025 |
|---|---|
| Global art sales (dealers + auctions) | **$59.6bn**, up 4% after two years of decline, still below the 2022 peak |
| Dealer and gallery sales | $34.8bn (about 58%) |
| Auction sales (public + private) | $24.8bn (about 42%) |
| Largest markets by value | US 44%, UK 18%, China 14%, France 8% |

*Source: Art Basel & UBS Global Art Market Report 2026 (Arts Economics, Dr Clare McAndrew).*

**2026 so far:** a strong rebound at the top of the market. Christie's projects **$8.5bn** in global sales for 2026, its best year ever and up 38% on 2025's $6.2bn. Of that, $6.5bn was at auction (with a 90% sell-through rate) and $1.9bn was private sales. Sotheby's reports $9.7bn, but its figure includes real estate. Christie's top lot of the year was Jackson Pollock's *Number 7A, 1948*, at $181.2m.

What this means for the project:

- **We can only see the auction market.** Dealer prices are private, and so are the private sales that auction houses broker. Our model learns the *auction* market, which is about 40% of the total by value. Say this up front in any presentation.
- **Value is extremely concentrated.** A small number of lots above $10m account for a large share of auction value, while most lots sell for a few thousand dollars. Prices span more than five orders of magnitude, so we model log(price).
- **The market is cyclical.** It peaked in 2022, fell in 2023 and 2024, partly recovered in 2025, and rebounded in 2026 on the back of trophy lots. A model trained in one period and tested in another will feel this.
- **Primary vs secondary market.** The primary market is a work's first sale, usually through the artist's gallery at a price the gallery sets. The secondary market is any resale, through dealers or at auction. Auctions are secondary-market sales.

### 2.2 How an auction works: vocabulary you need to know

| Term | Meaning | Why it matters for modelling |
|---|---|---|
| **Low / high estimate** | The specialist's published range, e.g. $800k to $1.2m | The strongest single predictor of price, and the benchmark to beat |
| **Reserve** | The confidential minimum price agreed with the seller (the consignor). By convention it is not above the low estimate | Not public. A lot that doesn't reach it goes unsold |
| **Hammer price** | The winning bid when the hammer falls | The "pure" price |
| **Buyer's premium** | A fee added on top of the hammer price. Christie's rates from September 2025: 27% up to $1.5m, 22% from $1.5m to $8m, 15% above $8m | Houses report prices *including* the premium. The rates change every few years, so hammer and premium prices must be put on the same basis across years |
| **Price realized** | Hammer price + buyer's premium | What results pages usually show |
| **Bought in (BI)** | The lot didn't reach its reserve and went unsold | The target of our classifier. No price is observed |
| **Sell-through rate** | Share of offered lots that sold (by number or by value) | Christie's 2026: 90%. Varies by sale and segment |
| **Guarantee** | The house promises the consignor a minimum price whatever happens at the sale | In financial terms, the house has written a **put option**. Catalogues mark these lots with a symbol |
| **Irrevocable bid (third-party guarantee)** | An outside party commits in advance to bid at a set level, and is paid a fee if someone else outbids them | These lots are effectively pre-sold, which pushes sell-through rates up |
| **Withdrawn** | Pulled from the sale beforehand | Often not published. A hidden form of failure |
| **Seller's commission, artist's resale right** | Fees paid by the seller; the resale right (droit de suite) applies in the UK and EU | Part of transaction costs in our valuation engine |
| **Evening vs day sale** | The evening sale is the marquee event for top works; the day sale handles the rest | A strong context feature |
| **Private sale** | The auction house brokers a deal outside the saleroom | Not observed. About a quarter of Christie's volume |

### 2.3 Market segments

Auction houses organise their departments by period, and each segment behaves differently:

- **Old Masters** (roughly before 1800): few sales, attribution is everything, long provenance.
- **19th-century European art**
- **Impressionist & Modern** (about 1870 to 1945)
- **Post-War & Contemporary** (1945 to today). Christie's now groups much of this as "20th/21st Century".
- **Ultra-contemporary** (artists born after about 1975): fast-moving, speculative and volatile, with little price history.

### 2.4 What drives price

| Driver | Example features | Notes |
|---|---|---|
| **Artist** | identity, living or dead, career stage, market depth (number of lots sold) | Usually the biggest single driver. The model must learn an "artist level" |
| **Physical** | medium (oil on canvas is worth far more than works on paper), support, height, width, log(area) | Bigger is more expensive, with diminishing returns |
| **When it was made** | year executed, artist's age at the time | "Peak period": David Galenson shows that some artists peak young (conceptual innovators such as Picasso) and others late (experimental artists such as Cézanne) |
| **Content and look** | subject, genre, palette, composition | Image embeddings (e.g. CLIP) capture this |
| **Authenticity and cataloguing** | attribution term, signed, dated, listed in the catalogue raisonné (the official list of an artist's works) | See 2.5. This alone can move price tenfold or more |
| **Provenance** | number of previous owners, famous collections, museum sales, gaps in ownership between 1933 and 1945 | Famous owners add a premium. A 1933–45 gap flags a risk that the work was looted in the Nazi era and may face a restitution claim |
| **Exhibitions and literature** | number and prestige of exhibitions and publications | Signals institutional approval |
| **Freshness** | years since the work last appeared at auction | Fresh works sell better. A recent failure "burns" a work |
| **Condition** | relined, restored, condition notes | Hard to get; often only in condition reports |
| **Sale context** | house, city, evening or day sale, season (the May and November New York sales), lot number, guarantee | Context shapes how many bidders compete |
| **Market state** | segment index, artist momentum, macro conditions | Changes over time (Section 4.6) |

### 2.5 Cataloguing language (especially Old Masters)

Christie's catalogues use strict terms that state the specialists' view of who made a work. From most to least confident:

| Catalogue heading | Meaning |
|---|---|
| **Rembrandt van Rijn** (full name) | In the house's opinion, a work by the artist |
| **Attributed to Rembrandt** | Probably by the artist, in whole or in part |
| **Studio of / Workshop of Rembrandt** | Made in the artist's studio, possibly under his supervision |
| **Circle of Rembrandt** | By an unidentified hand closely associated with the artist |
| **Follower of / Manner of Rembrandt** | By a painter working in the artist's style, at the same time or later |
| **After Rembrandt** | A copy of a known work |

Turning these headings into a feature takes little effort and adds a lot. Getting it right shows a specialist that you understand the market.

### 2.6 Known anomalies (findings from the research)

- **Estimates anchor prices.** Beggs & Graddy (2009): prices are pulled toward the published estimates, even after controlling for quality.
- **The declining price anomaly.** Identical or similar items sold later in the same auction tend to fetch less (Ashenfelter 1989 for wine; Beggs & Graddy 1997 for art).
- **Burned lots.** Works that failed to sell recently fetch less when offered again.
- **Masterpieces underperform.** Mei & Moses (2002): the most expensive works tended to earn lower returns afterwards.
- **Estimates are biased in predictable ways.** Mei & Moses (2005) and Aubry et al. (2023): part of the error in estimates can be predicted. This is the gap our model aims at.
- **Art follows wealth at the top.** Goetzmann, Renneboog & Spaenjers (2011): art prices move with top incomes and stock markets.

### 2.7 Art as an asset

- **No cash flows.** Owning art costs money: insurance, storage, conservation, framing, transport.
- **High transaction costs.** Buyer's premium (up to 27%) plus seller's commission means buying and later selling a work can cost 25–40% of its value. A work has to appreciate a lot just to break even.
- **Illiquid and slow.** Selling takes months, and a seller may wait for the right season's marquee sale.
- **Modest returns once corrected.** Most long-run studies find real (inflation-adjusted) art returns in the low single digits per year: below stocks, with high volatility. Korteweg, Kräussl & Verwijmeren (2016) show that naive indices overstate returns, because the works that come back to auction tend to be the winners.
- **The "aesthetic dividend".** Collectors accept lower financial returns because they enjoy owning the work. That non-financial return explains why art can look overpriced to a pure investor.

---

## 3. Key machine learning ideas you'll meet

You don't need to know these yet. Each one is taught in the phase that uses it.

| Concept | One-line idea | Phase |
|---|---|---|
| **Log transform of the target** | Model log(price) so that errors are proportional: being 10% off counts the same for a $10k work and a $10m work | 3–4 |
| **Hedonic regression** | Price as the sum of the values of an object's characteristics. The classic model for art, housing and cars | 3–4 |
| **Fixed effects** | One indicator (dummy) variable per artist or per year, which absorbs everything that stays constant about it. The year dummies form a price index | 3–4 |
| **High-cardinality categoricals** | With thousands of artists, one-hot encoding breaks down. Use target encoding, CatBoost or embeddings instead | 2, 4 |
| **Cold start and shrinkage** | An artist with only three sales shouldn't get an extreme estimate. Pull it toward the group average (hierarchical or mixed-effects models) | 4 |
| **Data leakage** | Using information that wasn't available at prediction time. The classic trap here: computing an "artist average price" that includes future sales | 2, 4 |
| **Time-based validation** | Train on the past, test on the future. Random splits make models look better than they are on time-ordered data | 4–5 |
| **Selection bias and censoring** | Unsold lots have no price, so we only see prices for the lots that sold. Fixes: Heckman correction, Tobit models | 5 |
| **Class imbalance** | With only 10–30% of lots unsold, accuracy is misleading. Use ROC-AUC, PR-AUC and recall | 5 |
| **Probability calibration** | A "70% chance of selling" should come true 70% of the time. Essential here, because we multiply probabilities by prices | 5 |
| **Prediction intervals** | Quantile regression and conformal prediction give a range, not just a single number | 4 |
| **SHAP values** | Break a prediction into each feature's contribution, e.g. "+$300k for size, −$120k for attribution" | 4 |
| **Embeddings** | Neural networks turn images or text into vectors, so similar paintings sit close together. Used as features and for "similar works" search | 4, 7 |
| **Entity resolution** | Working out that two records with different titles or rounded dimensions are the same painting | 2 |
| **Time-series forecasting** | ARIMA and VAR models of the market index, driven by macro variables | 6 |
| **Monte Carlo simulation** | Simulate thousands of possible futures to get a distribution of outcomes | 6 |

---

## 4. System design

### 4.1 Architecture

```mermaid
flowchart LR
    subgraph Sources
        S1[Auction results]
        S2[Museums, Wikidata,<br/>artist data]
        S3[Macro: CPI, rates,<br/>equities, FX, wealth]
    end
    S1 --> DB[(Art database)]
    S2 --> DB
    S3 --> DB
    DB --> FE[Cleaning and<br/>feature engineering]
    FE --> A[Model A<br/>Fair value<br/>regression]
    FE --> B[Model B<br/>Sell-through<br/>classification]
    FE --> C[Model C<br/>Market index<br/>and forecast]
    A --> B
    A --> D[Model D<br/>Valuation engine<br/>DCF-style Monte Carlo]
    B --> D
    C --> D
    D --> API[API]
    API --> UI[Front end: search,<br/>painting page, compare,<br/>market dashboard]
```

### 4.2 Model A: Fair value (regression)

*Question it answers: "What would this work fetch at auction today?"*

- **Target:** log(price realized), converted to US dollars and adjusted for inflation (or with time effects in the model).
- **A ladder of models**, each of which must beat the one before:
  0. Simple benchmarks: the artist's median price, and the **auction house mid-estimate** (the benchmark that matters most)
  1. Hedonic linear regression (OLS) with artist and year fixed effects. Easy to interpret, and it produces the price index
  2. Regularised regression (Ridge, Lasso)
  3. Gradient boosting (LightGBM, CatBoost)
  4. A mixed-effects (hierarchical) model for artists with few sales
  5. Everything above, plus image and text embeddings
- **Two versions.** The *estimate-free* model gives an independent valuation, useful to collectors and for auditing estimates. The *estimate-aware* model uses the house estimate for maximum accuracy. Comparing them shows where estimates add information and where they are biased.
- **Output:** a point estimate, an 80% interval and a SHAP explanation.

### 4.3 Model B: Sell-through (classification)

*Question it answers: "Given this estimate and these conditions, how likely is the lot to sell?"*

- **Target:** sold = 1, bought in = 0 (and withdrawn, where we can see it).
- **Key features:** *estimate aggressiveness*, meaning the house's low estimate divided by Model A's fair value (an estimate set above fair value is more likely to fail); guarantee flag; freshness; segment momentum; conditions across the whole sale.
- **Models:** logistic regression first, then gradient boosting. Calibrate the probabilities (Platt scaling or isotonic regression). Evaluate with ROC-AUC, PR-AUC, Brier score and calibration curves.
- **Link to Model A through selection correction.** Model B's probability feeds into the price model (Heckman-style), so fair value isn't biased by only seeing the sales that succeeded.

### 4.4 Model C: Market index and forecast (time series)

*Question it answers: "How has this segment of the market moved, and where might it go?"*

- Build two indices for each segment and compare them with published ones. A **hedonic index** comes from the year or quarter coefficients in Model A's regression. A **repeat-sales index** comes from the same work selling twice.
- Forecast with macro drivers: real interest rates, stock market returns, growth in top-end wealth, US dollar strength and inflation. Models: ARIMA, then VAR, then scenario analysis.
- **Honest framing:** forecasts of art indices are weak. We output **scenarios** (base, bull, bear, interest-rate shock) with wide ranges, not a single growth number.

### 4.5 Model D: The valuation engine ("DCF for art")

```
Fair value today       V0 = Model A estimate (with interval)

Expected price at T    E[P_T] = V0 × ∏ (1 + g_t)
                       g_t = segment index growth (Model C scenario)
                             + artist-specific drift, shrunk toward the segment

Expected proceeds      E[R_T] = p_sell × E[P_T | sold] × (1 − c_sell)
                              + (1 − p_sell) × (fallback: private sale, or re-offer at a discount)

Present value          PV = E[R_T] / (1 + r)^T  −  Σ h_t / (1 + r)^t

Discount rate          r = risk-free rate + art risk premium + illiquidity premium
```

Here `c_sell` is selling costs, `h_t` is yearly holding costs (insurance, storage, conservation) and `p_sell` comes from Model B.

**Investment view:**
1. Purchase cost = V0 × (1 + buyer's premium).
2. Simulate thousands of paths (Monte Carlo), drawing from the price interval, the index scenarios and the sell-through probability.
3. Report the distribution of net returns (IRR), the probability of a loss, and a comparison with a target return (hurdle rate).

**The key insight:** if expected appreciation equals the discount rate and there are no costs, PV = V0. In other words, the method agrees with today's fair value. The useful outputs are the *gap* (expected net return vs required return) and the *spread* (how wide the range of outcomes is). The difference between what collectors pay and what pure finance would justify is a rough measure of the aesthetic dividend.

### 4.6 Where inflation and interest rates come in

| Mechanism | How we handle it |
|---|---|
| Inflation makes old prices incomparable | Convert to one currency at the exchange rate of the time, then adjust with CPI to constant dollars. For sales before about 1900, use long-run series (Bank of England, MeasuringWorth) |
| "Art appreciated 1,000×" mixes inflation with real growth | Report nominal and real indices separately |
| Interest rates change the opportunity cost of holding art | The real rate drives the index forecast and is part of the discount rate |
| Rates change financing costs (dealer inventory, loans secured on art) | Also an index-level driver |
| Stock markets and top-end wealth drive demand | Index-level drivers (S&P 500 returns, wealth share of the top 0.1%) |
| Currency moves (a strong dollar) shift global demand | Exchange rates as index drivers; all prices converted to US dollars |

**A caveat to state in any presentation:** a few decades of data give only a few dozen independent macro "observations", so macro effects are estimated with a lot of noise. Very old sales are scarce, and that market was very different from today's.

---

## 5. Data

### 5.1 What's available

| Source | What it gives | Prices? | Access | Notes |
|---|---|---|---|---|
| Christie's, Sotheby's, Phillips, Bonhams results pages | Title, medium, dimensions, estimate, price realized, provenance, exhibitions, literature, catalogue essay, image | Yes for sold lots; estimates for unsold ones | Free to view; automated access often restricted by terms of use | Richest source. Check terms and robots.txt first |
| Artnet Price Database, Artprice, MutualArt, askART | Auction records gathered from thousands of houses | Yes | Paid subscription (MutualArt has a limited free tier) | Best coverage; licences usually forbid redistribution |
| Getty Provenance Index | Historical sale catalogues and dealer stock books (e.g. Knoedler, Goupil) | Yes, historical (17th–20th century) | Free, downloadable | Ideal for long-horizon and inflation studies |
| Museum open-access APIs (Met, Art Institute of Chicago, Rijksmuseum, Cleveland, Harvard, Smithsonian) | Object records, public-domain images, artist info | No | Free (some need an API key) | "Number of works in major museums" as a reputation proxy; images for the front end |
| Wikidata, Wikipedia (including the Pageviews API) | Artist biographies, movements, nationality, dates, popularity | No | Free | A proxy for fame and attention |
| WikiArt | Style and genre labels, images | No | Terms of use apply | Labels for style classification |
| FRED (St. Louis Fed) | CPI, interest rates, S&P 500, exchange rates | n/a | Free API | Macro data |
| Bank of England "A Millennium of Macroeconomic Data", MeasuringWorth | Very long-run UK and US inflation and interest rates | n/a | Free | For 18th- and 19th-century sales |
| World Inequality Database | Income and wealth shares of the top 1% and 0.1% | n/a | Free | The "Art and Money" channel |
| Art Basel & UBS report; Artprice and Artnet annual reports | Market totals | Aggregate only | Free (some require registration) | Context and sanity checks |
| Kaggle and academic replication datasets | Pre-scraped auction data | Sometimes | Free | Quality and licences vary; inspect carefully |

### 5.2 Legal and ethical ground rules

- Read each site's terms of use and robots.txt before collecting anything. Many auction sites forbid automated access. Where they do, use official APIs, licensed data, small-scale manual collection, or ask permission.
- Collect slowly and identify the client honestly. Never flood a server with requests.
- Don't republish raw data from paid databases or scraped sites. Publish models, aggregates and code instead.
- **Images:** works by living artists, or by artists who died less than 70 years ago, are usually under copyright. A public app should use public-domain images (museum open access, CC0), or small thumbnails with links. Check each case.
- Valuations are estimates, not financial advice. The app should say so.

### 5.3 Database sketch

```mermaid
erDiagram
    ARTIST ||--o{ ARTWORK : creates
    ARTWORK ||--o{ LOT : "offered as"
    SALE ||--o{ LOT : contains
    AUCTION_HOUSE ||--o{ SALE : holds
    ARTWORK ||--o{ PROVENANCE_EVENT : "owned by"
    ARTWORK ||--o{ EXHIBITION : "shown in"
    ARTWORK ||--o{ LITERATURE : "published in"
    ARTIST ||--o{ ARTIST_SNAPSHOT : "stats as of a date"
```

- **lot**: low and high estimate, currency, hammer price, premium price, sold flag, guarantee flag, attribution term, lot number
- **sale**: auction house, city, date, sale type (evening, day, online)
- **artist_snapshot**: what was known about an artist on a given date (sales so far, median price, sell-through, museum holdings, Wikipedia pageviews)
- **Support tables**: macro series, exchange rates, image embeddings

Two design points matter most:

1. **An artwork is not a lot.** One painting can be offered many times over the decades. Linking those records (entity resolution) gives us repeat sales and freshness.
2. **Point-in-time features.** `artist_snapshot` stores what was known on each date, so a model predicting a 2015 sale only sees artist statistics up to 2015. This prevents leakage.

### 5.4 Recommended scope

**Recommendation:** Impressionist & Modern plus Post-War & Contemporary **paintings** at the major houses (Christie's, Sotheby's, Phillips, Bonhams), from about 2000 to today. Start with 100–300 artists who sell often. The data is dense, prices are clear, and this is where Christie's earns most of its money.

Later extensions could be Old Masters (to model attribution) or a long-run inflation study using the Getty historical data.

**Size target:** 10,000–50,000 lots is enough for a serious model. More helps, but quality matters more than quantity.

---

## 6. What will impress someone at Christie's

**Will impress:**

- An honest benchmark against the house's own estimates, including where the model loses.
- Estimate-free and estimate-aware models, with an analysis of when estimates run too high or too low.
- Calibrated probabilities of a lot going unsold, and how estimate aggressiveness changes them. This is directly useful for setting estimates and reserves.
- Correct use of market language: cataloguing terms, guarantees, freshness, premium vs hammer price.
- A range of likely prices and a plain-English explanation behind every valuation.
- A methodology note and a limitations section written like a research paper.
- A front end that looks at home in the art world: editorial typography, generous white space, images first.
- *Stretch goal:* pricing a guarantee as a put option, using the model's distribution of prices.

**Will not impress:**

- "R² = 0.95" from a random train/test split.
- Claims to predict the next breakout artist.
- Data of unknown origin, or data scraped in breach of a site's terms.
- Black-box numbers with no explanation.

---

## 7. Phases

Assumes about 8–10 hours a week. Every phase ends with three things:

1. Working code or data.
2. A short write-up in `docs/`.
3. A quiz in `learning/` (multiple choice and short response), which I grade with feedback.

| # | Phase | What we build | You'll be quizzed on | Est. time |
|---|---|---|---|---|
| 0 | Orientation | This document | Market structure, auction mechanics, project design | 1 week |
| 1 | Data sourcing and database | Source audit, legal check, schema, collection scripts, raw data store, Git repository | Data sources, relational design, scraping ethics, APIs | 3–4 weeks |
| 2 | Cleaning and feature engineering | Parsers (dimensions, medium, attribution, provenance), currency and inflation adjustment, entity resolution, point-in-time artist features | Data quality, leakage, encoding, normalisation, NLP basics | 3–4 weeks |
| 3 | Exploration and market index | Exploratory analysis, price distributions, hedonic and repeat-sales indices, segment comparisons | Distributions, log transforms, OLS, fixed effects, building an index | 2 weeks |
| 4 | Fair value model | Benchmarks → OLS → regularised regression → gradient boosting → hierarchical model → embeddings; intervals; SHAP | Bias–variance trade-off, regularisation, trees and boosting, cross-validation, intervals, interpretability | 3–4 weeks |
| 5 | Sell-through model | Logistic regression → boosting; calibration; selection correction; expected proceeds | Classification metrics, class imbalance, calibration, selection bias | 2–3 weeks |
| 6 | Valuation engine | Index forecasts with macro drivers, scenarios, Monte Carlo, discounting, IRR | Time series, discounting, risk premiums, simulation, scenario analysis | 2–3 weeks |
| 7 | Backend and serving | App database, FastAPI endpoints, precomputed valuations, "similar works" search | APIs, model serving, reproducibility, vector search | 1–2 weeks |
| 8 | Front end | Search; painting page (story, valuation, price drivers, price history, provenance timeline); side-by-side comparison; market dashboard | Designing for data, communicating uncertainty, front-end basics | 3–4 weeks |
| 9 | Validation and presentation | Backtest on a held-out year, model card, methodology note, demo video, pitch deck | Model risk, evaluation, explaining models to a non-technical audience | 1–2 weeks |

**Total: about 21–29 weeks (5–7 months) at 8–10 hours a week, or roughly half that at 20 hours a week.**

**Milestone:** after Phase 5, a simple Streamlit demo of the models. That gives you something to show at the halfway point, before the polished front end exists.

---

## 8. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Data access blocked by terms of use or paywalls | High | Audit sources in Phase 1 before writing any scraper; decide on a budget; combine public sources |
| Too few sales per artist | Medium | Focus on frequently traded artists; hierarchical shrinkage |
| Selection bias (unsold lots, winners being resold more often) | High, and easy to miss | Model unsold lots explicitly; compare hedonic and repeat-sales indices |
| Leakage making results look better than they are | High, and easy to miss | Point-in-time features; time-based splits; a final held-out year that stays untouched until Phase 9 |
| Overclaiming future value | Damages credibility | Scenarios, intervals, backtests, a limitations section |
| Image copyright in a public app | Medium | Public-domain images; thumbnails with links |
| Errors when matching records of the same painting | Medium | Fuzzy matching plus manually checked samples; report match quality |
| Scope creep | High | Fix the segment; finish each phase before expanding |

---

## 9. Decisions before Phase 1

1. **Segment.** Recommended: Modern & Contemporary paintings at the major houses, 2000 to today. Alternatives: Old Masters, a single movement (e.g. Impressionism), or a small group of artists.
2. **Data budget.** Free sources only, or one paid subscription (Artnet, Artprice or MutualArt) for a few months? Paid data greatly improves coverage but limits what we can publish.
3. **Your background.** How comfortable are you with Python, pandas, SQL, statistics and web front ends (HTML, CSS, JavaScript)? I'll pitch explanations to match.
4. **Time per week**, so we can calibrate the timeline.
5. **Public or private.** A public GitHub repository and live website, or a private project you demo in person? This changes which data and images we can use.

### 9.1 Decisions made (20 December 2026)

| Decision | Choice | Consequence |
|---|---|---|
| Segment | **Modern & Contemporary paintings** (Impressionist & Modern + Post-War & Contemporary) | Dense, liquid data. Old Masters and 19th-century European/Academic painting are planned extensions |
| Data plan (after the [source audit](01_data_source_audit.md)) | **Option C: two wings.** A *contemporary wing* (Lee et al. auction data, 1960–2015, dense from 1996, with bought-in lots from 2007) for fair value, estimate benchmarking and sold/unsold. A *historical wing* (Getty Sales Catalogs, Goupil, Knoedler; 1650–1970) for sold/unsold, the long-run inflation and interest-rate index, and public-domain images. ULAN, Wikidata, MoMA and the museum APIs link the two; FRED and the World Bank supply macro data | No free, legal, long-period auction dataset for Modern & Contemporary art exists. The schema is source-agnostic, so licensed or permitted data can plug in later. Permission requests go out in parallel |
| Modelling scope (the painting line, 21 December 2026) | **Core:** oil, acrylic, tempera or mixed media on canvas, panel or board. **Flagged:** works on paper, gouache, pastel, watercolour. **Excluded:** prints, photographs, sculpture, drawings and other objects. Everything stays in the database; the line is applied when model tables are built ([`category_scope.csv`](../src/fineart/db/seeds/category_scope.csv)) | Editioned works (prints, photographs) and sculpture are priced differently from unique paintings. Works on paper sell at a discount and behave differently, so they are flagged and tested later. Non-paintings still inform artist-level and market-level features |
| Data budget | **Free sources only**, run like a capstone | Phase 1 must show that enough free, legally usable price data exists. Its first task is a source audit |
| Working style | Claude writes the code; the user reviews it and takes a quiz at the end of each phase | Code must be readable and well commented, with the reasoning explained in the phase write-ups |
| Pace | Open-ended, as time allows | The phase estimates in Section 7 are effort, not calendar dates |
| Visibility | **Public GitHub repository**, committed as we go | No raw scraped data, paid data or copyrighted images in the repository. We commit code, documentation, small samples where licences allow, and scripts to rebuild the data |

---

## 10. Recommended tech stack

| Layer | Choice | Why |
|---|---|---|
| Language and environment | Python 3.13, uv, Git and GitHub | Standard and reproducible |
| Data collection | httpx, BeautifulSoup or selectolax, Playwright (only where permitted) | Handles both static and JavaScript-heavy pages |
| Storage and analysis | DuckDB for analysis, then PostgreSQL + pgvector for the app | DuckDB is a single file with fast SQL; Postgres handles serving and similarity search |
| Data wrangling | pandas or polars | Standard tools |
| Classical models | statsmodels (OLS, fixed effects, Heckman, time series), scikit-learn | Interpretable baselines |
| Boosting | LightGBM, CatBoost | CatBoost handles categories with many values, like artist names, well |
| Uncertainty and explanation | MAPIE (conformal prediction), quantile regression, SHAP | Ranges and explanations |
| Embeddings | open_clip (images), sentence-transformers (text) | Visual and text features |
| Experiment tracking | MLflow | Logs every model run; looks good in a portfolio |
| Backend | FastAPI | Fast, typed Python APIs |
| Front end | Next.js, Tailwind, Framer Motion; charts in Recharts or D3 | An editorial, gallery-like look |
| Deployment | Vercel (front end), Render or Fly.io (API), Supabase (Postgres) | Free tiers available |

---

## 11. Further reading

**Papers** (start with the first two):

- Ashenfelter & Graddy (2003), "Auctions and the Price of Art," *Journal of Economic Literature*. The best overview of the economics.
- Aubry, Kräussl, Manso & Spaenjers (2023), "Biased Auctioneers," *Journal of Finance*. The closest academic match to this project.
- Beggs & Graddy (2009), "Anchoring Effects: Evidence from Art Auctions," *American Economic Review*.
- Mei & Moses (2002), "Art as an Investment and the Underperformance of Masterpieces," *American Economic Review*.
- Mei & Moses (2005), "Vested Interest and Biased Price Estimates: Evidence from an Auction Market," *Journal of Finance*.
- Renneboog & Spaenjers (2013), "Buying Beauty: On Prices and Returns in the Art Market," *Management Science*.
- Korteweg, Kräussl & Verwijmeren (2016), "Does It Pay to Invest in Art? A Selection-Corrected Returns Perspective," *Review of Financial Studies*.
- Goetzmann, Renneboog & Spaenjers (2011), "Art and Money," *American Economic Review* (Papers & Proceedings).
- Li, Ma & Renneboog (2024), "In Art We Trust," *Management Science*. How provenance (ownership history, exhibitions, literature, certification) changes the probability of a sale, the price and later returns.
- Heckman (1979), "Sample Selection Bias as a Specification Error," *Econometrica*. The foundation for Phase 5.

**Books:**

- Don Thompson, *The $12 Million Stuffed Shark*: a readable inside view of the contemporary art market.
- David Galenson, *Old Masters and Young Geniuses*: why artists peak at different ages.

**Market reports:**

- Art Basel & UBS Global Art Market Report (annual, free).
- Christie's and Sotheby's annual results announcements.

**Sources for the figures in this document:**

- [Art Basel: The Art Basel and UBS Global Art Market Report 2026](https://www.artbasel.com/stories/the-art-basel-and-ubs-global-art-market-report-2026)
- [Artlyst: Art Basel UBS Global Art Market 2026 reports $59.6 billion recovery](https://artlyst.com/art-basel-ubs-global-art-market-2026-reports-59-6-billion-recovery/)
- [The Art Newspaper: Christie's and Sotheby's end 2025 with increased sales](https://www.theartnewspaper.com/2025/12/17/christies-and-sothebys-end-2025-with-increased-sales-thanks-to-luxury-goods-trophy-lots-and-private-deals)
- [The Art Newspaper: Christie's projects $8.5bn in global sales for 2026](https://theartnewspaper.com/2026/12/11/christies-projects-85bn-in-global-sales-for-2026-its-highest-result-ever)
- [Ocula: Christie's reports record $8.5 billion in global sales for 2026](https://ocula.com/magazine/art-news/christies-global-sales-results-2026-record/)
- [The Art Newspaper: Sotheby's posts best-ever sales total of $9.7bn for 2026](https://www.theartnewspaper.com/2026/12/17/sothebys-posts-best-ever-sales-total-of-97bn-for-2026)
- [Christie's: Buyer's premium and financial information](https://www.christies.com.cn/buying-services/buying-guide/financial-information)
