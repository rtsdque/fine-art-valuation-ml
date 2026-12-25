# Data sources and attribution

This project uses only free, openly licensed data. **No raw data is stored in this repository.** To rebuild it locally:

```
uv run python -m fineart.ingest.download --stage phase1
uv run python -m fineart.ingest.download --stage phase2
```

`data/checksums.json` records the SHA-256 of every downloaded file, so you can confirm you have the same bytes. The full audit behind these choices, including the sources we rejected and why, is in [docs/01_data_source_audit.md](docs/01_data_source_audit.md).

## Price data

### Lee et al. (2024): contemporary wing

- **Citation:** Lee, K. et al. (2024). *Buying a Work of Art or an Artist? Exploring the Impact of Visual and Social Features on Art Prices* [dataset]. figshare. <https://doi.org/10.6084/m9.figshare.24746268.v1>
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **What we use:** auction sales of living contemporary artists, 1996–2012.
- **Changes:** we re-encode the file as UTF-8, map coded fields to labels (inferring the estimate-currency codebook from the data), treat unpriced lots as inferred buy-ins, and restructure the records into our database schema ([docs/03_database_design.md](docs/03_database_design.md)). Later phases clean, normalise and derive features. Derived tables are not redistributed. The authors compiled the records from a commercial sales database (Blouin Art Sales Index) and released them under the licence above.

### Getty Provenance Index: historical wing

- **Citation:** Getty Research Institute, *CSV exports of the Getty Provenance Index®*. <https://github.com/thegetty/provenance-index-csv>
- **Licence:** [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) (Goupil, Knoedler and Sales Catalogs datasets)
- **What we use:**
  - Goupil & Cie stock books (Paris, 1846–1919)
  - M. Knoedler & Co. stock books (New York, 1872–1970)
  - Sales Catalogs (auction lots, 1650–1945)
- **Changes:** we restructure the records into our database schema, map object types, outcomes and currency names to a controlled vocabulary, and attach ULAN IDs to Knoedler artists using the Getty's own authority names. Later phases convert currencies, normalise names and derive features. This project is not endorsed by the J. Paul Getty Trust. "Getty Provenance Index" is a registered trademark of the Trust.

## Macroeconomic data

### Jordà-Schularick-Taylor Macrohistory Database

- **Citation:** Jordà, Ò., Schularick, M. and Taylor, A. M. (2017). Macrofinancial History and the New Business Cycle Facts. In *NBER Macroeconomics Annual 2016*, vol. 31. Data: Macrohistory Database, release 6, <https://www.macrohistory.net/database/> (accessed 21 December 2026). Where we use the rate-of-return series (`eq_tr`, `bond_tr`, `housing_tr`, `safe_tr`), we also cite Jordà, Knoll, Kuvshinov, Schularick and Taylor (2019), The Rate of Return on Everything, 1870–2015, *Quarterly Journal of Economics* 134(3).
- **Licence:** [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Non-commercial use only. This is a non-commercial student project; the file is never committed or redistributed.
- **What we use:** consumer prices, dollar exchange rates, short- and long-term interest rates and asset returns for 18 countries, 1870–2020.
- **Changes:** we keep ten of the 59 columns and turn year-end exchange rates into mid-year rates. Our own currency-unit table maps each historical currency onto JST's units: old and new francs, marks before and after 1923, thalers ([docs/04_cleaning_and_features.md](docs/04_cleaning_and_features.md)).

### US consumer price index (FRED)

- **Citation:** U.S. Bureau of Labor Statistics, Consumer Price Index for All Urban Consumers: All Items in U.S. City Average [CPIAUCNS], retrieved from FRED, Federal Reserve Bank of St. Louis. <https://fred.stlouisfed.org/series/CPIAUCNS>
- **Licence:** US government data, public domain.
- **What we use:** the monthly index, 1913–2025, averaged by year. October 2025 was never published, because of the US government shutdown, so the 2025 average uses 11 months. Before 1913 we use JST's US index, rescaled to meet this one in 1913.

## Enrichment data (added in later phases)

| Source | Licence | Use |
|---|---|---|
| [Wikidata](https://www.wikidata.org) | CC0 | Artist facts; IDs linking ULAN, museums and Wikipedia |
| [Getty ULAN](https://www.getty.edu/research/tools/vocabularies/ulan/) | ODC-By 1.0 | Standardised artist names and identities |
| [MoMA collection data](https://github.com/MuseumofModernArt/collection) | CC0 | Artist demographics; museum holdings |
| [Met open access](https://github.com/metmuseum/openaccess) | CC0 | Museum holdings; public-domain images |
| [Art Institute of Chicago API](https://api.artic.edu/docs/) | CC0 (data) | Museum holdings; public-domain images |
| [FRED](https://fred.stlouisfed.org) | Public domain (US government series) | Further US series if needed, such as monthly interest rates |
| [World Bank Open Data](https://data.worldbank.org) | CC BY 4.0 | Country-level macro indicators |
