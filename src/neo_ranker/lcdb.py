"""LCDB lc_summary_pub.txt parser (fixed width, Warner/Harris/Pravec).

Column offsets come from the LCDB readme (section 4.1.3); the header line is
verified against them so a format change raises instead of mis-slicing."""
from __future__ import annotations

import io
import zipfile

from .errors import ParseError
from .validate import num, text

MEMBER = "lc_summary_pub.txt"
# (0-based start, header word expected at that offset)
HEADER_CHECK = [(0, "NUMBER"), (10, "NAME"), (41, "DESIG"), (73, "CLASS"), (145, "PERIOD"),
                (159, "P DESC"), (190, "NOTES")]
MAX_BYTES = 100_000_000  # zip bomb guard (real member is ~8 MB)
# U quality codes at or above this are what the LCDB authors call usable
RELIABLE_U = {"2-", "2", "2+", "3-", "3"}


def read_zip(path) -> list[str]:
    with zipfile.ZipFile(path) as z:
        info = z.getinfo(MEMBER)
        if info.file_size > MAX_BYTES:
            raise ParseError("LCDB: summary member suspiciously large")
        return z.read(MEMBER).decode("latin-1").splitlines()


def parse_lines(lines: list[str]) -> list[dict]:
    hdr_i = next((i for i, l in enumerate(lines[:10]) if l.startswith("NUMBER")), None)
    if hdr_i is None:
        raise ParseError("LCDB: header line not found")
    hdr = lines[hdr_i]
    for off, word in HEADER_CHECK:
        if hdr[off:off + len(word)] != word:
            raise ParseError(f"LCDB: column {word!r} not at offset {off}; format changed")
    out = []
    for ln, l in enumerate(lines[hdr_i + 2:], start=hdr_i + 3):
        if not l.strip():
            continue
        if len(l) < 190:
            raise ParseError(f"LCDB line {ln}: too short ({len(l)})")
        out.append(_row(l, ln))
    return out


def _row(l: str, ln: int) -> dict:
    number_s = l[0:7].strip()
    number = int(number_s) if number_s.isdigit() else None
    if number_s and number is None:
        raise ParseError(f"LCDB line {ln}: bad number {number_s!r}")
    pflag = l[143:144].strip()
    period = num(l[145:158], f"LCDB line {ln} period", 0, 1e6, lo_open=True) if l[145:158].strip() else None
    if pflag == "D":  # no numeric period by definition
        period = None
    u = l[187:189].strip() or None
    notes = l[190:195].strip()
    return {
        "number": number,
        "name": text(l[10:40], "name", 40),
        "desig": text(l[41:61], "desig", 30),
        "class": text(l[73:83], "class", 10),
        "class_source": text(l[71:72], "class_source", 1),
        "period_h": period,
        "period_flag": pflag or None,
        "u": u,
        "notes": notes,
        "tumbling": "T" in notes,
        "tumbling_uncertain": "T" in notes and "?" in notes,
    }
