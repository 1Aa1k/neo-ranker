"""Load cached raw files, parse, join, score."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from . import damit, lcdb, model, nhats, sbdb
from .scoring import load_config


def run(raw: Path, cfg_path=None) -> tuple[list[dict], dict]:
    cfg = load_config(cfg_path)
    manifest_p = raw / "MANIFEST.json"
    manifest = json.loads(manifest_p.read_text()) if manifest_p.exists() else {}
    sb = sbdb.parse((raw / "sbdb/neo.json").read_bytes())
    nh = nhats.parse((raw / "nhats/summary.json").read_bytes())
    lc = lcdb.parse_lines(lcdb.read_zip(raw / "lcdb/LCLIST_PUB_CURRENT.zip"))
    dm = model.index_damit(
        damit.parse_asteroids((raw / "damit/asteroids.csv").read_bytes()),
        damit.parse_models((raw / "damit/asteroid_models.csv").read_bytes()),
        damit.parse_tumblers((raw / "damit/tumblers.csv").read_bytes()))
    recs = model.build_all(nh, sb, lc, dm, cfg)
    meta = {"cfg": cfg, "manifest": manifest, "n_sbdb": len(sb), "n_nhats": len(nh)}
    return recs, meta


COLS = ["rank_best_target", "rank_best_characterised", "rank_needs_observation", "designation", "name",
        "target_score", "characterised_score", "confidence", "priors_used",
        "reachability", "resource", "mineability", "target_resource", "target_mineability", "min_dv_kms", "diameter_km", "diameter_basis",
        "spin_period_h", "spin_basis", "tumbling", "spectral_class", "spectral_basis",
        "density_gcc", "density_basis", "shape_model", "orbit_class", "flags"]


def flat(r: dict) -> dict:
    s = r["scores"]
    rnd = lambda x, n=3: None if x is None else round(x, n)
    return {
        "rank_best_target": r["rank"], "rank_best_characterised": r["rank_char"],
        "rank_needs_observation": r["rank_obs"], "designation": r["designation"], "name": r["name"],
        "target_score": rnd(s["target"]), "characterised_score": rnd(s["characterised"]),
        "confidence": rnd(s["confidence"], 2), "priors_used": "+".join(s["priors_used"]),
        "reachability": rnd(s["reachability"]), "resource": rnd(s["resource"]), "mineability": rnd(s["mineability"]),
        "target_resource": rnd(s["target_resource"]), "target_mineability": rnd(s["target_mineability"]),
        "min_dv_kms": r["min_dv_kms"]["value"],
        "diameter_km": rnd(r["diameter_km"]["value"], 4), "diameter_basis": r["diameter_km"]["basis"],
        "spin_period_h": r["spin_period_h"]["value"], "spin_basis": r["spin_period_h"]["basis"],
        "tumbling": r["tumbling"]["value"], "spectral_class": r["spectral_class"]["value"],
        "spectral_basis": r["spectral_class"]["basis"],
        "density_gcc": r["density_gcc"]["value"], "density_basis": r["density_gcc"]["basis"],
        "shape_model": r["shape_model"]["value"], "orbit_class": r["orbit_class"],
        "flags": "; ".join(r["flags"]),
    }


def write_outputs(recs, meta, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "ranking.csv", "w", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        for r in recs:
            w.writerow(flat(r))
    doc = {"generated_from": meta["manifest"], "weights": meta["cfg"]["weights"],
           "n_objects": len(recs), "objects": recs}
    (out / "ranking.json").write_text(json.dumps(doc, indent=1))
