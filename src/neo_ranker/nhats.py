"""JPL NHATS API parser, summary mode (https://ssd-api.jpl.nasa.gov/doc/nhats.html)."""
from __future__ import annotations

import json

from .errors import ParseError
from .validate import num, text

URL = "https://ssd-api.jpl.nasa.gov/nhats.api"
# Widest published constraints: every NHATS-qualifying object is returned with
# its minimum delta-v trajectory (dv<=12 km/s, dur<=450 d, stay>=8 d, 2020-2045).
QUERY = {"dv": "12", "dur": "450", "stay": "8", "launch": "2020-2045"}
MAX_ROWS = 100_000


def parse(raw: bytes | str) -> list[dict]:
    try:
        doc = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ParseError(f"NHATS: invalid JSON: {e}") from e
    if not isinstance(doc, dict):
        raise ParseError("NHATS: top level is not an object")
    if "error" in doc:
        raise ParseError(f"NHATS: API error: {doc['error']!r}")
    sig = doc.get("signature") or {}
    if str(sig.get("version", "")).split(".")[0] != "1":
        raise ParseError(f"NHATS: unsupported API version {sig.get('version')!r}")
    data = doc.get("data")
    if not isinstance(data, list):
        raise ParseError("NHATS: 'data' is not a list")
    if len(data) > MAX_ROWS:
        raise ParseError("NHATS: row count exceeds sanity cap")
    if int(doc.get("count", -1)) != len(data):
        raise ParseError(f"NHATS: count {doc.get('count')!r} != rows {len(data)}")
    return [_row(r) for r in data]


def _traj(t, des: str, label: str) -> dict:
    if not isinstance(t, dict):
        raise ParseError(f"NHATS {des}: {label} is not an object")
    return {"dv_kms": num(t.get("dv"), f"{des} {label}.dv", 0, 20, lo_open=True),
            "dur_d": num(t.get("dur"), f"{des} {label}.dur", 0, 2000, lo_open=True)}


def _row(r) -> dict:
    if not isinstance(r, dict):
        raise ParseError("NHATS: malformed row")
    des = text(r.get("des"), "des", 40)
    if not des:
        raise ParseError("NHATS: row without designation")
    mdv = _traj(r.get("min_dv"), des, "min_dv")
    if mdv["dv_kms"] is None:
        raise ParseError(f"NHATS {des}: missing min_dv")
    mdur = _traj(r.get("min_dur"), des, "min_dur") if r.get("min_dur") else None
    return {
        "des": des,
        "fullname": text(r.get("fullname"), "fullname", 100),
        "H": num(r.get("h"), f"{des} h", -5, 40),
        "min_dv": mdv,
        "min_dur": mdur,
        "occ": num(r.get("occ"), f"{des} occ", 0, 9),
        "min_size_m": num(r.get("min_size"), f"{des} min_size", 0, 1e6, lo_open=True),
        "max_size_m": num(r.get("max_size"), f"{des} max_size", 0, 1e6, lo_open=True),
        "size_m": num(r.get("size"), f"{des} size", 0, 1e6, lo_open=True),
        "n_via_traj": num(r.get("n_via_traj"), f"{des} n_via_traj", 0, 1e12),
        "obs_start": text(r.get("obs_start"), "obs_start", 12),
        "obs_end": text(r.get("obs_end"), "obs_end", 12),
        "radar_obs": r.get("radar_obs_a") is not None or r.get("radar_obs_g") is not None,
    }
