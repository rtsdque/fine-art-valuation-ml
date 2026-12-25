# Phase 1 Quiz: Data Sourcing and Database Design

Based on:

- [docs/01_data_source_audit.md](../docs/01_data_source_audit.md): which data we can legally use, and why
- [docs/02_data_profile.md](../docs/02_data_profile.md): what the data turned out to contain
- [docs/03_database_design.md](../docs/03_database_design.md): how it's stored, and what the build discovered

**Phase 1 in one paragraph.** No free, legal, long-run auction dataset exists for Modern & Contemporary art, so we built two wings. The contemporary wing is Lee et al.'s auction lots (CC BY 4.0, 1960–2015). The historical wing is the Getty's Goupil and Knoedler dealer ledgers (CC0, 1846–1970). Profiling found bought-in lots from 2007 onward, which gives the sold/unsold model a modern training set. Building the database turned up a column whose name lies (`sales_id`), a currency exported as `4`, and a way to link artists across Getty databases without fuzzy matching. The result is a tested DuckDB database: 198,291 events, every row traceable to its source line.

**How to take it**

- **Part A:** answer from memory first.
- **Part B:** you may reread the docs, but write in your own words.
- Reply in chat (e.g. `1-C, 2-A, ...`, then the short responses). I'll grade and add feedback at the bottom of this file.

**Scoring:** Part A is worth 1 point per question (10). Part B is worth 0–3 points per question (12): one point for the concept, one for the reasoning, and one for using specifics from our data. Total: 22.

---

## Part A: Multiple choice (pick one)

**1.** We use the Lee et al. data (CC BY 4.0) and the Getty's Goupil data (CC0). Which statement is correct?

- A. Both licences forbid commercial use, so the project must stay non-commercial
- B. CC BY requires crediting the authors and saying what we changed; CC0 asks for nothing, though crediting the Getty is still good practice
- C. CC0 means the Getty keeps its copyright but waives the need for attribution
- D. CC BY lets us use the data but not share anything derived from it

**2.** The downloader records a SHA-256 hash for every file, and refuses to overwrite a file whose hash has changed. What is this mainly protecting against?

- A. Someone intercepting the data during the download
- B. Wasting disk space on repeat downloads
- C. Files too large to load into memory
- D. The source quietly changing a file, so a model can no longer be reproduced from the data it was trained on

**3.** In the Lee data, 0.1% of lots before 2007 have no price, against about 30% from 2008. What is the most likely explanation?

- A. The source began recording bought-in lots around 2007; before that, unsold lots simply weren't recorded
- B. The 2008 financial crisis pushed buy-ins from almost zero to 30%
- C. Auction houses stopped publishing prices after 2007
- D. Living artists' work became much harder to sell after 2007

**4.** You train a sold/unsold classifier on all Lee lots from 1990–2015, with sale year as a feature. The test AUC is 0.95. What should you suspect first?

- A. Nothing: the model is excellent and ready to score 2026 sales
- B. AUC is the wrong metric for a yes/no outcome
- C. The model has learned "before 2007 means sold", an artefact of how the data was recorded, so train on 2008 onward
- D. Sale year should have been log-transformed

**5.** Knoedler marks 30% of its stock records "Unsold". Why can't we add them to the sold/unsold model as bought-in lots?

- A. Knoedler's prices are in dollars, while the Lee data uses several currencies
- B. A dealer's "unsold" means the work never left stock, possibly for years. A buy-in is one failed offering, at a reserve, on one day. They are different events
- C. The records are too old to matter
- D. The Getty's licence forbids combining its data with other sources

**6.** Which analysis becomes impossible if each sale is stored as an independent row, with no shared artwork ID?

- A. Average price by artist
- B. Share of lots sold, by auction house
- C. Price per square inch, by medium
- D. A repeat-sales index, which compares the same object's price at two dates

**7.** A lot's estimate is $800,000–1,200,000. The data records a price of $1,270,000 with `Ham_Prem = Premium`, under a flat 27% buyer's premium. Compared like for like, where did the hammer fall?

- A. Above the high estimate
- B. Below the low estimate
- C. Within the estimate
- D. It can't be compared, because estimates already include the premium

**8.** Knoedler's ledgers write "Corot", "J.B.C. Corot" and the Getty's standard "COROT, JEAN BAPTISTE CAMILLE". Why does the database identify artists by ULAN ID wherever it can?

- A. One stable ID per person keeps an artist's history together across spellings and sources, and keeps different people with similar names apart
- B. ULAN IDs are shorter, which saves disk space
- C. A ULAN ID encodes the artist's nationality and dates
- D. DuckDB can't index text columns

**9.** The Lee column `sales_id` turned out to identify artists, not sales. Had we used it as the sale identifier, which of these would have been wrong?

- A. The lot's price in US dollars
- B. The artist's nationality
- C. The work's height and width
- D. "Share of lots sold in the same sale", which would have been computed across one artist's whole career instead of one auction

**10.** In Model B's training set, 27.9% of lots were bought in. A lazy model predicts "sold" for every lot. What are its accuracy and its recall on bought-in lots?

- A. 27.9% accuracy, 100% recall
- B. 72.1% accuracy, 0% recall
- C. 72.1% accuracy, 72.1% recall
- D. 50% accuracy, 0% recall

---

## Part B: Short response (3–6 sentences each)

**11. A missing price.** 21,486 Lee lots record their price as `.` but still have an estimate. We've treated them as bought in. Give two *other* explanations for a missing price, and describe one check you could run on the data to tell them apart from a genuine buy-in.

**12. Training on winners.** Model A (fair value) learns only from sold paintings. Using what you now know about bought-in lots, explain how this biases its estimates, and for which kinds of works the bias is largest. How can Model B help correct it?

**13. A feature that can't see the future.** Design one feature for the `artist_snapshot` table, for example "the artist's median price over the previous five years". Explain exactly how you'd compute it for a lot sold on 14 May 2012 without leaking information. Say what you'd do about other lots by the same artist in the same sale.

**14. Dealer prices in an index.** Knoedler sold Vermeer's *La Peseuse de perles* for $145,000 in 1911. Give two reasons a dealer's sale price can't be treated like an auction price in a long-run price index. Then say how the database keeps the two apart.

**15. Reflection (ungraded).** Of the four things the build discovered (Section 4 of the database design doc), which surprised you most? What does it suggest about trusting a dataset you didn't collect?

---

## Grading and feedback

*Graded 21 December 2026.*

### Score: 13.5 / 22

| Part | Score | Phase 0 |
|---|---|---|
| A: Multiple choice | **9 / 10** | 8 / 10 |
| B: Short response | **4.5 / 12** | 5 / 12 |

Part A is strong and improving. You got Q10 right on a concept you missed in Phase 0, and the data-handling questions (3, 4, 5, 6, 9) were all correct. Part B has the same pattern as last time. Each answer reaches toward the right idea, then stops before explaining *why* and before using our data. That's a writing habit as much as a knowledge gap, so this feedback ends with a template for fixing it (see "How to write a 3-point short answer").

---

### Part A

| Q | You | Correct | |
|---|---|---|---|
| 1 | B | B | ✓ (guessed) |
| 2 | D | D | ✓ |
| 3 | A | A | ✓ |
| 4 | C | C | ✓ |
| 5 | B | B | ✓ |
| 6 | D | D | ✓ |
| 7 | A | **C** | ✗ |
| 8 | A | A | ✓ |
| 9 | D | D | ✓ |
| 10 | B | B | ✓ (guessed) |

**Q7: estimates speak hammer, headlines speak premium.** This is the third time this idea has come up, so here's a rule to keep. **Before comparing any price with an estimate, take the premium off.**

| | Amount |
|---|---|
| Price recorded (with premium) | $1,270,000 |
| Hammer = 1,270,000 ÷ 1.27 | **$1,000,000** |
| Estimate | $800,000–1,200,000 |

$1,000,000 sits inside the estimate. Answer A compares the premium price ($1.27m) with a hammer-basis estimate ($1.2m): apples to apples-plus-27%. The art press makes this mistake all the time ("sold above estimate!"). In our data, 45% of Lee prices include the premium (41,360 of 92,797), which is why Phase 2 converts every price to one basis.

**Q1 (guessed, right): reading a Creative Commons licence.** The letters after "CC" are the conditions:

- **BY**: credit the creator *by name* and say what you changed. Lee et al. is CC BY, so `DATA_SOURCES.md` credits them and lists our changes.
- **NC**: non-commercial use only. **ND**: no derivatives, so you can't share an adapted version.
- **CC0**: zero conditions. The Getty waived every right; we credit it anyway because it's good practice.

That's why PandorLabs' Hugging Face data was out: it's CC BY-NC-**ND**, and a cleaned, feature-engineered copy is a derivative.

**Q10 (guessed, right): the lazy classifier.** Out of 100 lots, 72.1 sold and 27.9 were bought in. A model that always says "sold" is right 72.1 times, so **accuracy is 72.1%**. It catches **0 of the 27.9 buy-ins**, so its **recall on bought-in lots is 0%**. Recall asks: *of the cases that really were X, what share did the model find?* High accuracy with zero recall on the class you care about is the classic trap, and it's why Model B will be judged on recall, precision and PR-AUC for the bought-in class.

---

### Part B

**Q11: A missing price (1 / 3)**

*What you got right:* a **post-sale private deal**. The lot fails in the room, and the house brokers a sale afterwards; the price is often not published. That's a real and common explanation.

*What was missing:* a second explanation, and a concrete check. Other explanations:

- **Withdrawn before the sale.** The lot was catalogued with an estimate, then pulled (for example, a consignor's change of mind or a title dispute).
- **A recording gap.** It sold, but the source didn't capture the price for some houses or years.

Checks you could run on *our* data:

1. **When does missingness appear?** It jumps from 0.1% to 30% in 2007–08. Real buy-ins don't switch on overnight; a change in recording policy does. (This is how we concluded buy-ins were only recorded from 2007.)
2. **Does it match known buy-in rates?** Unpriced shares from 2008 are 20.6% at Christie's, 23.8% at Sotheby's and 39% at smaller houses. That's what buy-in rates look like. Withdrawals would be rarer and wouldn't follow house quality like this.
3. **Does the work come back?** Bought-in works usually reappear at auction within a few years, often with a lower estimate. Once Phase 2 links repeat sales, we can test it.

*New vocabulary:* statisticians sort missing data three ways. *Missing completely at random* means unrelated to anything. *Missing at random* means explained by things we observe, like the sale year. *Missing not at random* means missing because of the value itself. A bought-in price is missing *because it would have been low*, which is the third kind, and that's exactly why Q12's bias exists.

**Q12: Training on winners (1.5 / 3)**

*What you got right:* Model A only sees winners, and Model B brings in information about the losers. That's the core idea.

*What was missing:* the direction of the bias, where it's worst, and how Model B corrects it.

- **Direction: upward.** A lot sells only if someone bids at least the reserve (set at or below the low estimate). Bought-in lots are the ones nobody valued that highly. Drop them, and the training data keeps only the high side of each segment. Model A then overstates what a typical work would fetch.
- **Where it's worst:** wherever buy-ins are common. That means smaller houses (39% unsold from 2008, against 21% at Christie's), weak years (28.8% of Lee paintings in 2009, against 24.4% in 2011; *corrected in Phase 2, when we found Lee's genre codes were mislabelled*), aggressive estimates, and thinly traded artists. For a blue-chip evening-sale lot, the bias is small.
- **How Model B helps:**
  - **Expected proceeds:** P(sells) × expected price if it sells. That's what a consignor should actually expect.
  - **Heckman correction:** Model B's probability becomes an extra input to Model A, correcting its average for the missing losers (Phase 5).

*Finance analogy:* **survivorship bias.** Fund databases drop funds that closed, which were usually the losers, so average fund returns look better than investors really got. Model A trained on sold lots is a fund database with the dead funds deleted.

**Q13: A feature that can't see the future (1.5 / 3)**

*What you got right:* the cut-off. Only use sales up to the lot's date. That's the point-in-time idea, and it's progress from Phase 0.

*What was missing:* precision. "Up to that exact date" leaks if it includes the date itself. A precise version:

1. **Window:** sold lots by the same artist dated **14 May 2007 to 13 May 2012**: *strictly before* the sale date.
2. **Exclude the whole sale**, even lots that sold earlier that evening. We're valuing the work when its estimate is set, weeks before the auction, and none of those prices existed then.
3. **Put prices on one basis** first: hammer, US dollars, 2012 prices. Otherwise the median mixes fees, currencies and inflation.
4. **Handle thin data:** with fewer than about 3 prior sales the median is noise. Store `n_prior_sales` alongside it and leave the median blank, so the model learns how much to trust it.
5. **Test it:** for random lots, assert that no input sale is dated on or after the lot's date.

*Finance analogy:* **look-ahead bias** in a backtest, like using today's revised earnings, or today's index membership, to make a 2012 trading decision. The `artist_snapshot` table in Phase 2 is how we make look-ahead structurally impossible. It also has to audit the Lee authors' own `prev_*` columns.

**Q14: Dealer prices in an index (0.5 / 3)**

*What you got right:* "other fees" points in the right direction, because a dealer's price contains the dealer's margin. Inflation, though, affects auction and dealer prices equally, so it doesn't distinguish them.

*Two real reasons:*

1. **It's a different kind of price.** A dealer price is negotiated privately and includes the dealer's markup. In Goupil's books, a work bought for 537 francs sold for 645. Prices could include a frame ("cadre compris"), a discount for a favoured client, or a co-owner's share. An auction price is a public, competitive result with a published fee on top.
2. **Different selection and timing.** The dealer decides what to buy and when to sell. 30% of Knoedler's records never sold at all, so their price is never observed. Holding periods run from weeks to decades. And Knoedler's New York clients (American collectors buying Old Masters, like whoever paid $145,000 for the Vermeer) may have paid more than European auction buyers would have.

*How the database keeps them apart:*

- **`channel`**: auction or dealer, on every source and event.
- **`price_basis`**: hammer, premium or dealer_price.
- **Separate outcome words**: a dealer's `unsold_in_stock` is never a `bought_in`.

In Model C we'll either build a separate index for each channel, or add a channel term to the regression, and never pair a dealer price with an auction price as a "repeat sale".

*Finance analogy:* a dealer price is an **over-the-counter quote** with the dealer's spread inside it; an auction is an **exchange print**. You wouldn't splice the two into one price series without adjusting for the spread.

**Q15: Reflection (ungraded).** Good choice. The general lesson cuts both ways: **check assumptions against the data before building on them.** Sometimes the data is better than you feared (the unsold lots). Sometimes it's worse than its labels claim (`sales_id`).

---

### How to write a 3-point short answer

Use three sentences, one for each point:

1. **Claim:** the concept, named. *"Training only on sold lots creates selection bias."*
2. **Why:** the mechanism. *"Lots sell only when a bid reaches the reserve, so the ones dropped are the low-value ones, and the model's estimates are pushed up."*
3. **Our data:** a specific number or example. *"It's worst where buy-ins are common: 39% of lots at smaller houses after 2008, against 21% at Christie's."*

That's Q12 at full marks in about 60 words. A finance analogy is a good fourth sentence.

*Optional practice (ungraded):* rewrite your Q13 answer in chat using the template. It's the leakage question, and it will come up again in Phase 2.

---

### Concepts to carry forward

- **Take the premium off before comparing with estimates** (Phase 2): estimates speak hammer, headlines speak premium.
- **Selection bias, or survivorship:** training on sold lots pushes estimates up; the fix connects Models A and B (Phase 5).
- **Point-in-time features, or look-ahead bias:** strictly-before windows, excluding the same sale (Phase 2, `artist_snapshot`).
- **The three kinds of missing data:** bought-in prices are missing *because of* their value (Phases 2 and 5).
- **Recall vs accuracy** for the minority class (Phase 5).
- **Dealer vs auction prices:** separate channels in the index (Phase 3).
