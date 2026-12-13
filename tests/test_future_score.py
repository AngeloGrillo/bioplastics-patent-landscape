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
    families["is_granted"] = [1 if a == "GROWER" else y % 2 for a, y in fam]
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


def test_value_counts_citations_after_T_within_the_window_only(cfg):
    """Family 1 (2010) is cited in 2010 (known at T, left out), 2012 and 2014 (counted) and 2016 (after
    its 5 years); family 2 (2010) only in 2010; family 3 (2007) is older than the recent families."""
    cfg["future_score"] = dict(cfg["future_score"], horizon=5, recent_years=3)
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3], "year": [2010, 2010, 2007]})
    cpc = pd.DataFrame({"docdb_family_id": [1, 2, 3], "subclass": "C08L", "main_group": "C08L67"})
    cites = pd.DataFrame({"docdb_family_id": [1, 1, 1, 1, 2, 3], "citing_family_id": [7, 8, 9, 10, 11, 12],
                          "citing_year": [2010, 2012, 2014, 2016, 2010, 2012]})
    value = fs.value_after(2010, families, cites, cpc, cfg)
    assert list(value.index) == [1, 2]                       # family 3 is not a recent family
    assert value[1] > value[2]                                # 2 after-T citations against 0
    assert fs.value_after(2010, families, cites[cites["citing_year"] > 2010], cpc, cfg).equals(value)


def test_hot_fields_rewards_early_entry_in_groups_that_take_off():
    """Group G1 takes off in 2008-2010 (OTHERS file there a lot), G2 and G3 stay flat. EARLY files in G1 from
    2004, LATE enters G1 only in 2010, FLAT files in G2. Chinese families do not count: CN_BOOM's 2008-2010
    filings in G2, first filed in CN, do not make G2 hot."""
    fam_rows = []
    for y in range(2004, 2011):
        fam_rows += [("EARLY", y, "G1", "US"), ("FLAT", y, "G2", "US")]
        fam_rows += [("OTHERS", y, "G1", "EP")] * (1 if y < 2008 else 6) + [("OTHERS", y, "G2", "EP")]
        fam_rows += [("OTHERS", y, "G3", "EP")] * 4 + [("CN_BOOM", y, "G2", "CN")] * (0 if y < 2008 else 6)
    fam_rows += [("LATE", 2010, "G1", "US")]
    fam = pd.DataFrame({"docdb_family_id": range(1, len(fam_rows) + 1), "year": [r[1] for r in fam_rows],
                        "first_office": [r[3] for r in fam_rows]})
    cpc = pd.DataFrame({"docdb_family_id": fam["docdb_family_id"], "main_group": [r[2] for r in fam_rows]})
    rows = pd.DataFrame({"applicant": [r[0] for r in fam_rows], "docdb_family_id": fam["docdb_family_id"],
                         "year": fam["year"]})
    hot = fs.hot_fields(rows, fam, cpc, (2008, 2010), (2005, 2007))
    assert hot["EARLY"] > hot["LATE"] > 0
    assert hot["FLAT"] == 0                                   # G2 grows no faster than the sector outside CN
    with_cn = fs.hot_fields(rows, fam.drop(columns="first_office"), cpc, (2008, 2010), (2005, 2007))
    assert with_cn["FLAT"] > 0                                # counting CN, G2 would look hot


def test_kickoff_outcomes_count_grants_and_offices_entered_after_T(cfg):
    """T = 2010. Families 1, 2 and 4 (2010) share a cohort; 3 (2007) is older than the recent families.
    Family 1 is granted and enters JP in 2012 and US in 2014 (counted), KR in 2009 (known at T) and CN in
    2016 (after its 5 years); family 4 enters US in 2013; family 2 enters nothing after T. WO never counts."""
    cfg["future_score"] = dict(cfg["future_score"], horizon=5, recent_years=3)
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4], "year": [2010, 2010, 2007, 2010],
                             "is_granted": [1, 0, 1, 0]})
    cpc = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4], "subclass": "C08L", "main_group": "C08L67"})
    offices = pd.DataFrame({"docdb_family_id": [1, 1, 1, 1, 1, 1, 2, 2, 3, 4, 4],
                            "appln_auth": ["EP", "WO", "JP", "US", "KR", "CN", "EP", "WO", "JP", "EP", "US"],
                            "first_filing": ["2010-03-01", "2011-02-01", "2012-09-01", "2014-01-01", "2009-05-01",
                                             "2016-01-01", "2010-03-01", "2011-01-01", "2012-01-01",
                                             "2010-04-01", "2013-01-01"]})
    out = fs.kickoff_outcomes_after(2010, families, offices, cpc, cfg)
    assert sorted(out["grants"].index) == [1, 2, 4]                  # family 3 is not a recent family
    assert out["grants"][1] > out["grants"][2] == out["grants"][4] == 0
    # offices after T: 2, 0, 1 (mean 1), so relative to the cohort 2, 0, 1; KR or CN counted would change it
    assert out["family_growth"].to_dict() == {1: 2.0, 2: 0.0, 4: 1.0}


def test_compare_gap_is_zero_against_itself():
    firms = pd.DataFrame({"T": [2010] * 6, "past_impact": [1, 2, 3, 4, 5, 6.0], "outcome": [1, 3, 2, 5, 4, 6.0]})
    firms = firms.assign(future_score=firms["past_impact"], growth=firms["outcome"], impact=firms["outcome"])
    gaps = fs.compare(firms, candidates=("future_score",), n=20, seed=1)
    assert gaps["gap"].eq(0).all() and gaps["low"].eq(0).all() and gaps["high"].eq(0).all()


def test_compare_resamples_firms_across_T_together():
    """The same firms at three T's are one sample, not three: the pooled interval is as wide as one T's."""
    rng = np.random.default_rng(0)
    one = pd.DataFrame({"past_impact": rng.normal(size=40), "future_score": rng.normal(size=40),
                        "growth": rng.normal(size=40)}, index=[f"F{i}" for i in range(40)])
    one = one.assign(impact=one["growth"], outcome=one["growth"])
    firms = pd.concat([one.assign(T=T) for T in (2013, 2015, 2017)])
    gaps = fs.compare(firms, candidates=("future_score",), n=200, seed=1)
    g = gaps[gaps["outcome"].eq("growth")].set_index("T")
    assert g.loc["mean", "low"] == pytest.approx(g.loc[2013, "low"])
    assert g.loc["mean", "high"] == pytest.approx(g.loc[2013, "high"])


def test_hit_rate_and_learned_weights():
    pred = pd.Series([5, 4, 3, 2, 1], index=list("abcde"), dtype=float)
    assert fs.hit_rate(pred, pred, 0.4) == 1.0
    assert fs.hit_rate(pred, -pred, 0.4) == 0.0
    pct = pd.DataFrame({"x": [0.1, 0.3, 0.5, 0.7, 0.9], "y": [0.9, 0.7, 0.5, 0.3, 0.1]})
    w = fs.learned_weights(pct, pct["x"])
    assert w["x"] == pytest.approx(1.0) and w["y"] == 0.0      # weights are never negative



def test_hit_rate_invariant_to_order_for_predictor_cutoff_ties():
    """Six tied predictions compete for two places: no arbitrary row-order selection."""
    names = list("ABCDEFGHIJ")
    pred = pd.Series([1.] * 6 + [0.] * 4, index=names)
    real = pd.Series([1. if x in ("A", "F") else 0. for x in names], index=names)
    # With uniform tie resolution, each of A and F has 2/6 inclusion probability.
    expected = 1 / 3
    assert fs.hit_rate(pred, real, 0.2) == pytest.approx(expected)
    for order in (names[::-1], names[3:] + names[:3]):
        assert fs.hit_rate(pred.loc[order], real.loc[order], 0.2) == pytest.approx(expected)


def test_hit_rate_expected_overlap_when_both_top_k_cutoffs_are_tied():
    pred = pd.Series([5., 4., 4., 0.], index=list("ABCD"))
    real = pd.Series([5., 4., 4., 0.], index=list("ABCD"))
    # A always makes both lists; B and C each enter each list with 0.5 probability.
    # Expected intersection = 1 + .25 + .25 = 1.5, divided by k=2.
    assert fs.hit_rate(pred, real, 0.5) == pytest.approx(0.75)


def test_hit_rate_missing_values_do_not_change_top_share_denominator():
    pred = pd.Series([2., 1., 0., np.nan, 3.], index=list("ABCDE"))
    real = pd.Series([2., 0., 1., 5., np.nan], index=list("ABCDE"))
    assert fs.hit_rate(pred, real, 0.34) == pytest.approx(1.0)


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
    assert "value" in set(gaps["outcome"]) and "spearman_value" in metrics
    assert {"grants", "family_growth"} <= set(gaps["outcome"]) and "spearman_family_growth" in metrics
    assert (gaps["low"].dropna() <= gaps["high"].dropna()).all()
    pd.testing.assert_frame_equal(gaps, fs.compare(firms, n=50, seed=1))      # same seed, same intervals
    step3 = pd.DataFrame({"is_client": [False, False, True]}, index=["GROWER", "FLAT", "THIRD"])
    cfg["years"] = dict(cfg["years"], last_complete=2014)
    live = fs.live_score(d, cfg, flags, step3)
    assert live.index[0] == "GROWER" and live.index[-1] == "THIRD"
    assert np.isnan(live.loc["THIRD", "rank"])

def test_family_values_give_the_signals_of_signals_at(cfg):
    """The Step 5 bootstrap starts from the same numbers as the live score: no resampling, same seven signals."""
    d = make_data()
    d["families"]["science"] = [0.3 + 0.01 * (i % 7) for i in range(len(d["families"]))]   # closeness to papers
    rows = fs.firm_rows(d["applicants"], cfg)
    flags = {"novel": fs.novel_families(d["cpc"], d["families"]), "global": fs.global_families(d["offices"], d["families"])}
    for T in (2010, 2012):
        sig = fs.signals_at(T, rows, d["families"], d["cpc"], flags, d["forward_citations"], cfg)
        fv = fs.family_values_at(T, rows, d["families"], d["cpc"], flags, d["forward_citations"], cfg)
        cols = ["year", "share", "novel", "originality", "early", "global", "hot", "science"]
        for firm, g in fv.groupby("applicant"):
            got = fs.signals_of({c: g[c].to_numpy(dtype=float) for c in cols}, T, cfg)
            for name, value in zip(fs.SIGNALS, got):
                assert value == pytest.approx(sig.loc[firm, name], nan_ok=True), (T, firm, name)


def test_family_values_keep_hot_fields_when_groups_take_off(cfg):
    """Same check on data where hot fields is above zero (the data of the hot fields test)."""
    fam_rows = []
    for y in range(2004, 2011):
        fam_rows += [("EARLY", y, "G1", "US"), ("FLAT", y, "G2", "US")]
        fam_rows += [("OTHERS", y, "G1", "EP")] * (1 if y < 2008 else 6) + [("OTHERS", y, "G2", "EP")]
    fam_rows += [("LATE", 2010, "G1", "US")]
    families = pd.DataFrame({"docdb_family_id": range(1, len(fam_rows) + 1), "year": [r[1] for r in fam_rows],
                             "first_office": [r[3] for r in fam_rows]})
    cpc = pd.DataFrame({"docdb_family_id": families["docdb_family_id"], "main_group": [r[2] for r in fam_rows],
                        "subclass": "C08L"})
    applicants = pd.DataFrame({"docdb_family_id": families["docdb_family_id"], "applicant": [r[0] for r in fam_rows],
                               "type": "firm", "is_client": False, "share": 1.0})
    offices = pd.DataFrame({"docdb_family_id": families["docdb_family_id"], "appln_auth": "WO",
                            "first_filing": [f"{r[1]}-06-01" for r in fam_rows]})
    citations = pd.DataFrame({"docdb_family_id": [1, 3], "citing_family_id": 99, "citing_year": [2005, 2006]})
    rows = fs.firm_rows(applicants, cfg)
    flags = {"novel": fs.novel_families(cpc, families), "global": fs.global_families(offices, families)}
    sig = fs.signals_at(2010, rows, families, cpc, flags, citations, cfg)
    assert sig.loc["EARLY", "hot_fields"] > sig.loc["LATE", "hot_fields"] > 0
    fv = fs.family_values_at(2010, rows, families, cpc, flags, citations, cfg)
    cols = ["year", "share", "novel", "originality", "early", "global", "hot", "science"]
    for firm, g in fv.groupby("applicant"):
        got = fs.signals_of({c: g[c].to_numpy(dtype=float) for c in cols}, 2010, cfg)
        for name, value in zip(fs.SIGNALS, got):
            assert value == pytest.approx(sig.loc[firm, name], nan_ok=True), (firm, name)


def test_a_signal_at_weight_zero_is_not_counted_as_scored():
    weights = {s: 1 for s in fs.SIGNALS} | {"science": 0}
    assert fs.scored_signals(weights) == [s for s in fs.SIGNALS if s != "science"]
    assert fs.scored_signals({}) == list(fs.SIGNALS)
