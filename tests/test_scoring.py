import pytest

from neo_ranker import scoring
from neo_ranker.scoring import load_config

CFG = load_config()


def test_reachability_is_one_at_or_below_best_dv():
    assert scoring.reachability_score(CFG["reachability"]["dv_best"] - 1, CFG) == 1.0


def test_reachability_is_zero_at_or_above_worst_dv():
    assert scoring.reachability_score(CFG["reachability"]["dv_worst"] + 1, CFG) == 0.0


def test_reachability_falls_as_dv_rises():
    assert scoring.reachability_score(5, CFG) > scoring.reachability_score(7, CFG)


def test_reachability_missing_dv_is_none_not_zero():
    assert scoring.reachability_score(None, CFG) is None


@pytest.mark.parametrize("d,expected", [(0.5, 1.0), (0.05, 1.0), (1.0, 1.0)])
def test_size_inside_band_scores_one(d, expected):
    assert scoring.size_score(d, CFG) == expected


def test_size_tiny_and_huge_score_low():
    assert scoring.size_score(0.005, CFG) == 0.0
    assert scoring.size_score(20, CFG) == 0.0


def test_size_unknown_is_none():
    assert scoring.size_score(None, CFG) is None


def test_spin_below_barrier_is_penalised():
    assert scoring.spin_score(1.0, CFG) == CFG["mineability"]["spin_fast_score"]


def test_spin_comfortable_range_scores_one():
    assert scoring.spin_score(10, CFG) == 1.0


def test_spin_very_slow_is_floored_not_zero():
    assert scoring.spin_score(5000, CFG) == CFG["mineability"]["spin_slow_floor"]


def test_tumbler_scores_below_non_tumbler():
    assert scoring.tumble_score("tumbling") < scoring.tumble_score("not_flagged")


def test_unknown_resource_group_is_none():
    assert scoring.resource_score(None, CFG) is None


def test_carbonaceous_outranks_stony_for_resource():
    assert scoring.resource_score("carbonaceous", CFG) > scoring.resource_score("stony", CFG)


def test_mineability_renormalises_over_known_parts():
    only_size = scoring.mineability_score(0.5, None, None, CFG)
    assert only_size == 1.0


def test_mineability_all_unknown_is_none():
    assert scoring.mineability_score(None, None, None, CFG) is None


def test_composite_missing_component_lowers_score_but_not_known_mean():
    full = {"reachability": 1.0, "resource": 1.0, "mineability": 1.0, "data_quality": 1.0}
    gap = {**full, "resource": None}
    low_full, _, kw_full = scoring.composite(full, CFG)
    low_gap, mean_gap, kw_gap = scoring.composite(gap, CFG)
    assert low_full == pytest.approx(1.0) and kw_full == pytest.approx(1.0)
    assert low_gap < low_full
    assert mean_gap == pytest.approx(1.0)
    assert kw_gap == pytest.approx(1 - CFG["weights"]["resource"] / sum(CFG["weights"].values()))


def test_data_quality_counts_only_passed_checks():
    checks = {"diameter": True, "class": False, "spin": False, "tumble": False,
              "shape": False, "orbit": False, "albedo": False}
    assert scoring.data_quality_score(checks, CFG) == pytest.approx(0.2 / 1.0)


def test_config_with_inverted_dv_thresholds_is_rejected():
    bad = {**CFG, "reachability": {"dv_best": 9, "dv_worst": 3}}
    with pytest.raises(ValueError):
        scoring.validate_config(bad)


def test_resource_prior_is_population_expectation_between_classes():
    p = scoring.resource_prior(CFG)
    assert CFG["resource"]["stony"] < p < CFG["resource"]["carbonaceous"]


def test_target_score_unknown_class_gets_prior_not_zero():
    prior = scoring.resource_prior(CFG)
    with_prior = scoring.target_score(0.8, prior, 0.5, CFG)
    as_zero = scoring.target_score(0.8, 0.0, 0.5, CFG)
    assert with_prior > as_zero


def test_mineability_priors_only_when_asked():
    assert scoring.mineability_score(0.1, None, None, CFG) == scoring.mineability_score(0.1, None, None, CFG, use_priors=False)
    with_p = scoring.mineability_score(0.1, None, None, CFG, use_priors=True)
    assert with_p is not None
