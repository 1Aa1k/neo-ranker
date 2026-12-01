"""Pure scoring functions. Each returns a 0-1 float, or None when the inputs
needed are missing (a missing input is never replaced by a guess)."""
from __future__ import annotations

import math
import tomllib
from importlib import resources
from pathlib import Path


def load_config(path: str | Path | None = None) -> dict:
    if path is None:
        raw = resources.files("neo_ranker").joinpath("config.toml").read_bytes()
    else:
        raw = Path(path).read_bytes()
    cfg = tomllib.loads(raw.decode())
    validate_config(cfg)
    return cfg


def validate_config(cfg: dict) -> None:
    w = cfg["weights"]
    if any(v < 0 for v in w.values()) or sum(w.values()) <= 0:
        raise ValueError("weights must be non-negative with a positive sum")
    r = cfg["reachability"]
    if not r["dv_best"] < r["dv_worst"]:
        raise ValueError("dv_best must be < dv_worst")
    m = cfg["mineability"]
    if not m["d_zero_lo"] < m["d_full_lo"] <= m["d_full_hi"] < m["d_zero_hi"]:
        raise ValueError("diameter band thresholds out of order")
    p = cfg["priors"]
    if not 0 <= p["mix_carbonaceous"] + p["mix_metal"] <= 1:
        raise ValueError("prior taxonomic mix must sum to <= 1")
    if not m["spin_barrier_h"] < m["spin_good_lo_h"] <= m["spin_good_hi_h"] < m["spin_slow_h"]:
        raise ValueError("spin thresholds out of order")


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def reachability_score(min_dv_kms: float | None, cfg: dict) -> float | None:
    if min_dv_kms is None:
        return None
    r = cfg["reachability"]
    return _clamp01((r["dv_worst"] - min_dv_kms) / (r["dv_worst"] - r["dv_best"]))


def size_score(diameter_km: float | None, cfg: dict) -> float | None:
    if diameter_km is None or diameter_km <= 0:
        return None
    m = cfg["mineability"]
    lg = math.log10(diameter_km)
    z_lo, f_lo, f_hi, z_hi = (math.log10(m[k]) for k in ("d_zero_lo", "d_full_lo", "d_full_hi", "d_zero_hi"))
    if lg < f_lo:
        return _clamp01((lg - z_lo) / (f_lo - z_lo))
    if lg > f_hi:
        return _clamp01((z_hi - lg) / (z_hi - f_hi))
    return 1.0


def spin_score(period_h: float | None, cfg: dict) -> float | None:
    if period_h is None or period_h <= 0:
        return None
    m = cfg["mineability"]
    p = period_h
    if p < m["spin_barrier_h"]:
        return m["spin_fast_score"]
    if p < m["spin_good_lo_h"]:
        t = (p - m["spin_barrier_h"]) / (m["spin_good_lo_h"] - m["spin_barrier_h"])
        return m["spin_fast_score"] + t * (1.0 - m["spin_fast_score"])
    if p <= m["spin_good_hi_h"]:
        return 1.0
    if p >= m["spin_slow_h"]:
        return m["spin_slow_floor"]
    t = (p - m["spin_good_hi_h"]) / (m["spin_slow_h"] - m["spin_good_hi_h"])
    return 1.0 - t * (1.0 - m["spin_slow_floor"])


TUMBLE_SCORES = {"tumbling": 0.0, "possible": 0.3, "not_flagged": 1.0}


def tumble_score(state: str | None) -> float | None:
    return TUMBLE_SCORES.get(state) if state else None


def resource_score(group: str | None, cfg: dict) -> float | None:
    if group is None:
        return None
    return cfg["resource"].get(group)


def weighted_mean(parts: dict[str, tuple[float | None, float]]) -> float | None:
    """Weighted mean over the parts whose score is known; None if none are."""
    num = den = 0.0
    for score, w in parts.values():
        if score is not None and w > 0:
            num += score * w
            den += w
    return num / den if den > 0 else None


def mineability_score(diameter_km, period_h, tumble_state, cfg: dict, use_priors: bool = False) -> float | None:
    """Mean of the known sub-scores. With use_priors, unknown spin/tumbling take the
    neutral priors from config (best-target rank only)."""
    m = cfg["mineability"]
    spin, tumb = spin_score(period_h, cfg), tumble_score(tumble_state)
    if use_priors:
        spin = cfg["priors"]["spin"] if spin is None else spin
        tumb = cfg["priors"]["tumbling"] if tumb is None else tumb
    return weighted_mean({
        "size": (size_score(diameter_km, cfg), m["w_size"]),
        "spin": (spin, m["w_spin"]),
        "tumbling": (tumb, m["w_tumbling"]),
    })


def resource_prior(cfg: dict) -> float:
    """Expected resource score of an unclassified NEO under the population mix."""
    p, r = cfg["priors"], cfg["resource"]
    rest = 1.0 - p["mix_carbonaceous"] - p["mix_metal"]
    return p["mix_carbonaceous"] * r["carbonaceous"] + p["mix_metal"] * r["metal"] + rest * r["stony"]


TARGET_KEYS = ("reachability", "resource", "mineability")


def target_score(reach, resource, mineability, cfg: dict) -> float | None:
    """'Best target' score: weighted mean of reachability/resource/mineability only.
    Callers pass prior-filled resource and mineability; data quality is excluded
    because it describes our knowledge, not the rock."""
    w = cfg["weights"]
    return weighted_mean({"reachability": (reach, w["reachability"]),
                          "resource": (resource, w["resource"]),
                          "mineability": (mineability, w["mineability"])})


def data_quality_score(checks: dict[str, bool], cfg: dict) -> float:
    """checks: keys diameter,class,spin,tumble,shape,orbit,albedo -> measured?"""
    d = cfg["data_quality"]
    total = sum(d[f"w_{k}"] for k in checks)
    got = sum(d[f"w_{k}"] for k, ok in checks.items() if ok)
    return got / total


def composite(components: dict[str, float | None], cfg: dict) -> tuple[float, float | None, float]:
    """Returns (score, score_known_only, weight_known).

    score: weighted sum where a missing component contributes 0 (a conservative
    lower bound, NOT a guess at the value: the object cannot rank above what is
    actually known about it). score_known_only: weighted mean over known
    components only. weight_known: share of total weight that was known."""
    w = cfg["weights"]
    total = sum(w.values())
    known_w = sum(w[k] for k in w if components.get(k) is not None)
    lower = sum(w[k] * components[k] for k in w if components.get(k) is not None) / total
    parts = {k: (components.get(k), w[k]) for k in w}
    return lower, weighted_mean(parts), known_w / total
