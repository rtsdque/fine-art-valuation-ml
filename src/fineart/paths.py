"""Project paths.

Every path is built from the repository root, so scripts behave the same
whichever folder you run them from.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data"
RAW = DATA / "raw"  # untouched downloads, one folder per source (git-ignored)
INTERIM = DATA / "interim"  # partly cleaned data (git-ignored)
PROCESSED = DATA / "processed"  # model-ready tables (git-ignored)
DB = PROCESSED / "fineart.duckdb"  # the project database, rebuilt by fineart.db.build
CHECKSUMS = DATA / "checksums.json"  # committed: lets anyone verify they downloaded the same files

REPORTS = ROOT / "reports"  # generated summaries (aggregates only, safe to commit)
