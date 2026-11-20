import math

import pandas as pd
import pytest

from config import load_config
from indicators import cohen_kappa, diversity, pairwise_scores, grant_rate, herfindahl, relative_citations, route_precision, wilson_interval


def test_herfindahl_monopoly_is_one():
    assert herfindahl([10]) == pytest.approx(1.0)


def test_herfindahl_equal_shares_is_one_over_n():
    assert herfindahl([5, 5, 5, 5]) == pytest.approx(0.25)


def test_diversity_single_class_is_zero():
    assert diversity([3]) == pytest.approx(0.0)


def test_diversity_two_equal_classes_is_half():
    assert diversity([2, 2]) == pytest.approx(0.5)


def test_diversity_no_citations_is_nan():
    assert math.isnan(diversity([]))


def test_relative_citations_cohort_mean_is_one():
    df = pd.DataFrame({
        "cpc_subclass": ["C08L", "C08L", "C08G", "C08G"],
        "year": [2010, 2010, 2010, 2010],
        "fwd_cites_5y": [1, 3, 0, 0],
    })
    rel = relative_citations(df)
    assert rel.iloc[:2].tolist() == pytest.approx([0.5, 1.5])
    assert rel.iloc[2:].isna().all()          # cohort never cited: undefined, not zero


def test_grant_rate_ignores_families_too_young():
    families = pd.DataFrame({"year": [2010, 2010, 2024], "is_granted": [1, 0, 0]})
    try:
        rate = grant_rate(families, as_of_year=2025, min_age=5)
    except NotImplementedError:
        pytest.skip("grant_rate not implemented yet")
    assert rate == pytest.approx(0.5)         # the 2024 family is still pending


def test_grant_rate_counts_a_family_exactly_min_age_years_old():
    families = pd.DataFrame({"year": [2020, 2021], "is_granted": [1, 1]})
    assert grant_rate(families, as_of_year=2025, min_age=5) == pytest.approx(1.0)   # 2020 in, 2021 out
    assert math.isnan(grant_rate(families, as_of_year=2015, min_age=5))              # backtest at T = 2015


def test_grant_rate_is_nan_without_old_families():
    families = pd.DataFrame({"year": [2023, 2024], "is_granted": [1, 0]})
    assert math.isnan(grant_rate(families, as_of_year=2025, min_age=5))
    assert math.isnan(grant_rate(families.iloc[:0], as_of_year=2025, min_age=5))     # no rows at all


def test_cohen_kappa_corrects_for_chance():
    try:
        kappa = cohen_kappa([1, 1, 0, 0], [1, 0, 0, 0])
    except NotImplementedError:
        pytest.skip("cohen_kappa not implemented yet")
    assert kappa == pytest.approx(0.5)       # p_o = 0.75, p_e = 0.5*0.25 + 0.5*0.75 = 0.5
    assert cohen_kappa([1, 0, 1, 0], [1, 0, 1, 0]) == pytest.approx(1.0)


def test_pairwise_scores_count_pairs_of_names():
    gold = ["a", "a", "a", "b"]
    assert pairwise_scores(gold, gold)["f1"] == pytest.approx(1.0)
    scores = pairwise_scores(gold, ["x", "x", "y", "y"])   # merges 1 right pair (a,a) and 1 wrong (a,b)
    assert scores["precision"] == pytest.approx(0.5)
    assert scores["recall"] == pytest.approx(1 / 3)      # 3 pairs inside group a, 1 found


def test_config_is_consistent():
    cfg = load_config()
    assert cfg["env"] in ("TEST", "PROD")
    assert cfg["years"]["min"] < cfg["years"]["last_complete"] <= cfg["years"]["max"]
    assert cfg["cpc_core"] and cfg["cpc_broad"]
    assert all(" " not in code for code in cfg["cpc_core"] + cfg["cpc_broad"])
    assert not set(cfg["cpc_core"]) & set(cfg["cpc_broad"])     # a code is either specific or not


def test_wilson_interval_contains_p_and_stays_in_bounds():
    low, high = wilson_interval(10, 10)
    assert low > 0.6 and high == pytest.approx(1.0)
    low, high = wilson_interval(5, 10)
    assert low < 0.5 < high


def test_route_precision_weights_routes_by_size():
    labelled = pd.DataFrame({
        "route": ["core"] * 4 + ["keyword"] * 4,
        "is_bioplastic": [1, 1, 1, 1, 1, 0, 0, 0],
    })
    sizes = pd.Series({"core": 900, "keyword": 100})
    table = route_precision(labelled, sizes)
    assert table.loc["core", "precision"] == pytest.approx(1.0)
    assert table.loc["keyword", "precision"] == pytest.approx(0.25)
    assert table.loc["all", "precision"] == pytest.approx(0.9 * 1.0 + 0.1 * 0.25)


def test_route_precision_gives_the_overall_figure_an_interval():
    labelled = pd.DataFrame({"route": ["core"] * 23 + ["broad"] * 36 + ["keyword"] * 33,
                             "is_bioplastic": [1] * 15 + [0] * 8 + [1] * 22 + [0] * 14 + [1] * 28 + [0] * 5})
    sizes = pd.Series({"core": 38596, "broad": 7375, "keyword": 32248})
    row = route_precision(labelled, sizes).loc["all"]
    assert round(row["precision"], 3) == 0.729               # the v3 figure in docs/sector_query.md
    assert 0.60 < row["ci_low"] < 0.64 and 0.82 < row["ci_high"] < 0.86
