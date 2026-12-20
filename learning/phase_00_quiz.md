# Phase 0 Quiz: The Art Market and Project Design

Based on [docs/00_project_overview.md](../docs/00_project_overview.md).

**How to take it**

- **Part A:** try to answer from memory first. It checks what stuck, so don't look it up.
- **Part B:** you may reread the overview, but write the answers in your own words.
- Reply in chat with your answers (e.g. `1-C, 2-A, ...`, then the short responses). I'll grade them and add feedback to the bottom of this file.

**Scoring:** Part A is worth 1 point per question (10). Part B is worth 0–3 points per question (12): one point for the right concept, one for the reasoning, and one for using art-market specifics. Total: 22.

---

## Part A: Multiple choice (pick one)

**1.** A painting hammers at $1,000,000 at Christie's New York. Using the September 2025 premium schedule (27% on the first $1.5m), what price realized will Christie's report?

- A. $1,000,000
- B. $1,150,000
- C. $1,270,000
- D. $1,220,000

**2.** A lot is reported as "bought in." What happened?

- A. Bidding didn't reach the reserve, so the lot went unsold
- B. The auction house bought it for its own collection
- C. It was sold privately just before the auction
- D. A third-party guarantor won it at the guaranteed price

**3.** Why will we model log(price) rather than price?

- A. Logs make the model ignore outliers entirely, so record prices can't distort the fit
- B. Log prices are guaranteed to be normally distributed, which makes linear regression unbiased
- C. Logs remove the need for currency conversion, because exchange rates cancel out
- D. Prices span several orders of magnitude; on a log scale, errors become proportional, so a 20% miss counts the same at $20k and at $20m

**4.** A model trained on a random 80/20 split of 2000–2026 sales scores very well. When it's used on 2027 sales, its accuracy drops sharply. What's the most likely cause?

- A. The model had too few features to generalise beyond the training years
- B. The random split leaked future information: later sales, and repeat sales of the same painting, were in the training set
- C. Using log(price) inflates scores on the training data but not on new data
- D. Gradient boosting models cannot extrapolate, so they always fail on new years

**5.** Why do interest rates belong in the market index model (Model C) rather than as a feature in the per-painting fair value model (Model A)?

- A. Studies show interest rates have no measurable effect on art prices once you control for the artist
- B. Interest rates are only published monthly, too rarely to match lot-level data
- C. Every lot sold on a given day faces the same rate, so rates can't explain why one painting beat another, only how the whole market moves
- D. Adding rates to Model A would make SHAP explanations impossible to compute

**6.** In an Old Masters catalogue, which heading signals the *least* confidence that Rembrandt himself painted the work?

- A. Rembrandt van Rijn
- B. Attributed to Rembrandt
- C. Circle of Rembrandt
- D. After Rembrandt

**7.** In a dataset, 10% of lots went unsold. A classifier predicts "sold" for every lot. What is its accuracy, and what's the lesson?

- A. 90%: the score looks strong, but the model has learned nothing about which lots fail
- B. 10%: accuracy correctly shows the model is useless
- C. 50%: with two classes, a constant guess is a coin flip
- D. 100%: every lot it called "sold" is counted as correct

**8.** Why doesn't a literal company-style DCF work for a painting?

- A. Paintings have no comparable companies, so valuation multiples can't be computed
- B. A DCF needs a growth rate, and art cannot appreciate faster than inflation over the long run
- C. A painting produces no cash flows (owning it costs money), so its value rests on the future sale price net of costs, plus the owner's enjoyment
- D. Discount rates are only defined for securities traded on public exchanges

**9.** Repeat-sales art price indices tend to:

- A. Overstate returns, because the works that come back to auction are mostly the ones that rose in value
- B. Understate returns, because collectors keep their best works and sell only their disappointments
- C. Match true returns exactly, because comparing a painting with itself removes all bias
- D. Overstate returns, because the law requires them to be reported in nominal terms

**10.** A lot carries an irrevocable bid. What does this mean for the data we'll train on?

- A. Nothing: irrevocable bids are confidential, so they never appear in the data
- B. The price realized will always equal the bid amount, so the lot should be dropped from Model A
- C. It pushes the reserve above the high estimate, making the lot more likely to be bought in
- D. The lot is effectively pre-sold, so it records as "sold" almost regardless of demand. That inflates sell-through, and Model B must account for it

---

## Part B: Short response (3–6 sentences each)

**11. Estimates as a feature.** The auction house's low and high estimates are the strongest single predictor of price. Explain why a model that uses them might look impressive on paper but be less useful to a Christie's specialist. What do we gain by building both an estimate-free and an estimate-aware model?

**12. Reputation without leakage.** Name three measurable proxies for "artist reputation" that we could build from public data. Then explain how one of them could leak future information into a model predicting a 2015 sale, and how we'd prevent it.

**13. Comparing across centuries.** One Monet sold for £1,000 in 1899; another sold for $40m in 2025. List the adjustments needed before these prices can be compared. Then explain why, even after those adjustments, the ratio between them doesn't tell you how much "Monet's market" appreciated.

**14. Rates and art.** Describe two ways rising interest rates could push art prices down. Give one reason this effect is hard to measure with data.

**15. Reflection (ungraded).** Which market segment appeals to you most, and why? Is there a painting or artist you'd like to use as a running example throughout the project?

---

## Grading and feedback

*Graded 20 December 2026.*

### Score: 13 / 22

| Part | Score |
|---|---|
| A: Multiple choice | **8 / 10** |
| B: Short response | **5 / 12** |

8/10 from memory on questions written to have tempting wrong answers is a strong result. The Part B score is normal for Phase 0: those questions test ideas you'll build by hand in Phases 2–5 (leakage, quality adjustment, how macro factors reach prices). Each one comes back in a later quiz.

---

### Part A

| Q | You | Correct | |
|---|---|---|---|
| 1 | C | C | ✓ |
| 2 | A | A | ✓ |
| 3 | D | D | ✓ |
| 4 | B | B | ✓ |
| 5 | C | C | ✓ |
| 6 | D | D | ✓ |
| 7 | D | **A** | ✗ |
| 8 | C | C | ✓ |
| 9 | A | A | ✓ |
| 10 | A | **D** | ✗ |

**Q7: accuracy under class imbalance.** Lay it out as a *confusion matrix*: a table of what the model predicted against what actually happened.

| 100 lots | Predicted sold | Predicted unsold |
|---|---|---|
| **Actually sold (90)** | 90 ✓ | 0 |
| **Actually unsold (10)** | 10 ✗ | 0 |

Accuracy = correct ÷ total = 90 ÷ 100 = **90%**. The 10 unsold lots that it called "sold" are errors, so D's "100%" is wrong.

D is close to a real metric, though. The model's *recall for the sold class* is 100%: it found every lot that sold. Its *recall for the unsold class* is **0%**: it found none of the lots we actually care about, the ones that fail. That is the lesson. Accuracy hides the minority class, so in Phase 5 we report recall, precision and PR-AUC for the "unsold" class specifically.

**Q10: irrevocable bids are disclosed.** The *bidder's identity* is confidential. The *existence* of a guarantee or irrevocable bid is not: the catalogue marks the lot with a symbol, and the saleroom announces it. That's why A felt plausible. Because the guarantor has committed to buy, the lot is effectively pre-sold. It records as "sold" even if no one else bids, which inflates sell-through. The price often lands close to the guaranteed level, so these lots also behave differently in Model A. We'll capture this with a `guarantee_type` feature (none, house guarantee, third-party guarantee or irrevocable bid).

---

### Part B

**Q11: Estimates as a feature (1 / 3)**

*What you got right:* an estimate-free model gives an independent, fresh view and can draw on information the specialist may not have weighed. That is half of the answer.

*What was missing:* why the estimate-aware model is less useful *to a specialist*.

- **It echoes the specialist's own opinion.** The estimate already contains the specialist's judgment, so a model that leans on it mostly learns "price ≈ 1.1 × mid-estimate". It tells them what they already think.
- **It can't be used when help is most needed.** The hardest moment is *setting* the estimate, and at that point the estimate doesn't exist yet.
- **It inherits the estimate's biases.** Estimates can be set low on purpose to draw bidders in, or high to win a consignment from a seller. A model trained on them absorbs that.

*What building both gives us:* the estimate-free model is an independent second opinion that can be used before an estimate exists. The estimate-aware model is the most accurate forecast once the estimate is published. The **gap between the two** shows where specialists add information the data can't see (condition, quality, inside knowledge of the market) and where their estimates are systematically off. That is the core finding of "Biased Auctioneers."

*Correction:* auction estimates **don't include taxes or the buyer's premium.** They are set against the *hammer* price, while the *price realized* includes the premium. This matters in practice. A lot that hammers exactly at its $1m high estimate is reported at $1.27m (Q1), which looks like "27% above the high estimate" when it isn't. In Phase 2 we put every price on a hammer basis before comparing it with estimates.

*On your EBITDA analogy:* the instinct to strip out an item to see the core value is a good one. A closer finance analogy is this. An estimate-aware model is like an analyst forecast built on the company's *own guidance*. It's accurate in the short run, but it can never tell you whether the guidance itself is too optimistic. An estimate-free model is an independent price target.

**Q12: Reputation without leakage (1 / 3)**

*Your proxies* (sell-through rate, supply and repeat sellers) are real and useful features. But they measure *market activity* (how liquid the artist's market is) more than *reputation* (how the art world rates the artist). Stronger reputation proxies from free data:

- **Museum holdings:** number of works in major museum collections (open museum APIs).
- **Institutional exhibitions:** retrospectives, Venice Biennale, documenta (Wikidata).
- **Attention:** Wikipedia pageviews, number of language editions of the artist's article.
- **Auction track record:** number of evening-sale appearances, highest price achieved so far.
- **Scholarship:** whether a catalogue raisonné exists, how many publications there are.

*Leakage.* Your sentence ("the model believes a sale must also occur in 2015") describes a different issue. Here's the real trap. Suppose we compute an artist's sell-through rate or median price over **2000–2026** and attach it to a **2015** sale. That number includes 2016–2026 results, so if the artist's market boomed after 2015, the model already "knows" about the boom. It even includes the outcome of the 2015 sale itself, which means part of the answer is fed in as a feature. A backtest looks brilliant, but live the model can't see the future, and its performance collapses. Pageviews have the same problem: today's pageviews reflect fame the artist gained *after* the sale.

*Prevention:* **point-in-time ("as-of") features.**

1. Compute every artist feature as of the day before the sale, using only sales strictly earlier than it.
2. Exclude the lot itself.
3. Store the results as dated snapshots (the `artist_snapshot` table in the overview).
4. Validate only on later years.

You'll build this in Phase 2. It's one of the most important skills in applied ML.

**Q13: Comparing across centuries (1.5 / 3)**

*What you got right:* currency and inflation adjustments, and the instinct that something about "the market" still differs. Here are the full adjustment list and a worked example.

1. **Currency:** £1,000 × about $4.87 per pound (the gold-standard rate in 1899) ≈ $4,870.
2. **Inflation:** US prices rose roughly 35–40× from 1899 to 2025, so ≈ $170k–$195k in 2025 dollars.
3. **Premium basis:** the 1899 price had no buyer's premium (Christie's and Sotheby's introduced it in London in 1975), while the 2025 price includes about 22–27%. Put both on a hammer basis.
4. **Venue:** an 1899 sale might have been a dealer sale in Paris; the 2025 one a New York evening sale. These are different markets.

Even after all four, $40m ÷ ~$180k ≈ 220× is **not** "how much Monet's market appreciated". The main reason is that **they're different paintings.** One might be a small sketch and the other a major *Water Lilies* canvas. Comparing them mixes up *quality* differences with *market* growth. There are two fixes, and you'll build both in Phase 3:

- **Repeat sales:** compare the *same* painting with itself across time.
- **Hedonic regression:** control for size, date, subject and so on, so that the time effect is measured "holding the painting constant".

Also: Monet was alive in 1899 (he died in 1926), so that sale was close to the primary market, at a very different stage of his reputation.

*Subtle point for later:* "convert at the 1899 rate, then adjust with US inflation" and "adjust with UK inflation, then convert at today's rate" give *different answers*, because the real exchange rate has moved since 1899. Neither is wrong. What matters is choosing one convention and applying it everywhere. Ours is the first.

**Q14: Rates and art (1.5 / 3)**

*What you got right:* the **opportunity-cost channel**, explained well. Higher rates on bonds and savings make a low-return, illiquid asset less attractive. In Model D terms, the discount rate *r* rises and PV falls. Linking this to art's low real return was a good use of the overview. Note that bonds and savings accounts are the same channel, though, not two.

*Second channels you could have named:*

- **The wealth effect:** higher rates push down the prices of stocks, real estate and private companies. Top-end wealth shrinks, so fewer people bid on $10m+ lots.
- **The credit channel:** dealers finance their inventory with borrowed money, collectors borrow against their art, and auction houses finance guarantees. Higher rates make carrying art more expensive and push some owners to sell.

*Why it's hard to measure:* lack of research is part of it, but the deeper statistical problems are:

- **Few observations:** there have been only a handful of rate cycles since 1970, so the sample is tiny.
- **Confounding:** rates rise when the economy is running hot, which *also* lifts art demand. The two effects are tangled together.
- **The market adjusts through volume before price.** In a downturn, owners hold back their best works and more lots are bought in. The prices of *sold* lots can look stable while the market is actually weakening. This is selection bias again, and the reason Model B matters.

Real example: the Fed raised rates from 2022, and the art market fell in 2023 and 2024. But China's slowdown, geopolitics and post-2021 exhaustion happened at the same time, so the data alone can't tell you how much was rates.

**Q15: Reflection**

Vermeer is a perfect illustration of why Old Masters is the hard segment. There are only about 35 known paintings, almost all in museums, and the last one sold at auction in 2004. A model can't learn "Vermeer" from auction data. Valuing a work like that takes comparables and scholarship, not regression.

Cabanel is a great case study for later. He was a 19th-century French Academic painter whose reputation collapsed under modernism and then partly recovered from the 1970s and 80s (the Musée d'Orsay, which opened in 1986, helped). That is *taste changing over time*, which is exactly what a point-in-time reputation feature has to capture. 19th-century European and Academic painting would make an excellent first extension once the Modern & Contemporary foundation is built.

Your reasoning on the segment is right: start where the data is dense and reliable, prove the method, then extend it.

---

### Concepts to carry forward

- **The confusion matrix**, and per-class recall vs overall accuracy (Phase 5)
- **Guarantees and irrevocable bids** are disclosed, and they shape both sell-through and price (Phases 2, 5)
- **Estimates are on a hammer basis**: normalise before comparing (Phase 2)
- **Point-in-time features** to prevent leakage (Phase 2)
- **Quality adjustment** via repeat sales and hedonic regression (Phase 3)
- **The channels from rates to art prices**, and confounding (Phase 6)
