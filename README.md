# Fine Art Valuation with Machine Learning

**An end-to-end machine learning system that values Modern & Contemporary paintings from free, public data.** For any work, it estimates three things:

- what the work would fetch at auction today
- how likely it is to sell
- what it might be worth in the future, discounted back to today

> **Status:** Phases 1 and 2 are done: the [data source audit](docs/01_data_source_audit.md), the [data profile](docs/02_data_profile.md), the [database design](docs/03_database_design.md), and [cleaning and feature engineering](docs/04_cleaning_and_features.md). Phase 3 is under way: [exploration and the market index](docs/05_market_index.md).

---

## What it does

| Component | Question it answers | Approach |
|---|---|---|
| **Model A: Fair value** | What would this work fetch at auction today? | Hedonic regression → gradient boosting → hierarchical models, with prediction intervals and SHAP explanations |
| **Model B: Sell-through** | How likely is this lot to sell at this estimate? | Calibrated classification, with a correction for selection bias |
| **Model C: Market index** | How has this segment moved, and where might it go? | Hedonic and repeat-sales indices, forecast from macro drivers (rates, equities, inflation, wealth) |
| **Model D: Valuation engine** | What is the work worth as a holding, net of costs and risk? | DCF-style Monte Carlo: future sale price, minus selling and holding costs, discounted at a risk- and illiquidity-adjusted rate |
| **Front end** | | Search, a page for each painting with its valuation and price drivers, side-by-side comparison, market dashboard |

The models are benchmarked against auction-house pre-sale estimates. An estimate-free version gives an independent second opinion and shows where estimates have historically been too high or too low.

## Roadmap

| # | Phase | Status |
|---|---|---|
| 0 | Orientation: market primer, system design, roadmap | ✅ Done |
| 1 | Data sourcing and database design | ✅ Done |
| 2 | Cleaning and feature engineering | ✅ Done |
| 3 | Exploratory analysis and market index | 🔄 In progress: [plan and results so far](docs/05_market_index.md) |
| 4 | Fair value model (regression) | |
| 5 | Sell-through model (classification) | |
| 6 | Valuation engine (DCF-style) | |
| 7 | Backend API and model serving | |
| 8 | Front end | |
| 9 | Validation, model card and presentation | |

The full plan is in [docs/00_project_overview.md](docs/00_project_overview.md).

## Learning track

This project doubles as a structured course in applied machine learning and art-market economics. Each phase ends with a quiz (multiple choice and short response), graded with written feedback, in [`learning/`](learning/).

## Repository layout

```
docs/            Project overview, phase write-ups, methodology notes
learning/        End-of-phase quizzes with graded feedback
src/fineart/     The Python package
  ingest/        Source catalogue and checksum-verified downloader
  profiling/     Raw-data profiling (writes reports/)
  db/            Database schema, mapping tables (seeds/), loaders (sql/), Phase 2
                 derived tables (sql/derive/) and build
  index/         The market index, and a pretend market to test it on
notebooks/       Runnable walkthroughs of the database (open in VS Code or Jupyter)
tests/           Tests on a small sample database and pretend markets; no real data needed
data/            Local data folders (contents not committed; see data/README.md)
reports/         Generated reports (aggregates only)
```

More folders (such as `app/` for the front end) arrive as each phase needs them.

## Quick start

Needs [uv](https://docs.astral.sh/uv/). It installs Python 3.13 and the dependencies.

```
uv sync
uv run python -m fineart.ingest.download --list
uv run python -m fineart.ingest.download --stage phase1
uv run python -m fineart.ingest.download --stage phase2
uv run python -I -m fineart.profiling.profile_raw
uv run python -I -m fineart.profiling.audit_lee_features
uv run python -I -m fineart.db.build
uv run python -I -m fineart.index.build
uv run pytest
```

The downloads are about 150 MB from figshare and the Getty, plus 1.4 MB of macroeconomic data (JST and FRED), with licences listed in [DATA_SOURCES.md](DATA_SOURCES.md). The build writes `data/processed/fineart.duckdb` and a summary in [reports/db_build_summary.md](reports/db_build_summary.md). The index goes to [reports/market_index.md](reports/market_index.md).

## Data policy

- Built **only from free, publicly accessible sources**, used in line with each source's terms of use.
- **Not committed to this repository:** raw or scraped data, licensed data, or copyrighted images. The repository holds code, documentation, and scripts to rebuild the dataset from its sources.
- Images shown in the app are public-domain (museum open-access) or linked to their source.

## License

The code is released under the [MIT License](LICENSE). Data from third-party sources remains subject to each source's own terms.

## Disclaimer

This is an independent educational project. It is not affiliated with or endorsed by Christie's, Sotheby's, Phillips, Bonhams, or any data provider named here. Valuations are statistical estimates for research and learning. They are **not appraisals and not financial or investment advice.**
