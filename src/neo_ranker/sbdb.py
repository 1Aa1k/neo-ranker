"""JPL SBDB Query API parser (https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html)."""
from __future__ import annotations

import json

from .errors import ParseError
from .validate import num, text

FIELDS = ["pdes", "full_name", "name", "neo", "pha", "class", "H", "H_sigma", "diameter",
          "diameter_sigma", "albedo", "rot_per", "spec_T", "spec_B", "density", "GM",
          "extent", "e", "a", "i", "moid", "data_arc", "condition_code"]
QUERY = {"fields": ",".join(FIELDS), "sb-kind": "a", "sb-group": "neo"}
URL = "https://ssd-api.jpl.nasa.gov/sbdb_query.api"
MAX_ROWS = 200_000  # NEO count is ~43k; refuse absurd payloads


def parse(raw: bytes | str) -> list[dict]:
    try:
        doc = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ParseError(f"SBDB: invalid JSON: {e}") from e
    if not isinstance(doc, dict):
        raise ParseError("SBDB: top level is not an object")
    sig = doc.get("signature") or {}
    if str(sig.get("version", "")).split(".")[0] != "1":
        raise ParseError(f"SBDB: unsupported API version {sig.get('version')!r}")
    if doc.get("fields") != FIELDS:
        raise ParseError("SBDB: returned field list differs from the requested one")
    data = doc.get("data")
    if not isinstance(data, list):
        raise ParseError("SBDB: 'data' is not a list")
    if len(data) > MAX_ROWS:
        raise ParseError(f"SBDB: {len(data)} rows exceeds sanity cap {MAX_ROWS}")
    count = doc.get("count")
    if count is not None and int(count) != len(data):
        raise ParseError(f"SBDB: count {count} != rows {len(data)}")
    return [_row(r) for r in data]


def _row(r) -> dict:
    if not isinstance(r, list) or len(r) != len(FIELDS):
        raise ParseError("SBDB: malformed row")
    d = dict(zip(FIELDS, r))
    pdes = text(d["pdes"], "pdes", 40)
    if not pdes:
        raise ParseError("SBDB: row without designation")
    if d["neo"] not in ("Y", "N"):
        raise ParseError(f"SBDB {pdes}: neo flag {d['neo']!r}")
    out = {
        "pdes": pdes,
        "full_name": text(d["full_name"], "full_name", 100),
        "name": text(d["name"], "name", 60),
        "pha": d["pha"] == "Y",
        "orbit_class": text(d["class"], "class", 8),
        "H": num(d["H"], f"{pdes} H", -5, 40),
        "H_sigma": num(d["H_sigma"], f"{pdes} H_sigma", 0, 10),
        "diameter_km": num(d["diameter"], f"{pdes} diameter", 0, 1000, lo_open=True),
        "diameter_sigma_km": num(d["diameter_sigma"], f"{pdes} diameter_sigma", 0, 1000),
        "albedo": num(d["albedo"], f"{pdes} albedo", 0, 2, lo_open=True),
        "rot_per_h": num(d["rot_per"], f"{pdes} rot_per", 0, 1e5, lo_open=True),
        "spec_T": text(d["spec_T"], "spec_T", 10),
        "spec_B": text(d["spec_B"], "spec_B", 10),
        "density": num(d["density"], f"{pdes} density", 0, 30, lo_open=True),
        "GM": num(d["GM"], f"{pdes} GM", 0, 1e6),
        "extent": text(d["extent"], "extent", 60),
        "e": num(d["e"], f"{pdes} e", 0, 1),
        "a": num(d["a"], f"{pdes} a", 0, 1000, lo_open=True),
        "i": num(d["i"], f"{pdes} i", 0, 180),
        "moid_au": num(d["moid"], f"{pdes} moid", 0, 100),
        "data_arc_d": num(d["data_arc"], f"{pdes} data_arc", 0, 1e6),
        "condition_code": num(d["condition_code"], f"{pdes} condition_code", 0, 9),
    }
    return out
