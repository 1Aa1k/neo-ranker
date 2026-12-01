"""Polite, cached downloads. Raw files go to data/raw/<source>/ with MANIFEST.json."""
from __future__ import annotations

import datetime as dt
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import damit, nhats, sbdb

UA = "neo-ranker"
DELAY_S = 2.0
LCDB_URL = "https://minplanobs.org/MPInfo/datazips/LCLIST_PUB_CURRENT.zip"
MAX_TOTAL_BYTES = 1_000_000_000
MAX_DOWNLOAD = 200_000_000


def _get(url: str, params: dict | None = None) -> bytes:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(3):  # servers return transient 5xx; back off politely
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read(MAX_DOWNLOAD + 1)
            break
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                raise
            time.sleep(10 * (attempt + 1))
    if len(data) > MAX_DOWNLOAD:
        raise RuntimeError(f"{url}: response over {MAX_DOWNLOAD} bytes")
    return data


def _dir_size(root: Path) -> int:
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


def fetch_all(raw: Path, force: bool = False, log=print) -> dict:
    raw.mkdir(parents=True, exist_ok=True)
    mpath = raw / "MANIFEST.json"
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {}
    jobs = [
        ("sbdb/neo.json", sbdb.URL, sbdb.QUERY),
        ("nhats/summary.json", nhats.URL, nhats.QUERY),
        ("lcdb/LCLIST_PUB_CURRENT.zip", LCDB_URL, None),
    ] + [(f"damit/{t}.csv", damit.BASE + t, None) for t in damit.TABLES]
    first = True
    for rel, url, params in jobs:
        dest = raw / rel
        if dest.exists() and not force and rel in manifest:
            log(f"cached  {rel} (fetched {manifest[rel]['fetched']})")
            continue
        if not first:
            time.sleep(DELAY_S)
        first = False
        log(f"fetch   {rel}")
        data = _get(url, params)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        manifest[rel] = {"url": url + ("?" + urllib.parse.urlencode(params) if params else ""),
                         "fetched": dt.date.today().isoformat(), "bytes": len(data)}
        mpath.write_text(json.dumps(manifest, indent=2))  # per file: a later failure keeps earlier work
        if _dir_size(raw) > MAX_TOTAL_BYTES:
            raise RuntimeError("raw cache exceeds 1 GB cap")
    mpath.write_text(json.dumps(manifest, indent=2))
    return manifest
