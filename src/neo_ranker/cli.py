"""neo-ranker fetch | rank | build"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import fetch as fetch_mod
from . import pipeline, report
from .errors import ParseError


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="neo-ranker", description="Open ranker of near-Earth asteroids.")
    ap.add_argument("--raw", type=Path, default=Path("data/raw"))
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--config", type=Path, default=None, help="alternate config.toml")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="download and cache raw data")
    f.add_argument("--force", action="store_true")
    sub.add_parser("rank", help="write out/ranking.csv and ranking.json")
    b = sub.add_parser("build", help="rank, then write out/index.html")
    b.add_argument("--top", type=int, default=500)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "fetch":
            fetch_mod.fetch_all(a.raw, force=a.force)
            return 0
        recs, meta = pipeline.run(a.raw, a.config)
        pipeline.write_outputs(recs, meta, a.out)
        print(f"ranked {len(recs)} objects -> {a.out}/ranking.csv, ranking.json")
        if a.cmd == "build":
            report.write_html(recs, meta, a.out / "index.html", top=a.top)
            print(f"wrote {a.out}/index.html (top {a.top})")
    except (ParseError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
