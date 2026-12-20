# data/

| Folder or file | Contents | In Git? |
|---|---|---|
| `raw/<source>/` | Untouched downloads, one folder per source | No |
| `interim/` | Partly cleaned data | No |
| `processed/` | Model-ready tables | No |
| `checksums.json` | Size, MD5 and SHA-256 of every downloaded file | **Yes** |

To rebuild `raw/`, run:

```
uv run python -m fineart.ingest.download --stage phase1
```

See [DATA_SOURCES.md](../DATA_SOURCES.md) for licences and attribution.
