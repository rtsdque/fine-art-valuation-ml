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

*Graded 24 December 2026.*

### Score: 8.5 / 22

| Part | Phase 0 | Phase 1 | Phase 2 |
|---|---|---|---|
| A: Multiple choice | 8 / 10 | 9 / 10 | **7 / 10** |
| B: Short response | 5 / 12 | 4.5 / 12 | **1.5 / 12** |

**What went well.** Question 1 was about taking the premium off before comparing a price with its estimate. You had missed that idea in both earlier quizzes. This time it had two tiers, and you got it. You also got questions 6, 8 and 9 right, and all three are about not using information from the future. That's the hardest idea in this phase.

**What didn't.** Part B. Some of that is on the quiz: each question asked for three or four things at once, after a phase with six technical steps. So the format changes: from Phase 3 on, it's five small puzzles, one at a time.

---

### Part A

| Q | You | Correct | |
|---|---|---|---|
| 1 | B | B | ✓ |
| 2 | B | **D** | ✗ |
| 3 | C | C | ✓ |
| 4 | D | **A** | ✗ |
| 5 | C | C | ✓ |
| 6 | B | B | ✓ |
| 7 | D | D | ✓ |
| 8 | A | A | ✓ |
| 9 | D | D | ✓ |
| 10 | C | **B** | ✗ |

**Q2: what would you see if it were wrong?** Auctioneers take bids in round steps, so about 94% of real hammer prices are round. Prices with the premium still in them are round about 23% of the time, by luck. Your schedule gave 24%. That's what a *wrong* schedule produces. Before trusting a result, ask what pure luck would have given.

**Q4: you found the 8%, but it's the total.** $180,000 ÷ 1.67 = about $107,800 in 1990 money. That's a gain of 8% over the whole 20 years, or roughly **0.4% a year**. The price rose 80%, and inflation ate nearly all of it. (Answer B, 80% − 67% = 13%, is the common slip: growth rates divide, they don't subtract.)

**Q10: "typical" means half, not all.** Half the hammer prices land within a factor of 1.30 of the estimate, and half miss by more. The range runs from $100,000 ÷ 1.30 = $77,000 to $100,000 × 1.30 = $130,000. It isn't $70,000, because we divide rather than subtract.

---

### Part B

None of these needs machine learning. Each is a common-sense question about evidence, and each has a finance twin.

**Q11: The year Christie's never failed (0.5 / 3)**

*What you got right:* the crisis year, and that the record makes lots look sold.

*The full answer:*

- *(Claim)* The model would learn "Christie's in 2008 means sold".
- *(Why)* Failures did happen. The source just didn't write them down. The score still looks good because the test data has the same hole: a model that always says "sold" is right on 99.4% of those lots.
- *(Our data)* A year later, once failures were recorded, 20% of Christie's lots went unsold. So the model would tell today's seller that a sale is nearly certain, when about one lot in five fails.

*Finance twin:* a loan book where nobody recorded the defaults in 2008. A credit model trained on it would say that lending in a crisis is safe.

**Q12: "Art returns 4.7% above inflation" (1 / 3)**

*What you got right:* fees and insurance. **Both are correct reasons**, so there was no need to apologise for this one. A third is survivorship: people tend to resell what has gone up.

*What was missing:* how much the fees matter. In today's money:

| Step | Amount |
|---|---:|
| Hammer price when bought | $100,000 |
| Paid, with the 25% premium | **$125,000** |
| Hammer after 10 years at 4.7% a year | $158,300 |
| Received, after the 10% commission | **$142,500** |
| Gain over ten years | $17,500, or **14%** |
| Gain per year | **about 1.3%** |

The market made 4.7% a year. The collector made 1.3%, before insurance and storage. At these fees it takes about **seven years just to break even**.

*Finance twin:* a fund's return before and after fees, with a 25% charge to get in.

**Q13: Burned (0 / 3)**

This one is hard, and professionals argue about it.

- *The failure causes it:* the trade remembers. Buyers see that nobody wanted it last time and stay away.
- *It doesn't:* the painting was weaker, or its owner greedier, all along. That caused both failures.
- *What to compare:* paintings that are alike in everything except the failure.

We tried it, and the answer surprised us:

| Where it came back | Failed last time | Sold last time |
|---|---:|---:|
| Christie's, Sotheby's, Phillips | 73% sold | 74% sold |
| Smaller houses | 49% sold | 61% sold |

At the big three there is almost no difference. But more than half of the failed paintings come back at *smaller* houses, against a fifth of the others, and everything sells less often there. Comparing similar houses, sale types and estimates shrinks the gap from about 11 points to 6 or 7. So "burned" is at least partly about where the painting ends up. (Your own comparison, in the review below, went further and shrank it to about 3.)

*Finance twin:* companies that cut their dividend do badly afterwards. Did the cut hurt them, or were they already in trouble?

**Q14: Spot the leak (0 / 3)**

You already knew this one: it's the idea behind questions 6, 8 and 9. For each feature, ask one thing: **could I have known this number on 14 May 2012?**

- **(a) The artist's average price in 2012: leaks.** The year wasn't over, and the average contains this very sale. *Fix:* use the years before, stopping 30 days ahead. Take Gerhard Richter: 64 of his 87 paintings sold in 2012 came after mid-April.
- **(b) Museum shows on Wikipedia today: leaks.** It includes every show since 2012, and artists often get more shows *because* their prices rose. *Fix:* count only shows that had opened by April 2012.
- **(c) An evening sale: safe.** The catalogue says so weeks before. It also tells you the specialists rated the work highly, so treat it as an opinion, like the estimate.

*Finance twin:* a 2012 trading decision that uses the year's closing price.

**Q15: Reflection (ungraded).** That's the right lesson to take. The source did handle it badly, and so did we: our first check compared the authors' labels with themselves. "Who says so, and could the check have failed?" is worth asking of any dataset.

---

### Part B, reviewed together (ungraded)

*24 December 2026.* We went back over Part B in chat, one small puzzle at a time. The score above stays as it was, but the ideas landed:

- **Q11.** If 20% of Christie's lots really failed in 2008, a model that always says "sold" is right **80%** of the time, not the 99.4% our records suggest. ✓
- **Q12.** Buy at a $100,000 hammer price and resell the next day at the same price: you get **$90,000** back and lose **$35,000**. ✓
- **Q13.** You said to compare paintings by the same artist, of the same year, condition and size, with similar provenance. That's a matched comparison, and it's how a researcher would do it. We ran it on the real data, and the gap fell from **12 points to about 3**, small enough to be luck. It's now in the [write-up](../docs/04_cleaning_and_features.md) and section 7 of the notebook. ✓
- **Q14.** The first puzzle took some untangling: the price of the next painting *in the same sale* feels like the past, but it doesn't exist yet when you make the valuation. Then you got the harder one. For an April 2012 valuation, use the painting's 2006 price and never its 2014 one, and some people leave out the current day too. We go further and stop 30 days before the sale. ✓

From Phase 3 on, the end-of-phase quiz becomes five puzzles like these, one at a time.

---

### A second go (ungraded)

One idea each. One sentence is enough.

1. A database of companies lists no bankruptcies for 2008. What would a model trained on it believe?
2. Same painting and same fees as Q12, but sold after 3 years. Does the collector gain or lose?
3. A house is relisted at a lower price and still doesn't sell. Give one reason that is about the listing's history, and one that is about the house.
4. We want to use the number of Instagram followers an artist has today to value a 2012 sale. Safe, or a leak?

---

### Concepts to carry forward

- **Could I have known this at the time?** The one-question leak test (every phase).
- **What would luck give?** Compare any score with a baseline first (Phase 3).
- **Alike except for one thing:** the way to tell a cause from a coincidence (Phase 5).
- **Growth rates divide:** real gain = price ratio ÷ inflation ratio (Phase 4).
