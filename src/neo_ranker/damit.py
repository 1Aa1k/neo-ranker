"""DAMIT table exports (CSV, CC-BY-4.0): https://damit.cuni.cz/projects/damit/exports"""
from __future__ import annotations

import csv
import io

from .errors import ParseError
from .validate import num

BASE = "https://damit.cuni.cz/projects/damit/exports/table/"
TABLES = ["asteroids", "asteroid_models", "tumblers"]
MAX_ROWS = 500_000


def _rows(raw: bytes, required: list[str], what: str) -> list[dict]:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ParseError(f"DAMIT {what}: not UTF-8") from e
    rd = csv.DictReader(io.StringIO(text))
    missing = [c for c in required if c not in (rd.fieldnames or [])]
    if missing:
        raise ParseError(f"DAMIT {what}: missing columns {missing}")
    rows = []
    for r in rd:
        if len(rows) >= MAX_ROWS:
            raise ParseError(f"DAMIT {what}: row cap exceeded")
        rows.append(r)
    return rows


def parse_asteroids(raw: bytes) -> dict[int, dict]:
    """DAMIT asteroid id -> {number, name, designation}."""
    out = {}
    for r in _rows(raw, ["id", "number", "name", "designation"], "asteroids"):
        i = int(num(r["id"], "damit id", 0, 1e9))
        n = num(r["number"], "damit number", 0, 1e8)
        out[i] = {"id": i, "number": int(n) if n else None,
                  "name": r["name"] or None, "designation": r["designation"] or None}
    return out


def parse_models(raw: bytes) -> dict[int, list[dict]]:
    """DAMIT asteroid id -> models (convex shape + spin solutions)."""
    out: dict[int, list[dict]] = {}
    for r in _rows(raw, ["asteroid_id", "period", "equiv_diameter", "calibrated_size", "quality_flag"],
                   "asteroid_models"):
        aid = int(num(r["asteroid_id"], "asteroid_id", 0, 1e9))
        out.setdefault(aid, []).append({
            "period_h": num(r["period"], "period", 0, 1e6, lo_open=True),
            "equiv_diameter_km": num(r["equiv_diameter"], "equiv_diameter", 0, 1e4, lo_open=True),
            "calibrated": r["calibrated_size"] == "1",
            "quality_flag": num(r["quality_flag"], "quality_flag", 0, 10),
            "nonconvex": r.get("nonconvex") == "1",
        })
    return out


def parse_tumblers(raw: bytes) -> set[int]:
    return {int(num(r["asteroid_id"], "asteroid_id", 0, 1e9))
            for r in _rows(raw, ["asteroid_id"], "tumblers")}
