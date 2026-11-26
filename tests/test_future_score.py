import importlib

import numpy as np
import pandas as pd
import pytest

from config import load_config

fs = importlib.import_module("05_future_score")


@pytest.fixture
def cfg():
    cfg = load_config()
    cfg["future_score"] = dict(cfg["future_score"], backtest_years=[2010, 2011], horizon=3, min_families=1)
    return cfg


def make_data():
    """Two firms over 2004-2014: GROWER files more and more abroad, FLAT the same few at home."""
    years = list(range(2004, 2015))
    fam = []
    for y in years:
        fam += [("GROWER", y)] * (1 + (y - 2004) // 3) + [("FLAT", y), ("THIRD", y)] + [("SHRINKER", y)] * (y < 2010)
    families = pd.DataFrame({"docdb_family_id": range(1, len(fam) + 1), "year": [y for _, y in fam]})
    families["originality"] = [0.8 if a == "GROWER" else 0.2 for a, _ in fam]
    families["first_office"] = ["US" if a == "GROWER" else "CN" for a, _ in fam]
    families["fwd_cites"] = [3 if a == "GROWER" else 1 for a, _ in fam]          # citations to date
    applicants = pd.DataFrame({"docdb_family_id": families["docdb_family_id"], "applicant": [a for a, _ in fam],
                               "type": "firm", "is_client": False, "share": 1.0})
    cpc = pd.DataFrame({"docdb_family_id": families["docdb_family_id"],
                        "subclass": ["C08L" if a != "GROWER" else "C08G" for a, _ in fam],
                        "main_group": ["C08L67" if a != "GROWER" else "C08G63" for a, _ in fam]})
    offices = pd.DataFrame({"docdb_family_id": families["docdb_family_id"],
                            "appln_auth": ["CN" if a == "FLAT" else "WO" for a, _ in fam],
                            "first_filing": [f"{y}-06-01" for _, y in fam]})
    grower = families.loc[applicants["applicant"].eq("GROWER"), ["docdb_family_id", "year"]]
    citations = pd.DataFrame({"docdb_family_id": grower["docdb_family_id"], "citing_family_id": 9999,
                              "citing_year": grower["year"] + 1})
    return {"families": families, "applicants": applicants, "cpc": cpc, "offices": offices,
            "forward_citations": citations}


def test_novel_pairs_are_new_only_the_first_year():
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4], "year": [2010, 2010, 2011, 2011]})
    cpc = pd.DataFrame({"docdb_family_id": [1, 1, 2, 2, 3, 3, 4, 4],
                        "main_group": ["A", "B", "A", "B", "A", "B", "A", "C"]})
    novel = fs.novel_families(cpc, families)
    assert novel.tolist() == [1.0, 1.0, 0.0, 1.0]          # A-B new in 2010 (both), seen by 2011; A-C new


def test_global_intent_counts_wo_or_two_offices_within_a_year():
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4], "year": [2010] * 4})
    offices = pd.DataFrame({"docdb_family_id": [1, 2, 2, 3, 3, 4],
                            "appln_auth": ["WO", "CN", "US", "CN", "US", "JP"],
                            "first_filing": ["2010-05-01", "2010-01-01", "2011-12-31", "2010-01-01", "2013-01-01",
                                             "2010-01-01"]})
    assert fs.global_families(offices, families).tolist() == [1.0, 1.0, 0.0, 0.0]   # 3: US too late


def test_citations_after_T_are_not_known_at_T():
    families = pd.DataFrame({"docdb_family_id": [1], "year": [2010]})
    cites = pd.DataFrame({"docdb_family_id": [1, 1, 1], "citing_family_id": [7, 8, 9], "citing_year": [2010, 2012, 2015]})
    assert fs.citations_known(cites, families, T=2012)[1] == 2
    assert fs.citations_known(cites, families, T=2015, window=2)[1] == 2   # 2015 is 5 years after


def test_signals_use_data_up_to_T_only(cfg):
    d = make_data()
    rows = fs.firm_rows(d["applicants"], cfg)
    flags = {"novel": fs.novel_families(d["cpc"], d["families"]), "global": fs.global_families(d["offices"], d["families"])}
    sig = fs.signals_at(2010, rows, d["families"], d["cpc"], flags, d["forward_citations"], cfg)
    later = d["families"].assign(year=d["families"]["year"].where(d["families"]["year"] <= 2010, 2030))
    sig_later = fs.signals_at(2010, rows, later, d["cpc"], flags, d["forward_citations"], cfg)
    pd.testing.assert_frame_equal(sig, sig_later)            # moving post-T families changes nothing
    assert sig.loc["GROWER", "momentum"] > sig.loc["FLAT", "momentum"]
    assert sig.loc["GROWER", "global_intent"] == 1 and sig.loc["FLAT", "global_intent"] == 0
    assert sig.loc["SHRINKER", "momentum"] < 0
    assert sig.loc["GROWER", "originality"] == pytest.approx(0.8)


def test_compare_gap_is_zero_against_itself():
    firms = pd.DataFrame({"T": [2010] * 6, "past_impact": [1, 2, 3, 4, 5, 6.0], "outcome": [1, 3, 2, 5, 4, 6.0]})
    firms = firms.assign(future_score=firms["past_impact"], growth=firms["outcome"], impact=firms["outcome"])
    gaps = fs.compare(firms, candidates=("future_score",), n=20, seed=1)
    assert gaps["gap"].eq(0).all() and gaps["low"].eq(0).all() and gaps["high"].eq(0).all()


def test_hit_rate_and_learned_weights():
    pred = pd.Series([5, 4, 3, 2, 1], index=list("abcde"), dtype=float)
    assert fs.hit_rate(pred, pred, 0.4) == 1.0
    assert fs.hit_rate(pred, -pred, 0.4) == 0.0
    pct = pd.DataFrame({"x": [0.1, 0.3, 0.5, 0.7, 0.9], "y": [0.9, 0.7, 0.5, 0.3, 0.1]})
    w = fs.learned_weights(pct, pct["x"])
    assert w["x"] == pytest.approx(1.0) and w["y"] == 0.0      # weights are never negative


def test_backtest_and_live_score_run_end_to_end(cfg):
    d = make_data()
    flags = {"novel": fs.novel_families(d["cpc"], d["families"]), "global": fs.global_families(d["offices"], d["families"])}
    metrics, firms = fs.backtest(d, cfg, flags)
    assert set(metrics["T"]) == {2010, 2011, "mean"}
    assert {"past_plus", "past_impact", "size"} <= set(firms.columns)
    assert "future_score_learned" in set(metrics.loc[metrics["T"] == 2011, "predictor"])   # learned on 2010 only
    score_row = metrics[(metrics["T"] == 2010) & (metrics["predictor"] == "future_score")].iloc[0]
    assert score_row["spearman_growth"] > 0                    # GROWER keeps growing and scores higher
    gaps = fs.compare(firms, n=50, seed=1)
    assert set(gaps["candidate"]) == {"future_score", "past_plus", "future_score_learned"}
    assert (gaps["low"].dropna() <= gaps["high"].dropna()).all()
    pd.testing.assert_frame_equal(gaps, fs.compare(firms, n=50, seed=1))      # same seed, same intervals
    step3 = pd.DataFrame({"is_client": [False, False, True]}, index=["GROWER", "FLAT", "THIRD"])
    cfg["years"] = dict(cfg["years"], last_complete=2014)
    live = fs.live_score(d, cfg, flags, step3)
    assert live.index[0] == "GROWER" and live.index[-1] == "THIRD"
    assert np.isnan(live.loc["THIRD", "rank"])
