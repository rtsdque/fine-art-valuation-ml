"""Download approved data sources into data/raw/<source>/ and verify them.

Usage, from the repository root:

    uv run python -m fineart.ingest.download --list
    uv run python -m fineart.ingest.download --stage phase1
    uv run python -m fineart.ingest.download --source getty_goupil

For each file it:

1. Looks up the URL and, where the publisher provides them, the expected size
   and MD5 checksum. figshare publishes both; the Getty's S3 bucket gives an
   MD5 through the ETag header.
2. Skips the file if it is already on disk and matches data/checksums.json.
3. Streams it to a ".part" file, so an interrupted download never looks complete.
4. Checks the size and MD5 against the publisher's values.
5. Records the size, MD5, SHA-256, URL and date in data/checksums.json. That file
   is committed, so anyone who re-runs the download can confirm they got
   byte-identical data.

Only sources listed in fineart.ingest.sources can be downloaded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from fineart.ingest.sources import SOURCES, FigshareFile, RemoteFile, Source, get_source
from fineart.paths import CHECKSUMS, RAW

USER_AGENT = "fine-art-valuation-ml/0.1 (+https://github.com/rtsdque/fine-art-valuation-ml)"
PAUSE_SECONDS = 1.0  # politeness: one request at a time, with a pause between files
CHUNK = 1 << 20  # 1 MiB


class DownloadError(RuntimeError):
    pass


# ---------------------------------------------------------------- helpers


def load_checksums() -> dict:
    if CHECKSUMS.exists():
        return json.loads(CHECKSUMS.read_text(encoding="utf-8"))
    return {}


def save_checksums(checksums: dict) -> None:
    CHECKSUMS.parent.mkdir(parents=True, exist_ok=True)
    CHECKSUMS.write_text(json.dumps(checksums, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def etag_md5(headers: httpx.Headers) -> str | None:
    """An S3 ETag equals the file's MD5 for single-part uploads (32 hex chars, no dash)."""
    etag = headers.get("etag", "").strip('"').lower()
    if len(etag) == 32 and all(c in "0123456789abcdef" for c in etag):
        return etag
    return None


def resolve(
    file: RemoteFile | FigshareFile, client: httpx.Client, figshare_cache: dict
) -> tuple[str, int | None, str | None]:
    """Return (url, expected_bytes, expected_md5) for one catalogue entry."""
    if isinstance(file, RemoteFile):
        return file.url, None, None

    listing = figshare_cache.get(file.article_id)
    if listing is None:
        response = client.get(f"https://api.figshare.com/v2/articles/{file.article_id}/files")
        response.raise_for_status()
        listing = {item["name"]: item for item in response.json()}
        figshare_cache[file.article_id] = listing
    meta = listing.get(file.name)
    if meta is None:
        raise DownloadError(f"{file.name!r} is not in figshare article {file.article_id}")
    md5 = meta.get("computed_md5") or meta.get("supplied_md5") or None
    return meta["download_url"], meta.get("size"), md5


def fetch(
    client: httpx.Client, url: str, part: Path, expected_bytes: int | None, expected_md5: str | None
) -> dict:
    """Stream url into `part`, verify it, and return its checksum record."""
    md5, sha = hashlib.md5(), hashlib.sha256()
    received = 0
    start = time.monotonic()
    with client.stream("GET", url) as response:
        response.raise_for_status()
        expected_md5 = expected_md5 or etag_md5(response.headers)
        if expected_bytes is None and "content-length" in response.headers:
            expected_bytes = int(response.headers["content-length"])
        with part.open("wb") as out:
            for chunk in response.iter_bytes(CHUNK):
                out.write(chunk)
                md5.update(chunk)
                sha.update(chunk)
                received += len(chunk)

    name = part.name.removesuffix(".part")
    if expected_bytes is not None and received != expected_bytes:
        part.unlink(missing_ok=True)
        raise DownloadError(f"{name}: received {received:,} bytes, expected {expected_bytes:,}")
    if expected_md5 and md5.hexdigest() != expected_md5.lower():
        part.unlink(missing_ok=True)
        raise DownloadError(f"{name}: MD5 does not match the publisher's checksum")

    seconds = time.monotonic() - start
    check = "MD5 verified" if expected_md5 else "no publisher MD5"
    print(f"  {name}: {received / 1e6:.1f} MB in {seconds:.0f}s ({check})")
    return {
        "bytes": received,
        "md5": md5.hexdigest(),
        "sha256": sha.hexdigest(),
        "publisher_md5_verified": bool(expected_md5),
        "url": url,
        "downloaded_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


# ---------------------------------------------------------------- main logic


def download_source(
    source: Source,
    client: httpx.Client,
    checksums: dict,
    figshare_cache: dict,
    accept_changes: bool,
) -> None:
    folder = RAW / source.key
    folder.mkdir(parents=True, exist_ok=True)
    recorded = checksums.setdefault(source.key, {})
    print(f"[{source.key}] {source.title} ({source.licence})")

    for file in source.files:
        dest = folder / file.name
        known = recorded.get(file.name)

        if (
            dest.exists()
            and known
            and dest.stat().st_size == known["bytes"]
            and sha256_of(dest) == known["sha256"]
        ):
            print(f"  {file.name}: already downloaded and verified")
            continue

        url, size, md5 = resolve(file, client, figshare_cache)
        part = dest.with_name(dest.name + ".part")
        entry = fetch(client, url, part, size, md5)

        if known and known["sha256"] != entry["sha256"] and not accept_changes:
            part.unlink(missing_ok=True)
            raise DownloadError(
                f"{file.name}: differs from the version recorded in data/checksums.json. "
                "The publisher may have updated it. Re-run with --accept-changes to record "
                "the new version."
            )

        part.replace(dest)
        recorded[file.name] = entry
        save_checksums(checksums)
        time.sleep(PAUSE_SECONDS)


def print_catalogue() -> None:
    print(f"{'source':<26}{'stage':<9}{'wing':<14}{'licence':<11}files")
    for s in SOURCES:
        print(f"{s.key:<26}{s.stage:<9}{s.wing:<14}{s.licence:<11}{len(s.files)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--list", action="store_true", help="show the approved sources and exit")
    parser.add_argument("--stage", help="download every source needed at this stage, e.g. phase1")
    parser.add_argument("--source", action="append", default=[], help="download one source by key")
    parser.add_argument(
        "--accept-changes",
        action="store_true",
        help="record new checksums when a publisher has updated a file",
    )
    args = parser.parse_args(argv)

    if args.list or not (args.stage or args.source):
        print_catalogue()
        return 0

    chosen = [get_source(key) for key in args.source]
    if args.stage:
        chosen += [s for s in SOURCES if s.stage == args.stage and s not in chosen]
    if not chosen:
        print(f"No sources for stage {args.stage!r}.", file=sys.stderr)
        return 1

    checksums = load_checksums()
    figshare_cache: dict = {}
    headers = {"User-Agent": USER_AGENT}
    timeout = httpx.Timeout(60.0, read=300.0)
    with httpx.Client(headers=headers, timeout=timeout, follow_redirects=True) as client:
        for source in chosen:
            download_source(source, client, checksums, figshare_cache, args.accept_changes)
    print("Done. Checksums recorded in data/checksums.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
