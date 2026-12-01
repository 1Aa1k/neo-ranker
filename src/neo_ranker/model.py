"""Join the sources into one record per NHATS-reachable asteroid.

Every field is a dict {value, basis, source, note}; basis is one of
measured | computed | modeled | estimated | missing. Nothing is invented:
an estimate carries its method, and a gap stays a gap."""
from __future__ import annotations

import math

from . import classes
from .lcdb import RELIABLE_U
from .scoring import (resource_prior, target_score, composite, data_quality_score, mineability_score,
                      reachability_score, resource_score, size_score, spin_score, tumble_score)

SBDB = "JPL SBDB"
NHATS = "JPL NHATS"
LCDB = "LCDB (Warner/Harris/Pravec)"
DAMIT = "DAMIT"
CARRY = "Carry 2012 class-typical density"


def fld(value=None, basis="missing", source=None, note=None, **extra) -> dict:
    d = {"value": value, "basis": basis if value is not None else "missing",
         "source": source if value is not None else None, "note": note}
    d.update(extra)
    return d


def _key_number(s: str) -> int | None:
    return int(s) if s.isdigit() else None


def _norm_des(s: str | None) -> str | None:
    return " ".join(s.split()).upper() if s else None


def index_lcdb(rows):
    return {r["number"]: r for r in rows if r["number"] is not None}


def index_damit(asteroids: dict, models: dict, tumblers: set):
    by_num, by_des = {}, {}
    for aid, a in asteroids.items():
        if a["number"]:
            by_num[a["number"]] = aid
        if a["designation"]:
            by_des[_norm_des(a["designation"])] = aid
    return {"by_num": by_num, "by_des": by_des, "asteroids": asteroids,
            "models": models, "tumblers": tumblers}


def _damit_id(des: str, dm: dict) -> int | None:
    n = _key_number(des)
    if n is not None:
        return dm["by_num"].get(n)
    return dm["by_des"].get(_norm_des(des))


def _diameter(sb, nh, models):
    if sb and sb["diameter_km"] is not None:
        sig = sb["diameter_sigma_km"]
        return fld(sb["diameter_km"], "measured", SBDB,
                   f"+/-{sig} km (1-sigma, as published)" if sig is not None else None)
    cal = [m for m in models if m["calibrated"] and m["equiv_diameter_km"]]
    if cal:
        best = max(cal, key=lambda m: m["quality_flag"] or 0)
        return fld(best["equiv_diameter_km"], "modeled", DAMIT,
                   "equivalent-volume diameter of the best calibrated shape model")
    lo, hi = nh["min_size_m"], nh["max_size_m"]
    if lo and hi:
        return fld(math.sqrt(lo * hi) / 1000.0, "estimated", NHATS,
                   f"geometric mean of NHATS size bounds {lo:g}-{hi:g} m (from H and an albedo range)",
                   range_km=[lo / 1000.0, hi / 1000.0])
    return fld()


def _spin(sb, lc, models):
    cands = []
    if lc and lc["period_h"] and lc["u"] in RELIABLE_U:
        cands.append((fld(lc["period_h"], "measured", LCDB, f"quality code U={lc['u']}")))
    if sb and sb["rot_per_h"]:
        cands.append(fld(sb["rot_per_h"], "measured", SBDB, "no quality code available here"))
    per = [m["period_h"] for m in models if m["period_h"]]
    if per:
        cands.append(fld(per[0], "modeled", DAMIT, "sidereal period of a shape-model solution"))
    if lc and lc["period_h"] and lc["u"] not in RELIABLE_U:
        cands.append(fld(lc["period_h"], "estimated", LCDB, f"low-reliability period, U={lc['u']}"))
    return cands[0] if cands else fld()


def _tumbling(lc, aid, dm):
    if lc and lc["tumbling"]:
        st = "possible" if lc["tumbling_uncertain"] else "tumbling"
        return fld(st, "measured", LCDB, f"LCDB notes flag '{lc['notes']}'")
    if aid is not None and aid in dm["tumblers"]:
        return fld("tumbling", "modeled", DAMIT, "DAMIT lists a tumbler (excited rotation) model")
    if lc and lc["period_h"] and lc["u"] in RELIABLE_U:
        return fld("not_flagged", "measured", LCDB,
                   "good-quality lightcurve and no tumbling flag; not proof of principal-axis rotation")
    return fld()


def _spectral(sb, lc):
    cands = []
    if sb and sb["spec_B"]:
        cands.append((sb["spec_B"], "SBDB SMASSII (spec_B)"))
    if sb and sb["spec_T"]:
        cands.append((sb["spec_T"], "SBDB Tholen (spec_T)"))
    if lc and lc["class"] and lc["class_source"] in ("S", "T", "L"):
        cands.append((lc["class"], f"LCDB class (source flag {lc['class_source']})"))
    if not cands:
        return fld(), None, None
    cls, src = cands[0]
    grp = classes.group_of(cls)
    note = None if grp else "class not resolvable to a resource group (compound or unrecognised)"
    others = {c for c, _ in cands[1:] if c != cls}
    if others:
        note = (note + "; " if note else "") + "other sources say " + ", ".join(sorted(others))
    return fld(classes.normalise(cls), "measured", src, note, group=grp), grp, cls


def _density(sb, cls):
    if sb and sb["density"]:
        return fld(sb["density"], "measured", SBDB)
    est = classes.density_estimate(cls)
    if est:
        rho, sig, n = est
        return fld(rho, "estimated", CARRY,
                   f"mean of {n} class members, scatter +/-{sig}; NEAs average lower (~1.2) per same paper",
                   sigma=sig, url=classes.CARRY_URL)
    return fld()


def build_record(des, nh, sb, lc, dm):
    aid = _damit_id(des, dm)
    models = dm["models"].get(aid, []) if aid is not None else []
    diam = _diameter(sb, nh, models)
    spin = _spin(sb, lc, models)
    tumb = _tumbling(lc, aid, dm)
    spec, grp, raw_cls = _spectral(sb, lc)
    dens = _density(sb, spec["value"])
    albedo = fld(sb["albedo"], "measured", SBDB) if sb and sb["albedo"] else fld()
    if models:
        best = max(models, key=lambda m: m["quality_flag"] or 0)
        shape = fld(True, "measured", DAMIT, f"{len(models)} model(s), best quality flag {best['quality_flag']}/5",
                    n_models=len(models), url=f"https://damit.cuni.cz/projects/damit/asteroids/view/{aid}")
    elif aid is not None and aid in dm["tumblers"]:
        shape = fld(True, "measured", DAMIT, "tumbler model only", n_models=0)
    else:
        shape = fld(False, "measured", DAMIT, "no DAMIT model found") if aid is not None else fld(False, "missing")
        shape["value"] = False
    dv = nh["min_dv"]
    return {
        "designation": des,
        "name": sb["name"] if sb else None,
        "full_name": (sb["full_name"] if sb else None) or nh["fullname"],
        "orbit_class": sb["orbit_class"] if sb else None,
        "pha": sb["pha"] if sb else None,
        "H": fld(nh["H"] if nh["H"] is not None else (sb or {}).get("H"), "measured", NHATS if nh["H"] is not None else SBDB),
        "min_dv_kms": fld(dv["dv_kms"], "computed", NHATS, f"duration {dv['dur_d']:g} d; human-mission constraints (see SCORING.md)"),
        "min_dv_dur_d": dv["dur_d"],
        "min_dur": nh["min_dur"],
        "orbit_condition_code": fld(nh["occ"], "measured", NHATS, "0 = best, 9 = worst"),
        "observation_window": [nh["obs_start"], nh["obs_end"]],
        "radar_observed": nh["radar_obs"],
        "diameter_km": diam,
        "albedo": albedo,
        "spin_period_h": spin,
        "tumbling": tumb,
        "spectral_class": spec,
        "density_gcc": dens,
        "shape_model": shape,
        "links": {
            "sbdb": f"https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr={des.replace(' ', '%20')}",
            "nhats": f"https://ssd-api.jpl.nasa.gov/nhats.api?des={des.replace(' ', '%20')}",
            "damit": shape.get("url"),
            "lcdb": "https://minplanobs.org/MPInfo/php/lcdb.php" if lc else None,
        },
    }


def score_record(rec: dict, cfg: dict) -> None:
    """Add component scores, composite and flags in place."""
    diam = rec["diameter_km"]["value"]
    spin = rec["spin_period_h"]["value"]
    tumb = rec["tumbling"]["value"]
    grp = rec["spectral_class"].get("group")
    comps = {
        "reachability": reachability_score(rec["min_dv_kms"]["value"], cfg),
        "resource": resource_score(grp, cfg),
        "mineability": mineability_score(diam, spin, tumb, cfg),
    }
    tumble_ok = rec["tumbling"]["basis"] == "measured" and rec["tumbling"]["value"] in ("not_flagged", "tumbling", "possible")
    checks = {
        "diameter": rec["diameter_km"]["basis"] == "measured",
        "class": rec["spectral_class"]["basis"] == "measured",
        "spin": rec["spin_period_h"]["basis"] == "measured",
        "tumble": tumble_ok,
        "shape": bool(rec["shape_model"]["value"]),
        "orbit": (rec["orbit_condition_code"]["value"] or 99) <= cfg["data_quality"]["occ_good"],
        "albedo": rec["albedo"]["basis"] == "measured",
    }
    comps["data_quality"] = data_quality_score(checks, cfg)
    comp, comp_known, known = composite(comps, cfg)
    res_prior = comps["resource"] is None
    mine_prior = (rec["spin_period_h"]["value"] is None) or (tumb is None)
    res_p = resource_prior(cfg) if res_prior else comps["resource"]
    mine_p = mineability_score(diam, spin, tumb, cfg, use_priors=True)
    target = target_score(comps["reachability"], res_p, mine_p, cfg)
    priors_used = [n for n, u in (("resource", res_prior), ("mineability", mine_prior)) if u]
    rec["scores"] = {**comps, "composite": comp, "characterised": comp, "target": target,
                     "target_resource": res_p, "target_mineability": mine_p, "priors_used": priors_used,
                     "confidence": comps["data_quality"], "composite_known_only": comp_known, "weight_known": known,
                     "parts": {"size": size_score(diam, cfg), "spin": spin_score(spin, cfg),
                               "tumbling": tumble_score(tumb)}}
    rec["flags"] = _flags(rec, comps)


def _flags(rec, comps) -> list[str]:
    f = []
    if comps["resource"] is None:
        f.append("spectral class unknown" if rec["spectral_class"]["value"] is None else "spectral class unresolved")
    if rec["diameter_km"]["basis"] == "estimated":
        f.append("diameter estimated from H")
    if rec["spin_period_h"]["value"] is None:
        f.append("spin period unknown")
    if rec["tumbling"]["value"] is None:
        f.append("tumbling status unknown")
    if rec["tumbling"]["value"] == "tumbling":
        f.append("tumbler")
    if not rec["shape_model"]["value"]:
        f.append("no shape model")
    return f


def build_all(nhats_rows, sbdb_rows, lcdb_rows, damit, cfg) -> list[dict]:
    sb_idx = {r["pdes"]: r for r in sbdb_rows}
    lc_idx = index_lcdb(lcdb_rows)
    recs = []
    for nh in nhats_rows:
        des = nh["des"]
        n = _key_number(des)
        rec = build_record(des, nh, sb_idx.get(des), lc_idx.get(n) if n else None, damit)
        score_record(rec, cfg)
        recs.append(rec)
    for key, name in (("target", "rank_target"), ("characterised", "rank_char")):
        for i, r in enumerate(sorted(recs, key=lambda r: (-r["scores"][key], r["min_dv_kms"]["value"], r["designation"])), 1):
            r[name] = i
    for r in recs:
        r["rank"] = r["rank_target"]
    recs.sort(key=lambda r: r["rank"])
    # needs observation: nothing known about class or spin, big enough to matter, ranked by dv
    obs = [r for r in recs if r["spectral_class"]["value"] is None and r["spin_period_h"]["value"] is None
           and (r["scores"]["parts"]["size"] or 0) > 0]
    obs.sort(key=lambda r: (r["min_dv_kms"]["value"], r["designation"]))
    for r in recs:
        r["rank_obs"] = None
    for i, r in enumerate(obs, 1):
        r["rank_obs"] = i
    return recs
