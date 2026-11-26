import importlib

import numpy as np
import pandas as pd
import pytest

from config import load_config

landscape = importlib.import_module("03_landscape")


@pytest.fixture
def cfg():
    cfg = load_config()
    cfg["years"].update(min=2010, max=2015, truncated=1, last_complete=2014)
    cfg["split_year"] = 2012
    cfg["cpc_break_year"] = 2013
    cfg["segments"] = {"seg_a": {}, "seg_b": {}}
    return cfg


@pytest.fixture
def data():
    families = pd.DataFrame({
        "docdb_family_id": [1, 2, 3, 4, 5, 6],
        "year": [2010, 2010, 2012, 2014, 2014, 2015],
        "route": ["core", "broad", "core", "keyword", "core", "core"],
        "is_granted": [1, 0, 1, 0, 0, 0],
        "n_offices": [3, 1, 2, 1, 1, 1],
        "family_size": [5, 1, 4, 1, 2, 1],
    })
    applicants = pd.DataFrame({
        "docdb_family_id": [1, 1, 2, 3, 4, 5, 6],
        "applicant": ["A", "B", "C", "D", "E", "F", "G"],
        "type": ["firm", "university", "firm", "firm", "individual", "university", "firm"],
        "ctry": ["CN", "JP", "US", "CN", "CN", None, "CN"],
        "share": [0.5, 0.5, 1, 1, 1, 1, 1],
    })
    segments = pd.DataFrame({
        "docdb_family_id": [1, 1, 2, 3, 5, 6],
        "segment": ["seg_a", "seg_b", "seg_a", "seg_a", "seg_b", "seg_a"],
        "route": ["core", "core", "broad", "core", "core", "core"],
    })
    cpc = pd.DataFrame({
        "docdb_family_id": [1, 1, 1, 2, 3, 4, 5, 6],
        "cpc": ["C08L67/04", "C08L3/02", "A61L27/58", "C08L3/02", "C08G63/08", "B65D65/466", "C08L67/04", "C08L1/02"],
    })
    cpc["subclass"] = cpc["cpc"].str[:4]
    return {"families": families, "applicants": applicants, "segments": segments, "cpc": cpc}


def test_cagr():
    s = pd.Series({2010: 100, 2012: 121})
    assert landscape.cagr(s, 2010, 2012) == pytest.approx(0.10)
    assert np.isnan(landscape.cagr(s, 2010, 2011))      # a year with no family: undefined, not -100%


def test_trend():
    s = pd.Series({2016: 100, 2017: 110, 2018: 121, 2019: 133.1})
    assert landscape.trend(s, 2016, 2019) == pytest.approx(0.10)
    odd_end = s.copy()
    odd_end[2019] = 200                              # one odd end year moves the CAGR far more than the trend
    assert abs(landscape.trend(odd_end, 2016, 2019) - 0.10) < abs(landscape.cagr(odd_end, 2016, 2019) - 0.10)
    assert np.isnan(landscape.trend(pd.Series({2016: 5, 2017: 0, 2018: 7}), 2016, 2018))   # fewer than 3 years


def test_volume_splits_china_fractionally(cfg, data):
    v = landscape.volume_by_year(data["families"], data["applicants"], cfg)
    assert v.loc[2010, "families"] == 2 and v.loc[2010, "china"] == 0.5 and v.loc[2010, "rest"] == 1.5
    assert v.loc[2011, "families"] == 0
    assert v["truncated"].tolist() == [False] * 5 + [True]
    assert v.loc[2014, ["route_core", "route_keyword"]].tolist() == [1, 1]


def test_growth_rates_leave_out_truncated_years(cfg, data):
    v = landscape.volume_by_year(data["families"], data["applicants"], cfg)
    g = landscape.growth_rates(v, cfg)
    assert list(g.index) == ["2010-2014", "2010-2011", "2012-2014", "2013-2014"]
    assert g.loc["2010-2014", "cagr_families_pct"] == pytest.approx(0.0)      # 2 families in 2010 and in 2014
    assert v.loc[2014, "unknown_country"] == 1 and v.loc[2014, "rest_known"] == 0


def test_cpc_weights_each_family_once(cfg, data):
    pairs = landscape.cpc_subclass_shares(data["cpc"], data["families"])
    assert pairs.groupby("docdb_family_id")["weight"].sum().tolist() == pytest.approx([1] * 6)
    mix = landscape.cpc_mix(data["cpc"], data["families"], cfg, top=2)
    assert list(mix.columns) == ["C08L", "B65D", "other"]                    # B65D and C08G tie: A-Z
    assert mix.sum(axis=1).tolist() == pytest.approx([2, 0, 1, 0, 2, 1])
    top = landscape.top_subclasses(data["cpc"], data["families"], cfg)
    assert top.loc["C08L", "families_any"] == 3                                # families 1, 2, 5 (6 is truncated)
    assert top.filter(like="share_2010").sum().item() == pytest.approx(100)
    assert top.loc["C08L", "title"] != ""


def test_cpc_coverage_counts_families_without_cpc(cfg, data):
    cpc = data["cpc"].assign(scheme="cpc")
    cpc.loc[cpc["docdb_family_id"] == 4, "scheme"] = "ipc"          # family 4 (2014): IPC codes only
    cpc = cpc[cpc["docdb_family_id"] != 5]                           # family 5 (2014): no code at all
    cov = landscape.cpc_coverage(cpc, data["families"], cfg)
    assert cov.loc[2014, ["families", "cpc", "ipc", "none", "without_cpc_pct"]].tolist() == [2, 0, 1, 1, 100.0]
    assert cov.loc[2010, ["cpc", "ipc", "none"]].tolist() == [2, 0, 0]
    assert landscape.cpc_coverage(data["cpc"], data["families"], cfg)["none"].sum() == 0   # no scheme column


def test_segment_table(cfg, data):
    s = landscape.segment_table(data["segments"], data["families"], cfg)
    assert s.loc["seg_a", "families"] == 4 and s.loc["seg_a", "families_complete_years"] == 3
    assert s.loc["seg_b", "families_2012-2014"] == 1


def test_segment_table_splits_china_and_rest(cfg, data):
    cfg["cpc_break_year"] = 2012
    s = landscape.segment_table(data["segments"], data["families"], cfg, data["applicants"])
    # 2012-2014, seg_a: family 3 (CN) only; seg_b: family 5 (no country, so the rest)
    assert s.loc["seg_a", "china_share_pct"] == 100.0 and s.loc["seg_b", "china_share_pct"] == 0.0
    assert {"trend_2012-2014_pct", "cagr_2012-2014_china_pct", "trend_2012-2014_rest_pct"} <= set(s.columns)
    without = landscape.segment_table(data["segments"], data["families"], cfg)
    assert "china_share_pct" not in without          # the split needs the applicants


def test_growth_rates_have_a_trend(cfg, data):
    g = landscape.growth_rates(landscape.volume_by_year(data["families"], data["applicants"], cfg), cfg)
    assert {"trend_families_pct", "trend_china_pct", "trend_rest_known_pct"} <= set(g.columns)


def test_countries_and_offices(cfg, data):
    c = landscape.applicant_countries(data["applicants"], data["families"], cfg, top=2)
    assert c.loc["CN", "families_fractional"] == 2.5          # 0.5 + 1 + 1; family 6 is truncated
    assert c["share_pct"].sum() == pytest.approx(100)
    offices = pd.DataFrame({"docdb_family_id": [1, 1, 1, 2, 3], "office": ["EP", "US", "WO", "US", "CN"]})
    o = landscape.filing_offices(offices, data["families"], cfg)
    assert o.loc["US", "families"] == 2 and o.loc["US", "pct_of_families"] == 40.0


def test_appropriability(cfg, data):
    a = landscape.appropriability(data["families"], data["applicants"], data["segments"], cfg, min_age=2)
    assert a.loc["all", "families"] == 5
    assert a.loc["all", "granted_pct"] == pytest.approx(200 / 3, abs=0.1)     # families of 2010-2012: 1 and 3 granted
    assert a.loc["main applicant CN", "families"] == 3                          # 1, 3, 4: family 1 is a CN/JP tie -> CN
    assert a.loc["all", "multi_office_pct"] == 40.0


def test_step1_without_saving(cfg, data):
    tables = landscape.step1(cfg, data=data, save=False)
    assert {"volume", "growth", "cpc_mix", "top_subclasses", "segments", "applicant_countries",
            "appropriability"} <= set(tables)
