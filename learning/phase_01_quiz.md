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

*To be added after you answer.*
