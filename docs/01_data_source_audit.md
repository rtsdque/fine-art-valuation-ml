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
5. **There are three honest gaps.** No free dataset covers auction results after 2012 at scale. The modern auction data covers living artists only. The modern data appears to contain sold lots only. Section 5 sets out how we handle each.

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
| Met Museum open-access CSV ([GitHub](https://github.com/metmuseum/openaccess)) | CC0, updated weekly | Object records, used to count each artist's works in the collection | ✓ repository active |
| Met Museum API | Free, no key | Object lookups work, but the search endpoint returned **410 Gone**. Use the CSV instead | ⚠ partly |
| Art Institute of Chicago API | CC0 data, no key | Artworks, artists, public-domain images | ✓ HTTP 200 |
| Cleveland Museum of Art API | CC0, no key | Artworks, public-domain images | ✓ HTTP 200 |
| FRED (St. Louis Fed) | Free CSV endpoint, no key | CPI, Treasury yields, the S&P 500 index, exchange rates | ✓ HTTP 200 (CPI from 1947) |
| Bank of England, "A Millennium of Macroeconomic Data" | Free download | UK prices, interest rates and exchange rates back to the 1200s, for Goupil, Knoedler and the catalogues | Phase 2 |
| World Inequality Database | Free | Wealth shares of the top 1% and 0.1% | Phase 6 |

---

## 3. Sources ruled out

| Source | Why |
|---|---|
| **Sotheby's website** | Terms of use (last modified 26 April 2019), §4(d), prohibit "data mining, spidering, 'screen scraping,' 'database scraping,' harvesting of catalogue information … or any other automatic means of obtaining information". Use is limited to personal, non-commercial purposes |
| **Christie's website** | The server blocks AI and automated tools: both our search tool and our page fetcher were refused. We could not read its terms automatically. *Action for you: read Christie's Terms of Use in your own browser and note what it says about automated access (it's a good exercise in reading terms of use).* |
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
| **The modern data appears to contain sold lots only** (to be confirmed when the data is profiled) | Model B can't be trained on modern sales, and we can't correct for selection directly | Train Model B on the Getty Sales Catalogs, which record real bought-in lots and estimates. Then study how its main finding (more aggressive estimates mean more lots go unsold) carries over. Be explicit about this in the write-up |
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

## 7. References for this audit

- Lee, K. et al. (2024). *Buying a Work of Art or an Artist? Exploring the Impact of Visual and Social Features on Art Prices* [dataset]. figshare. <https://doi.org/10.6084/m9.figshare.24746268.v1>. CC BY 4.0.
- Getty Research Institute. *CSV exports of the Getty Provenance Index*. <https://github.com/thegetty/provenance-index-csv>. CC0.
- AppraiSet. Mendeley Data, University of Oxford (2022). <https://data.mendeley.com/datasets/2nfvz8g27c/1>. CC BY 4.0.
- Sotheby's, *Terms & Conditions of Use*. <https://www.sothebys.com/en/terms-conditions>.
- Bonhams, *Conditions of Website use*. <https://www.bonhams.com/legals/9944/>.
- Coverage of *Heritage Auctions v. Christie's* (2016): [IPWatchdog](https://ipwatchdog.com/2017/01/03/heritage-auctions-sues-christies-copyrights/), [Proskauer New Media & Technology Law blog](https://newmedialaw.proskauer.com/2017/04/21/auction-house-accused-of-scraping-competitors-web-listings/).
- Kaggle listings checked: [Million Dollar Art Market Dataset](https://www.kaggle.com/datasets/amaboh/masterworks-top-10-1m-artists-20182022), [Art Price Dataset](https://www.kaggle.com/datasets/flkuhm/art-price-dataset).
- *Deep Learning for Art Market Valuation* (2025). arXiv:2512.23078.
- Met Museum open access: <https://github.com/metmuseum/openaccess>.
