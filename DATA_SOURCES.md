# Data sources and attribution

This project uses only free, openly licensed data. **No raw data is stored in this repository.** To rebuild it locally:

```
uv run python -m fineart.ingest.download --stage phase1
```

`data/checksums.json` records the SHA-256 of every downloaded file, so you can confirm you have the same bytes. The full audit behind these choices, including the sources we rejected and why, is in [docs/01_data_source_audit.md](docs/01_data_source_audit.md).

## Price data

### Lee et al. (2024): contemporary wing

- **Citation:** Lee, K. et al. (2024). *Buying a Work of Art or an Artist? Exploring the Impact of Visual and Social Features on Art Prices* [dataset]. figshare. <https://doi.org/10.6084/m9.figshare.24746268.v1>
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **What we use:** auction sales of living contemporary artists, 1996–2012.
- **Changes:** we clean, normalise and derive features from the data. Derived tables are not redistributed. The authors compiled the records from a commercial sales database (Blouin Art Sales Index) and released them under the licence above.

### Getty Provenance Index: historical wing

- **Citation:** Getty Research Institute, *CSV exports of the Getty Provenance Index®*. <https://github.com/thegetty/provenance-index-csv>
- **Licence:** [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) (Goupil, Knoedler and Sales Catalogs datasets)
- **What we use:**
  - Goupil & Cie stock books (Paris, 1846–1919)
  - M. Knoedler & Co. stock books (New York, 1872–1970)
  - Sales Catalogs (auction lots, 1650–1945)
- **Changes:** we transcribe currencies, normalise names and derive features. This project is not endorsed by the J. Paul Getty Trust. "Getty Provenance Index" is a registered trademark of the Trust.

## Enrichment data (added in later phases)

| Source | Licence | Use |
|---|---|---|
| [Wikidata](https://www.wikidata.org) | CC0 | Artist facts; IDs linking ULAN, museums and Wikipedia |
| [Getty ULAN](https://www.getty.edu/research/tools/vocabularies/ulan/) | ODC-By 1.0 | Standardised artist names and identities |
| [MoMA collection data](https://github.com/MuseumofModernArt/collection) | CC0 | Artist demographics; museum holdings |
| [Met open access](https://github.com/metmuseum/openaccess) | CC0 | Museum holdings; public-domain images |
| [Art Institute of Chicago API](https://api.artic.edu/docs/) | CC0 (data) | Museum holdings; public-domain images |
| [FRED](https://fred.stlouisfed.org) | Free use with citation | CPI, interest rates, equity index, exchange rates |
| [World Bank Open Data](https://data.worldbank.org) | CC BY 4.0 | Country-level macro indicators |
