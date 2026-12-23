# Phase 2 Quiz: Cleaning and Feature Engineering

Based on:

- [docs/04_cleaning_and_features.md](../docs/04_cleaning_and_features.md): every cleaning decision, with its evidence
- [notebooks/02_meet_the_training_data.ipynb](../notebooks/02_meet_the_training_data.ipynb): the training tables, hands on

**Phase 2 in one paragraph.** We turned raw records into tables a model can learn from. Auction prices became hammer prices in 2025 dollars, sizes became centimetres, and paintings that sold more than once were linked. Each lot got its artist's track record as it stood 30 days before the sale. Along the way we found that our Lee "paintings" were really prints, that some sales never recorded their failures, and that the authors' ready-made features contained the answer. The result is three training tables, split by date.

**How to take it**

- **Part A:** answer from memory first. A calculator is fine.
- **Part B:** you may reread the docs and rerun the notebook, but write in your own words.
- Reply in chat (e.g. `1-C, 2-A, ...`, then the short responses). I'll grade and add feedback at the bottom of this file.
- If you're guessing, say so. It doesn't cost points, and it tells me what to go over.

**Scoring:** Part A is worth 1 point per question (10). Part B is worth 3 points per question (12). Total: 22.

---

## Part A: Multiple choice (pick one)

**1.** A painting is estimated at $60,000–80,000. It sells for $92,500 *including* the buyer's premium: 25% of the hammer up to $50,000, and 20% of anything above. What was the hammer price, and where does it fall against the estimate?

- A. $92,500, above the high estimate
- B. $75,000, within the estimate
- C. $74,000, within the estimate
- D. $69,375, within the estimate

**2.** You find a premium schedule online for an auction house. You use it to turn 200 premium-inclusive prices back into hammer prices, and 24% of the results are round numbers. What should you conclude?

- A. The schedule is right, because 24% is close to the 25% premium
- B. The schedule is right for the 24% and the other lots are typing errors
- C. Nothing, because hammer prices are not expected to be round
- D. The schedule is probably wrong, because about that many would be round anyway

**3.** In Phase 1 we checked our labels for Lee's genre codes against the authors' own columns and found zero disagreements. The labels were still wrong. Which check could have caught it?

- A. Comparing all 114,283 rows with the authors' columns instead of a sample
- B. Asking a second person to repeat the same comparison
- C. Looking up a few famous paintings and seeing which code they carry
- D. Confirming that every row has a genre code

**4.** A painting's hammer price was $100,000 in 1990 and $180,000 in 2010. Consumer prices rose 67% in between. What was the real gain over the 20 years, before fees?

- A. About 8% in total
- B. About 13% in total
- C. About 80% in total
- D. About 8% a year

**5.** We link two lots as the same painting using provenance, artist, title, year and size. Why do we never use how close the two *prices* are?

- A. Prices are in different currencies, so they can't be compared
- B. Prices are missing for most lots before 2007
- C. Favouring similar prices would hide big gains and losses, which are what we want to measure
- D. Provenance always gives the right answer, so nothing else is needed

**6.** Each artist's track record stops 30 days before the sale. Why not the day before?

- A. Sale dates in the data can be wrong by up to a month
- B. Rival houses often sell in the same week, too late for a valuation to use those results
- C. Thirty days gives a more accurate model than one day
- D. It guarantees at least five earlier prices for every artist

**7.** Model B leaves out lots that have no estimate. Why?

- A. Lots without estimates are always the most valuable ones
- B. An estimate is needed to convert the price into 2025 dollars
- C. A lot without an estimate can't be matched to its artist
- D. An unsold lot is only in our data if it had an estimate, so "no estimate" would always mean "sold"

**8.** A colleague shuffles every lot from 1960 to 2015, tests on a random 20%, and gets a better score than our 2013 validation score. What is the likeliest reason?

- A. Their model has seen other lots from the same sales, and later ones, for almost every lot it is tested on
- B. A random 20% is a bigger sample, and bigger samples always score better
- C. Shuffling removes the effect of inflation
- D. 2013 was an unusual year with no usable prices

**9.** Knoedler sold *Young Girl with a Flute* as a Vermeer in 1923. The National Gallery of Art now thinks a studio associate more likely painted it. Which attribution should a model use to explain the 1923 price?

- A. Today's, because it is more accurate
- B. Neither, because the painting should be removed
- C. An average of the two
- D. The dealer's at the time, because that is what the buyer paid for

**10.** On 2013 sales, the house's estimate had a "typical miss" of ×1.30. If the middle of the estimate is $100,000, what does that tell you?

- A. The hammer price will be $130,000
- B. About half of such lots hammer between roughly $77,000 and $130,000
- C. Every such lot hammers between $70,000 and $130,000
- D. The house's estimates are 30% too low on average

---

## Part B: Short response (3–6 sentences each)

Each answer earns one point for each of these:

1. **Claim:** the answer, stated first.
2. **Why:** the mechanism. What causes what?
3. **Our data:** a number, a name or an example from this project.

**A 3-out-of-3 answer looks like this.** *Question: How do we know Goupil measured in centimetres?*

> *(Claim)* Goupil's sizes are in centimetres, not inches. *(Why)* An inch ruler is divided into eighths and sixteenths, so a clerk using one writes fractions like 3/8. Goupil's clerks almost never did. *(Our data)* Only 2 of about 3,400 fractions are eighths or sixteenths. And 58 artists have ten or more sized paintings in both dealers' books: once Goupil is read as centimetres and Knoedler as inches, their paintings come out about the same size (a ratio of 0.94).

**11. The year Christie's never failed.** In 2008 our data shows 8 unsold lots out of 1,375 at Christie's. Suppose we had left those sales in Model B's training data. What would the model have learned? Why might its score still have looked good? What would go wrong when someone used it on a Christie's lot today?

**12. "Art returns 4.7% above inflation."** That is the median yearly gain on our painting resales, hammer price to hammer price. A collector wants to invest on the strength of it. Give two reasons their own return would probably be lower. Then work out one case: a $100,000 hammer price plus a 25% buyer's premium, held for ten years while the hammer price grows 4.7% a year in real terms, then sold with a 10% seller's commission. Roughly what does the collector make over the ten years, in total or per year?

**13. Burned.** Paintings that failed to sell last time sold 60% of the time when they came back, against 71% for paintings that sold last time. Give one explanation in which the failure itself *causes* the lower rate, and one in which it doesn't. What could you compare in our data to help tell them apart?

**14. Spot the leak.** Someone proposes three new features for Model A, to value a lot sold on 14 May 2012. For each one, say whether it is safe, and how you'd fix it if not:

- (a) the artist's average hammer price in 2012
- (b) the number of museum shows listed on the artist's Wikipedia page today
- (c) whether the lot is in an evening sale

**15. Reflection (ungraded).** We corrected three of our own mistakes in this phase: the genre codes, a Richter catalogue number, and the failures that were never recorded. Which surprised you most? What check would you still like to see added?

---

## Grading and feedback

*To be added after you answer.*
