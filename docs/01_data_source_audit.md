# Phase 1, Part 1: Data Source Audit

*Audit carried out 20 December 2026.*

**Constraints:**

- Free sources only.
- Public GitHub repository.
- Every source must be legally usable for an educational project whose code is published.

**Goal:** find enough legally usable data to build the four models in [00_project_overview.md](00_project_overview.md) for Modern & Contemporary paintings.

---

## 1. Verdict

1. **Collecting data from the auction houses' own websites is ruled out.** Sotheby's terms explicitly prohibit scraping. Christie's blocks automated tools at the server level. Bonhams prohibits reproducing its content. Phillips publishes no terms of use on its site. In 2016 Heritage Auctions sued Christie's over alleged scraping, which shows auction houses enforce these rules. Section 3 has the details.
2. **A strong open dataset exists for the core model.** Lee et al. (2024) is on figshare under **CC BY 4.0**. It holds 34,200 auction records for 590 living contemporary artists, from 1996 to 2012. It includes estimates, a hammer/premium flag, dimensions, medium, provenance, and detailed artist-reputation features.
3. **The Getty Provenance Index is public domain (CC0) and fills two gaps:**
   - Its **Sales Catalogs** record each lot's *outcome* (sold, bought in, passed, withdrawn) along with estimates. That is a genuine dataset for the sold/unsold classifier.
   - The **Goupil and Knoedler** dealer stock books (1846–1970) cover the Impressionist and Modern era with purchase and sale prices, which suits the long-run price index.
4. **Free APIs cover the enrichment data:** artist features (Wikidata, Wikipedia pageviews, museum collections) and macro data (FRED).
5. **There are three honest gaps.** No free dataset covers auction results after 2015 at scale. The modern auction data covers living artists only. The modern data appears to contain sold lots only. Section 5 sets out how we handle each.
   - *Update after profiling: the third gap turned out smaller than feared. The full transaction file includes bought-in lots from 2007 onward. See the [data profile](02_data_profile.md).*

**Decision (20 December 2026): Option C, two wings.** A contemporary wing (Lee et al.) and a historical wing (Getty), linked by ULAN and Wikidata. Three rounds of searching (Sections 3 and 7) found no free, legal, long-period auction dataset for Modern & Contemporary art.

**The framing for a presentation:** the pipeline is the product. It is trained and validated on open data, and an auction house's own records (with unsold lots, guarantees and recent sales) would plug straight in.

---

## 2. Sources we will use

### 2.1 Price data

| Source | Licence | Coverage | Size | Key fields | Role |
|---|---|---|---|---|---|
| **Lee et al. (2024), "Buying a Work of Art or an Artist?"** ([figshare](https://doi.org/10.6084/m9.figshare.24746268.v1)) | **CC BY 4.0** | 34,200 auction sales; 590 living contemporary artists; 1996–2012; 23 countries; paintings, sculpture, photography, prints | transactions.csv 56.5 MB; model-ready files 2–21 MB; visual-features file 346 MB | auction house, sale city and date, lot, price (USD, nominal and CPI-adjusted), **Ham_Prem** (hammer or premium basis), **low/high estimate**, materials, height/width/depth, provenance, year of artwork, genre; artist features: Artfacts ranking, biennials, museum and private institution shows, solo and group shows, gender, education, awards; price history over the previous 5 and 10 years | **Core data for Model A** (fair value) and for the 1996–2012 contemporary index (Model C) |
| **Getty Provenance Index: Sales Catalogs** ([GitHub](https://github.com/thegetty/provenance-index-csv)) | **CC0** | Over 1 million lots. Western Europe 1650–1850; Germany, Austria and Switzerland 1900–1945 | about 2.9 GB in 13 files, plus 67 MB of sale-level tables | **transaction** (Sold, Bought In, Passed, Withdrawn, Unknown), hammer price or highest bid, currency, **printed estimate**, artist, title, dimensions, seller, buyer, sale date | **Model B** (sold/unsold). The 1900–1945 German-language sales include Modern art |
| **Getty Provenance Index: Goupil stock books** | **CC0** | Over 43,000 records, Goupil & Cie / Boussod, Valadon & Cie, Paris, 1846–1919 | 52.5 MB | acquisition date and price, dealer's cost, buyer, sale date and price, dimensions | Impressionist-era prices and a long-run index. Theo van Gogh ran a branch of this firm and sold Monet and Degas |
| **Getty Provenance Index: Knoedler stock books** | **CC0** | Over 40,000 records, M. Knoedler & Co., New York, 1872–1970 | 17.6 MB | purchase and sale price and date, buyer, seller, dimensions | Long-run index, an inflation case study, and repeat transactions |
| **AppraiSet** (University of Oxford, [Mendeley Data](https://data.mendeley.com/datasets/2nfvz8g27c/1)) | **CC BY 4.0** | About 10,000 artworks, up to 22 variables | not yet checked | not yet checked | *Candidate.* Inspect before deciding |

### 2.2 Enrichment data (artist reputation, images, macro)

| Source | Licence and access | What it gives | Checked |
|---|---|---|---|
| Wikidata SPARQL | CC0, no key needed | Artist birth and death dates, nationality, movements, exhibitions, awards, IDs for linking other sources | ✓ HTTP 200 |
| Wikimedia Pageviews API | Free, no key (requires a descriptive User-Agent) | Monthly Wikipedia pageviews, as a fame proxy. Data starts mid-2015, so it can't be used as a point-in-time feature for 1996–2012 sales | ✓ HTTP 200 |
| MoMA collection data ([GitHub](https://github.com/MuseumofModernArt/collection)) | CC0, updated regularly (latest 15 December 2026); images not included | `artists.csv` and `artworks.csv`: artist gender, nationality, birth and death dates; works held, as a reputation proxy | ✓ repository active |
| Getty ULAN (Union List of Artist Names) | ODC-By 1.0 (attribution) | Standard artist names, variant spellings, dates, nationalities and roles. Linked from Wikidata (property P245) | ✓ per-record JSON works (e.g. Monet, 500019484). ⚠ the SPARQL endpoint returned "not found" |
| Met Museum open-access CSV ([GitHub](https://github.com/metmuseum/openaccess)) | CC0, updated weekly | Object records, used to count each artist's works in the collection | ✓ repository active |
| Met Museum API | Free, no key | Object lookups work, but the search endpoint returned **410 Gone**. Use the CSV instead | ⚠ partly |
| Art Institute of Chicago API | CC0 data, no key | Artworks, artists, public-domain images | ✓ HTTP 200 |
| Cleveland Museum of Art API | CC0, no key | Artworks, public-domain images | ✓ HTTP 200 |
| FRED (St. Louis Fed) | Free CSV endpoint, no key | CPI, Treasury yields, the S&P 500 index, exchange rates | ✓ HTTP 200 (CPI from 1947) |
| Bank of England, "A Millennium of Macroeconomic Data" | Free download | UK prices, interest rates and exchange rates back to the 1200s, for Goupil, Knoedler and the catalogues | Phase 2 |
| World Bank Open Data API | CC BY 4.0, no key needed | GDP, inflation and other country-level indicators, for the art-market regions (US, UK, China, France) | ✓ HTTP 200 |
| World Inequality Database | Free | Wealth shares of the top 1% and 0.1% | Phase 6 |

---

## 3. Sources ruled out

| Source | Why |
|---|---|
| **Sotheby's website** | Terms of use (last modified 26 April 2019), §4(d), prohibit "data mining, spidering, 'screen scraping,' 'database scraping,' harvesting of catalogue information … or any other automatic means of obtaining information". Use is limited to personal, non-commercial purposes |
| **Christie's website** | The terms of use, which the project owner read in a browser on 20 December 2026, prohibit any automatic *or manual* tool or process used to "data mine or scrape any of the content", or to recreate any substantial portion of the site. They also forbid caching or archiving content. The server additionally blocks AI and automated tools |
| **Bonhams website** | "Conditions of Website use": "you may not reproduce or permit anyone else to reproduce such material without our prior written consent". It claims copyright in its descriptions and photographs |
| **Phillips website** | No terms of use are linked from the site (only privacy, cookie and modern-slavery policies). With unclear terms, we stay out |
| **Kaggle: "Million Dollar Art Market Dataset"** | No licence, and its data was scraped from Masterworks |
| **Kaggle: "Art Price Dataset"** (754 Sotheby's lots) | No licence, and its data was scraped from Sotheby's, whose terms forbid that |
| **Paid databases** (Artnet, Artprice, MutualArt, askART, Blouin) | The project uses free data only |
| **Commercial scraping services** (Apify, Bright Data and similar "Christie's scrapers") | They breach the source sites' terms |

**Related work with no public data:** "Deep Learning for Art Market Valuation" (arXiv 2512.23078, December 2025). It found that artist identity and prior sales dominate predictive power, and that **image embeddings add value mainly for works coming to market for the first time**. This supports our plan for Phase 4.

---

## 4. Ground rules for each source

| Source | What we must do |
|---|---|
| figshare (CC BY 4.0) | **Credit** Lee et al. in the README, the app and any presentation, and state any changes we make. Redistribution would be allowed, but we still keep raw files out of Git and provide a download script |
| Getty (CC0) | No legal obligation, but the Getty asks for attribution, and we give it. Our outputs must be clearly marked as modified and must not imply Getty endorsement |
| AppraiSet (CC BY 4.0) | Credit it, as for figshare |
| Wikidata (CC0), museum open access (CC0) | Credit as good practice. Images can be shown only where the museum marks them public domain |
| APIs in general | Identify ourselves with a User-Agent naming the project, pause between requests, cache responses so nothing is requested twice |
| **Images of works by living artists** | These are copyrighted. The figshare image links (an old Artinfo server) are probably dead anyway. Don't host them. For the model, use the dataset's precomputed visual features instead |

We will add a `DATA_SOURCES.md` file listing each source, its licence, version, download date and attribution text.

**Provenance note:** the figshare records were originally compiled from a commercial sales database, Blouin Art Sales Index. The authors published them under CC BY 4.0. We rely on that published licence, cite it, and say so openly.

---

## 5. The gaps, and how we handle them

| Gap | Effect | Plan |
|---|---|---|
| **No free auction data after 2012** | Model A learns the 1996–2012 market. "Today's value" can't be estimated directly | **(a)** Present the model as validated on 1996–2012, with the last years held out. **(b)** In Model C, carry the index forward to 2026 using publicly reported market totals (Art Basel & UBS reports, house annual results), with wide uncertainty bands. **(c)** Optionally, hand-collect a small 2013–2026 validation set (about 100–300 lots) from **news reports** of sale results, citing each one |
| **The modern data covers living artists only** | The core model is really "Contemporary (living artists)", not the whole Modern & Contemporary segment | Impressionist & Modern is covered through the Goupil and Knoedler dealer data (historical prices, long-run index) and the optional recent validation set. **This narrows the segment, and needs your approval** |
| **The modern data appears to contain sold lots only** (to be confirmed when the data is profiled). *Update: profiling found about 21,500 unpriced lots with estimates, almost all from 2007 onward, which behave like bought-in lots. Model B can train on 2008–2015. See the [data profile](02_data_profile.md)* | Model B can't be trained on modern sales, and we can't correct for selection directly | Train Model B on the Getty Sales Catalogs, which record real bought-in lots and estimates. Then study how its main finding (more aggressive estimates mean more lots go unsold) carries over. Be explicit about this in the write-up |
| **No guarantee or irrevocable-bid flags** | One important feature is missing | Name it as a limitation, and design the schema with a `guarantee_type` field so auction-house data could fill it |
| **Images are copyrighted or unavailable** | No visual model trained on raw images | Use the precomputed visual features in the figshare data. The front end shows images only where they are public domain |

---

## 6. Proposed data plan

```
Tier 1  Core (Model A, contemporary index)   figshare (Lee et al.), CC BY 4.0
Tier 2  Historical (Model B, long-run index) Getty Sales Catalogs, Goupil, Knoedler, CC0
Tier 3  Enrichment (features, macro)         Wikidata, museum open access, FRED, Bank of England
Tier 4  Recent validation (optional)         about 100-300 lots hand-collected from news reports, 2013-2026
```

**Next steps in Phase 1:**

1. **Download and profile** the Tier 1 data and the smaller Getty files. Confirm the row counts, whether unsold lots are present, how complete each field is, and the share of paintings.
2. **Design the database schema** around these real sources. Keep the "artwork vs lot" split and point-in-time artist features from the overview, and add a `source` and `licence` column to every record.
3. **Write the ingestion scripts:** download, verify a checksum, and load into DuckDB, with nothing raw in Git.
4. **Write the Phase 1 summary and quiz.**

### Downloads needed

| File | Source | Size | When |
|---|---|---|---|
| `transactions.csv`, `df_for_ml_improved_up_to_2012.csv`, README files | figshare | about 78 MB | Now |
| `goupil.csv` | Getty | 52.5 MB | Now |
| `knoedler.csv` | Getty | 17.6 MB | Now |
| `Df_mloutfull.csv` (visual features) | figshare | 346 MB | Phase 4 |
| `sales_contents_1–13.csv`, `sales_descriptions.csv`, `sales_catalogs_info.csv` | Getty | about 2.95 GB | Phase 5 (or filtered earlier) |
| AppraiSet files | Mendeley Data | not yet checked | After inspection |

---

## 7. Round 2: more sources checked (20 December 2026)

These sources were suggested by a web search. Each was checked against its own terms and its own data.

| Source | Cost | What it offers | Verdict | Why |
|---|---|---|---|---|
| **FindArtInfo API** | Free key: 1,000 records a month. Paid plans from $17.95 a month | 14.1m results from 776 houses, with estimates, price basis and currency | ✗ Ruled out | Its API terms (revised 17 December 2026), §5.1(d), forbid using results to train or evaluate a machine learning model or to build a training dataset. §4.1 limits keeping results to 24 hours. Free keys hide sold prices except for each artist's 3 most recent lots. **The ban on ML use applies to paid plans as well** |
| **Art Market API** | 100 free credits; paid tiers | Claims sold and offered lots since 2001 | ✗ Ruled out | The free tier is far too small. Its own figures contradict each other: the homepage claims "50M+ records", its market page shows 286,952, it reports Q1 2026 volume at $39.0m, and its "2005" contains one lot. Its largest sources are houses whose terms forbid collection, and it doesn't say where its data comes from |
| **GitHub: marcusrprojects/What-Makes-Art-Valuable** | Free | A few thousand Christie's and Sotheby's lots | ✗ Ruled out | The repository describes itself as Selenium scraping of both houses. No licence |
| **GitHub: lucienxshi/art_auction_valuation** | Free | Notebooks only (2018) | ✗ Ruled out | Contains no data. No licence |
| **AppraiSet** (full details, from the authors' 2025 paper) | Free; CC BY 4.0 on Mendeley | 10,016 lots (from 31,000 collected), 4,329 artists, mixed media. **Includes unsold lots** (about 20%) | ⚠ Not for core use | Built with a web scraper from auction houses the authors keep anonymous, because they say collecting the data "is not encouraged". The paper says the data is available on request for non-commercial use, which conflicts with the open licence. No sale dates or dimensions are documented, so it can't support time-based validation |
| **MutualArt** | Free account | Follow artists, alerts | ✗ Ruled out | The free tier excludes historical results |
| **Artnet Price Database** | From about $42.50 for 30 days (1,000 results) | Broad coverage | ✗ Ruled out | Paid. Consumer subscriptions are for looking up results, not for bulk extraction |
| **Artprice** | Subscription | Broad coverage | ✗ Ruled out | Paid |
| **Wikidata sale prices** | CC0 | 193 paintings with a recorded price | ✗ Not for training | Too few. Might serve as a sanity check on top-end prices |

### Round 3: the final candidates

| Source | What it offers | Verdict | Why |
|---|---|---|---|
| **Kaggle competition "The Price of Art"** | "Predict the price of art as realized in auctions" | ✗ Can't verify | The data and rules are visible only after signing in to Kaggle, and no public description of its host or data source turned up. Competition data is usually licensed for use in the competition only. *The project owner could check the Rules tab while signed in* |
| **GitHub: zrottman/art_auction** | 53,034 painting lots, 1986–2023, 141 blue-chip artists, **with estimates and bought-in flags** | ✗ Not for data; ✓ worth reading | The data isn't published, and the target site sits in an unpublished config file, so we can't check its terms. There's no licence, so the code can't be reused, but its write-up on parsing dimensions and dates and merging with MoMA data is useful reading for Phase 2 |
| **Li, Ma & Renneboog (2024), "In Art We Trust," *Management Science*** | Provenance raises the probability of a sale by up to 4% and hammer prices by up to 54% | ✗ Not a data source; ✓ key reference | We found no public release of its auction-catalogue data. It directly supports the provenance features and Model B |
| **Aubry, Kräussl, Manso & Spaenjers (2020), "Machines and Masterpieces," HAL working paper** | ML on about 1 million painting auctions | ✗ Not a data source; ✓ already in the reading list | This is the working-paper version of "Biased Auctioneers" (*Journal of Finance*, 2023), which uses proprietary data |
| **Hugging Face: pandorlabs/art-auction-results** | 68,467 **sold** lots, 11 May to 5 November 2026, from Christie's, Sotheby's, Phillips, Bonhams, Artcurial, Piasa, Millon and Drouot houses. Includes estimates, hammer and premium prices, dimensions, medium and artist data | ⚠ Not for core use | **(1)** It was compiled from the auction houses' websites, whose terms forbid automated collection, and the publisher sells datasets for each house. Using it would bring back, at one remove, the scraping we've ruled out. **(2)** Its CC BY-NC-ND 4.0 licence forbids sharing *adapted* versions (cleaned data, derived features), which conflicts with an open pipeline. **(3)** Sold lots only, six months, every category mixed together |

### What this round shows

- **No free, legal, long-period dataset of Modern & Contemporary auction results exists.** Auction records are the core asset of both the auction houses and the data companies. Even paid access usually excludes ML training, and FindArtInfo says so explicitly.
- **For ML use there are three legitimate routes:**
  1. open research datasets (which is what this audit found);
  2. written permission from a data source;
  3. an institutional data licence that includes text-and-data-mining rights.

### Permission requests (a parallel track)

Free to send, unlikely to succeed, but a big payoff if one does. If a source agrees, its data plugs into the same schema.

| To | What to ask for | Why it might work |
|---|---|---|
| Bonhams | Permission to use published results for a non-commercial, open-source educational project | Its terms invite written requests |
| Phillips | The same | It publishes no terms of use |
| Christie's | The same, or a small sample dataset | It's the target audience, and asking well is itself a good introduction |
| Lee et al. (figshare authors) | Whether they have data after 2012, or data on non-living artists | Researchers often hold more than they publish |
| AppraiSet authors (Oxford) | The full 31,000-lot set with sale dates, under their stated licence | It would add recent data with unsold lots |

---

## 8. References for this audit

- Lee, K. et al. (2024). *Buying a Work of Art or an Artist? Exploring the Impact of Visual and Social Features on Art Prices* [dataset]. figshare. <https://doi.org/10.6084/m9.figshare.24746268.v1>. CC BY 4.0.
- Getty Research Institute. *CSV exports of the Getty Provenance Index*. <https://github.com/thegetty/provenance-index-csv>. CC0.
- AppraiSet. Mendeley Data, University of Oxford (2022). <https://data.mendeley.com/datasets/2nfvz8g27c/1>. CC BY 4.0.
- Sotheby's, *Terms & Conditions of Use*. <https://www.sothebys.com/en/terms-conditions>.
- Bonhams, *Conditions of Website use*. <https://www.bonhams.com/legals/9944/>.
- Coverage of *Heritage Auctions v. Christie's* (2016): [IPWatchdog](https://ipwatchdog.com/2017/01/03/heritage-auctions-sues-christies-copyrights/), [Proskauer New Media & Technology Law blog](https://newmedialaw.proskauer.com/2017/04/21/auction-house-accused-of-scraping-competitors-web-listings/).
- Kaggle listings checked: [Million Dollar Art Market Dataset](https://www.kaggle.com/datasets/amaboh/masterworks-top-10-1m-artists-20182022), [Art Price Dataset](https://www.kaggle.com/datasets/flkuhm/art-price-dataset).
- *Deep Learning for Art Market Valuation* (2025). arXiv:2512.23078.
- Met Museum open access: <https://github.com/metmuseum/openaccess>.
- FindArtInfo, *API Terms* (revised 17 December 2026): <https://findartinfo.com/api-terms>. *Art Market Data API*: <https://findartinfo.com/developers/art-market-data>.
- Art Market API, *Market metrics*: <https://artmarketapi.com/market>. *Terms of Service* (updated 14 November 2026): <https://artmarketapi.com/terms>.
- von Davier, T. S., Van Kleek, M. & Shadbolt, N. (2025). "AppraiSet: Discussions on a New Art Dataset." *Contemporary Aesthetics*, Special Volume 13. <https://contempaesthetics.org/2025/07/14/appraiset-discussions-on-a-new-art-dataset/>.
- GitHub repositories checked: [marcusrprojects/What-Makes-Art-Valuable](https://github.com/marcusrprojects/What-Makes-Art-Valuable), [lucienxshi/art_auction_valuation](https://github.com/lucienxshi/art_auction_valuation).
- Price database pages: [MutualArt](https://www.mutualart.com/Price-Database), [Artnet](https://www.artnet.com/price-database).
- Kaggle competition *The Price of Art*: <https://www.kaggle.com/competitions/the-price-of-art>.
- zrottman, *art_auction*: <https://github.com/zrottman/art_auction>.
- Li, Y., Ma, X. & Renneboog, L. (2024). "In Art We Trust." *Management Science*. <https://doi.org/10.1287/mnsc.2022.4633>.
- Aubry, M., Kräussl, R., Manso, G. & Spaenjers, C. (2020). "Machines and Masterpieces: Predicting Prices in the Art Auction Market." HAL working paper hal-02896049. <https://ideas.repec.org/p/hal/wpaper/hal-02896049.html>.
- PandorLabs, *Art and Collectibles Auction Results, May to Nov 2026* (CC BY-NC-ND 4.0): <https://huggingface.co/datasets/pandorlabs/art-auction-results>.
- MoMA collection data: <https://github.com/MuseumofModernArt/collection>. Getty ULAN: <https://vocab.getty.edu/ulan/>. World Bank API: <https://api.worldbank.org/v2/>.
