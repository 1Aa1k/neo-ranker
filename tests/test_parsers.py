import json
from pathlib import Path

import pytest

from neo_ranker import classes, damit, lcdb, nhats, sbdb
from neo_ranker.errors import ParseError
from neo_ranker.validate import num

FX = Path(__file__).parent / "fixtures"


def test_sbdb_parses_fixture_rows():
    rows = sbdb.parse((FX / "sbdb_small.json").read_bytes())
    by = {r["pdes"]: r for r in rows}
    assert by["433"]["name"] == "Eros" and by["433"]["diameter_km"] > 10


def test_sbdb_rejects_field_list_drift():
    doc = json.loads((FX / "sbdb_small.json").read_text())
    doc["fields"] = doc["fields"][::-1]
    with pytest.raises(ParseError):
        sbdb.parse(json.dumps(doc))


def test_sbdb_rejects_out_of_range_eccentricity():
    doc = json.loads((FX / "sbdb_small.json").read_text())
    doc["data"][0][doc["fields"].index("e")] = "7.5"
    with pytest.raises(ParseError):
        sbdb.parse(json.dumps(doc))


def test_sbdb_rejects_count_mismatch():
    doc = json.loads((FX / "sbdb_small.json").read_text())
    doc["count"] = 99
    with pytest.raises(ParseError):
        sbdb.parse(json.dumps(doc))


def test_sbdb_rejects_non_json():
    with pytest.raises(ParseError):
        sbdb.parse("<html>nope</html>")


def test_nhats_parses_min_dv():
    rows = nhats.parse((FX / "nhats_small.json").read_bytes())
    assert {r["des"] for r in rows} == {"101955", "99942", "2000 SG344"}
    assert all(r["min_dv"]["dv_kms"] > 0 for r in rows)


def test_nhats_rejects_api_error_payload():
    with pytest.raises(ParseError):
        nhats.parse(json.dumps({"error": "bad"}))


def test_nhats_rejects_negative_dv():
    doc = json.loads((FX / "nhats_small.json").read_text())
    doc["data"][0]["min_dv"]["dv"] = "-3"
    with pytest.raises(ParseError):
        nhats.parse(json.dumps(doc))


def test_lcdb_parses_eros_period_and_flags_apophis_tumbling():
    rows = lcdb.parse_lines((FX / "lcdb_small.txt").read_text("latin-1").splitlines())
    by = {r["number"]: r for r in rows}
    assert by[433]["period_h"] == pytest.approx(5.27, abs=0.01)
    assert by[99942]["tumbling"] is True


def test_lcdb_rejects_shifted_columns():
    lines = (FX / "lcdb_small.txt").read_text("latin-1").splitlines()
    lines = [("  " + l) if l.startswith("NUMBER") else l for l in lines]
    with pytest.raises(ParseError):
        lcdb.parse_lines(lines)


def test_damit_requires_columns():
    with pytest.raises(ParseError):
        damit.parse_asteroids(b"id,foo\n1,2\n")


def test_damit_tumblers_parse():
    assert damit.parse_tumblers(b"asteroid_id\n5\n9\n") == {5, 9}


@pytest.mark.parametrize("bad", ["abc", "nan", "inf", True])
def test_num_rejects_garbage(bad):
    with pytest.raises(ParseError):
        num(bad, "x", 0, 10)


def test_num_empty_is_missing_not_zero():
    assert num("", "x", 0, 10) is None and num(None, "x", 0, 10) is None


def test_class_group_does_not_resolve_compound_classes():
    assert classes.group_of("CSU") is None
    assert classes.group_of("Cb:") == "carbonaceous"
