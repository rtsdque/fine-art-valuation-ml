"""Catalogue of approved data sources.

Every file this project downloads is listed here with its licence and citation.
A source only gets an entry after it has passed the audit in
docs/01_data_source_audit.md. The downloader refuses anything not listed here.

Two kinds of file location are supported:

* ``RemoteFile``: a fixed URL (e.g. the Getty's S3 bucket).
* ``FigshareFile``: a file inside a figshare article. Its URL, size and MD5
  checksum are looked up from the figshare API at download time, so we verify
  against the publisher's own checksum rather than one we typed in.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RemoteFile:
    """A file at a fixed URL."""

    name: str  # file name to save as
    url: str


@dataclass(frozen=True)
class FigshareFile:
    """A file inside a figshare article, resolved through the figshare API."""

    name: str  # file name exactly as listed on figshare
    article_id: int


@dataclass(frozen=True)
class Source:
    key: str  # short id; also the folder name under data/raw/
    title: str
    licence: str
    citation: str
    landing_page: str
    wing: str  # "contemporary", "historical" or "enrichment"
    stage: str  # when it is needed: "phase1", "phase4", "phase5", ...
    files: tuple[RemoteFile | FigshareFile, ...]


GETTY_S3 = "https://jpgt-or-prd-provenance-index-csv.s3.us-west-2.amazonaws.com"
LEE_ARTICLE = 24746268

SOURCES: tuple[Source, ...] = (
    Source(
        key="lee2024_figshare",
        title="Lee et al. (2024): auction sales of living contemporary artists, 1996-2012",
        licence="CC BY 4.0",
        citation=(
            "Lee, K. et al. (2024). Buying a Work of Art or an Artist? Exploring the Impact of "
            "Visual and Social Features on Art Prices [dataset]. figshare. "
            "https://doi.org/10.6084/m9.figshare.24746268.v1"
        ),
        landing_page="https://doi.org/10.6084/m9.figshare.24746268.v1",
        wing="contemporary",
        stage="phase1",
        files=(
            FigshareFile("transactions.csv", LEE_ARTICLE),
            FigshareFile("df_for_ml_improved_up_to_2012.csv", LEE_ARTICLE),
            FigshareFile("README.md", LEE_ARTICLE),
            FigshareFile("README.txt", LEE_ARTICLE),
        ),
    ),
    Source(
        key="lee2024_figshare_visual",
        title="Lee et al. (2024): precomputed visual features",
        licence="CC BY 4.0",
        citation="As lee2024_figshare.",
        landing_page="https://doi.org/10.6084/m9.figshare.24746268.v1",
        wing="contemporary",
        stage="phase4",
        files=(FigshareFile("Df_mloutfull.csv", LEE_ARTICLE),),
    ),
    Source(
        key="getty_goupil",
        title="Getty Provenance Index: Goupil & Cie stock books (Paris, 1846-1919)",
        licence="CC0 1.0",
        citation=(
            "Getty Research Institute, CSV exports of the Getty Provenance Index: Goupil Stock "
            "Books. https://github.com/thegetty/provenance-index-csv"
        ),
        landing_page="https://github.com/thegetty/provenance-index-csv/tree/master/goupil",
        wing="historical",
        stage="phase1",
        files=(RemoteFile("goupil.csv", f"{GETTY_S3}/goupil/goupil.csv"),),
    ),
    Source(
        key="getty_knoedler",
        title="Getty Provenance Index: M. Knoedler & Co. stock books (New York, 1872-1970)",
        licence="CC0 1.0",
        citation=(
            "Getty Research Institute, CSV exports of the Getty Provenance Index: Knoedler Stock "
            "Books. https://github.com/thegetty/provenance-index-csv"
        ),
        landing_page="https://github.com/thegetty/provenance-index-csv/tree/master/knoedler",
        wing="historical",
        stage="phase1",
        files=(RemoteFile("knoedler.csv", f"{GETTY_S3}/knoedler/knoedler.csv"),),
    ),
    Source(
        key="jst_macrohistory",
        title="Jorda-Schularick-Taylor Macrohistory Database, release 6 (18 countries, 1870-2020)",
        licence="CC BY-NC-SA 4.0",
        citation=(
            "Jorda, O., Schularick, M. and Taylor, A. M. (2017). Macrofinancial History and the "
            "New Business Cycle Facts. NBER Macroeconomics Annual 2016, vol. 31. Data: "
            "Macrohistory Database, release 6, https://www.macrohistory.net/database/ "
            "(accessed 21 December 2026)."
        ),
        landing_page="https://www.macrohistory.net/database/",
        wing="enrichment",
        stage="phase2",
        files=(
            RemoteFile(
                "JSTdatasetR6.xlsx",
                "https://www.macrohistory.net/app/download/9834512569/JSTdatasetR6.xlsx",
            ),
        ),
    ),
    Source(
        key="fred_cpi",
        title="US consumer price index (CPI-U, all items, not seasonally adjusted), 1913-2025",
        licence="Public domain (US Bureau of Labor Statistics data, via FRED)",
        citation=(
            "U.S. Bureau of Labor Statistics, Consumer Price Index for All Urban Consumers: All "
            "Items in U.S. City Average [CPIAUCNS], retrieved from FRED, Federal Reserve Bank of "
            "St. Louis. https://fred.stlouisfed.org/series/CPIAUCNS"
        ),
        landing_page="https://fred.stlouisfed.org/series/CPIAUCNS",
        wing="enrichment",
        stage="phase2",
        # The date range is fixed in the URL so the file doesn't change as new months are added.
        files=(
            RemoteFile(
                "CPIAUCNS.csv",
                "https://fred.stlouisfed.org/graph/fredgraph.csv"
                "?id=CPIAUCNS&cosd=1913-01-01&coed=2025-12-01",
            ),
        ),
    ),
    Source(
        key="getty_sales_catalogs",
        title="Getty Provenance Index: Sales Catalogs (auction lots, 1650-1945)",
        licence="CC0 1.0",
        citation=(
            "Getty Research Institute, CSV exports of the Getty Provenance Index: Sales "
            "Catalogs. https://github.com/thegetty/provenance-index-csv"
        ),
        landing_page="https://github.com/thegetty/provenance-index-csv/tree/master/sales_catalogs",
        wing="historical",
        stage="phase5",
        files=tuple(
            RemoteFile(name, f"{GETTY_S3}/sales_catalogs/{name}")
            for name in [f"sales_contents_{i}.csv" for i in range(1, 14)]
            + ["sales_descriptions.csv", "sales_catalogs_info.csv"]
        ),
    ),
)


def get_source(key: str) -> Source:
    for source in SOURCES:
        if source.key == key:
            return source
    known = ", ".join(s.key for s in SOURCES)
    raise KeyError(f"Unknown source {key!r}. Approved sources: {known}")
