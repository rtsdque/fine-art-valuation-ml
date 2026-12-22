# data/

| Folder or file | Contents | In Git? |
|---|---|---|
| `raw/<source>/` | Untouched downloads, one folder per source | No |
| `interim/<source>/` | The raw files re-encoded as UTF-8 (made by the database build) | No |
| `processed/fineart.duckdb` | The project database | No |
| `checksums.json` | Size, MD5 and SHA-256 of every downloaded file | **Yes** |

To rebuild everything, run:

```
uv run python -m fineart.ingest.download --stage phase1
uv run python -m fineart.ingest.download --stage phase2
uv run python -I -m fineart.db.build
```

See [DATA_SOURCES.md](../DATA_SOURCES.md) for licences and attribution.
