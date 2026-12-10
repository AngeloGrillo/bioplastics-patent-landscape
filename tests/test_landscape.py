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


# ---------------------------------------------------------------- Step 2 · concentration

def test_windows_end_at_the_last_complete_year(cfg):
    cfg["window"] = 2
    assert landscape.windows(cfg) == [("2011-2012", 2011, 2012), ("2013-2014", 2013, 2014)]   # 2010 alone left out


def test_concentration_measures():
    m = landscape.concentration_measures(pd.Series({"A": 6.0, "B": 2.0, "C": 1.0, "D": 1.0, "E": 0.0}))
    assert m["applicants"] == 4 and m["top"] == "A" and m["top_pct"] == 60.0
    assert m["hhi"] == 4200                              # 0.6² + 0.2² + 0.1² + 0.1² on the 10,000 scale
    assert m["cr4_pct"] == 100.0
    assert landscape.concentration_measures(pd.Series(dtype=float))["applicants"] == 0


def test_concentration_leaves_out_individuals_and_china(cfg, data):
    cfg["window"] = 2
    c = landscape.concentration(data["families"], data["applicants"], cfg).set_index(["window", "scope"])
    # 2013-2014: family 4 (individual E, CN) and 5 (university F, no country); E is left out
    assert c.loc[("2013-2014", "all"), "applicants"] == 1 and c.loc[("2013-2014", "all"), "hhi"] == 10_000
    assert c.loc[("2013-2014", "without China"), "top"] == "F"
    assert c.loc[("2011-2012", "without China"), "applicants"] == 0     # family 3 is Chinese
    both = landscape.concentration(data["families"], data["applicants"], cfg, exclude_types=())
    assert both.set_index(["window", "scope"]).loc[("2013-2014", "all"), "hhi"] == 5_000


def test_concentration_per_segment(cfg, data):
    cfg["window"] = 2
    s = landscape.concentration(data["families"], data["applicants"], cfg, segments=data["segments"])
    assert set(s["segment"]) == {"seg_a", "seg_b"}
    b = s.set_index(["segment", "window", "scope"]).loc[("seg_b", "2013-2014", "all")]
    assert b["top"] == "F" and b["applicants"] == 1


# ---------------------------------------------------------------- Step 2 · entry and exit

@pytest.fixture
def entry_data():
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4, 5, 6],
                             "year": [2010, 2010, 2011, 2012, 2012, 2014]})
    applicants = pd.DataFrame({
        "docdb_family_id": [1, 2, 3, 4, 4, 5, 6],
        "applicant": ["A", "B", "A", "C", "D", "E", "C"],
        "psn_id": [10, 20, 10, 30, 40, 50, 30],
        "type": ["firm", "firm", "firm", "university", "firm", "individual", "university"],
        "ctry": ["CN", "US", "CN", "JP", "CN", "US", "JP"],
        "share": [1, 1, 1, 0.5, 0.5, 1, 1],
    })
    first_patent = pd.Series({10: 2005, 20: 2010, 30: 2012, 40: 2001, 50: 2012})
    return families, applicants, first_patent


def test_entry_table(cfg, entry_data):
    families, applicants, first_patent = entry_data
    e = landscape.entry_table(applicants, families, cfg, first_patent, horizon=2, burn_in=1)
    assert e.loc[2010, "entrants"] == 2 and e.loc[2010, "entrants_china_pct"] == 50.0
    assert e.loc[2010, "new_to_patenting"] == 1          # B; A patented in 2005
    assert e.loc[2010, "gone_pct"] == 50.0               # A files again in 2011, B never
    assert e.loc[2011, "entrants"] == 0 and e.loc[2011, "entrant_families_pct"] == 0.0
    assert e.loc[2012, "entrants"] == 2 and e.loc[2012, "applicants"] == 2      # E, an individual, left out
    assert e.loc[2012, "new_to_patenting"] == 1          # C; D patented in 2001
    assert e.loc[2012, "gone_pct"] == 50.0               # C files in 2014, D never
    assert np.isnan(e.loc[2013, "gone_pct"])             # 2014 + ... not observable yet
    assert e.loc[2012, "post_split_pct"] == 100.0 and np.isnan(e.loc[2011, "post_split_pct"])
    assert e.loc[2014, "post_split_pct"] == 100.0        # C entered in 2012, the split year
    assert e.loc[2010, "left_censored"] and not e.loc[2011, "left_censored"]
    assert e.loc[2010, "single_family_pct"] == 50.0      # B has one family, A two
    assert e.loc[2012, "single_family_pct"] == 50.0      # D one, C two


def test_entry_table_outside_china(cfg, entry_data):
    families, applicants, first_patent = entry_data
    e = landscape.entry_table(applicants[applicants["ctry"] != "CN"], families, cfg, first_patent, burn_in=1)
    assert e.loc[2010, "entrants"] == 1 and e.loc[2012, "entrants"] == 1        # B, then C
    assert e.loc[2010, "entrants_china_pct"] == 0.0


def test_entry_table_without_first_patent(cfg, entry_data):
    families, applicants, _ = entry_data
    e = landscape.entry_table(applicants, families, cfg)
    assert "new_to_patenting" not in e


# ---------------------------------------------------------------- Step 2 · emerging players

def test_guess_type():
    assert landscape.guess_type("XIAN JIAOTONG UNIVERSITY", "unknown") == "university"
    assert landscape.guess_type("SHANGHAI PUDONG HOSPITAL", "unknown") == "hospital"
    assert landscape.guess_type("KOREA INSTITUTE OF SCIENCE AND TECHNOLOGY", "unknown") == "government / non-profit"
    assert landscape.guess_type("WUXI ZHONGKE GUYUAN BIOLOGICAL MATERIAL", "unknown") == "firm"
    assert landscape.guess_type("LUIZ PERACCHI EDSON", "unknown") == "unknown"
    assert landscape.guess_type("TORAY", "firm") == "firm"                  # a PATSTAT sector is kept


@pytest.fixture
def emerging_data():
    families = pd.DataFrame({"docdb_family_id": range(1, 17),
                             "year": [2016, 2018, 2021, 2017, 2017, 2019, 2021, 2010, 2021, 2024,
                                      2010, 2021, 2011, 2012, 2013, 2021],
                             "n_offices": [3, 1, 1, 1, 1, 1, 2, 2, 2, 1, 1, 2, 1, 1, 1, 2]})
    applicants = pd.DataFrame({
        "docdb_family_id": range(1, 17),
        # P: from 2016, three years, abroad. Q: one year only. R: never abroad until 7, then eligible.
        # S: one family in 2010, nothing since. T: one complete year (2021) and one incomplete (2024): stays.
        # U: one early family (2010), then 2021 abroad: not an incumbent. V: three before 2015: incumbent.
        "applicant": ["P", "P", "P", "Q", "Q", "R", "R", "S", "T", "T", "U", "U", "V", "V", "V", "V"],
        "psn_id": [1, 1, 1, 2, 2, 3, 3, 4, 5, 5, 6, 6, 7, 7, 7, 7],
        "type": ["firm"] * 5 + ["unknown"] * 2 + ["firm"] + ["unknown"] * 2 + ["firm"] * 6,
        "ctry": ["US"] * 3 + ["CN"] * 4 + ["DE"] + ["CN"] * 2 + ["US"] * 6,
        "share": [1.0] * 16,
    })
    segments = pd.DataFrame({"docdb_family_id": [1, 2, 3, 9, 12], "segment": ["seg_a", "seg_a", "seg_b", "seg_b", "seg_b"]})
    return families, applicants, segments


def test_emerging_players(cfg, emerging_data):
    families, applicants, segments = emerging_data
    cfg["years"].update(min=2010, max=2025, last_complete=2022)
    cfg["split_year"], cfg["window"] = 2015, 3
    e = landscape.emerging_players(applicants, families, segments, cfg, scored=pd.Index(["P"]))
    # R files abroad (family 7) and in two years: eligible; Q never abroad; S entered before 2015
    assert set(e.index) == {"P", "R", "T", "U"} and e.index[0] == "P" and e.index[-1] == "T"   # V out
    assert e.loc["U", "families_before_2015"] == 1
    assert e.loc["P", "families_2020-2022"] == 1.0 and e.loc["P", "families"] == 3.0
    assert bool(e.loc["P", "in_step3"]) and not bool(e.loc["T", "in_step3"])
    assert e.loc["P", "main_segment"] == "seg_a"
    no_cn = landscape.emerging_players(applicants, families, segments, cfg, scope="without China")
    assert set(no_cn.index) == {"P", "U"}               # R and T are Chinese
    b = landscape.emerging_players(applicants, families, segments, cfg, segment="seg_b")
    assert set(b.index) == {"P", "T", "U"}               # their seg_b families in 2020-2022
    strict = landscape.emerging_players(applicants, families, segments, cfg, max_before=0)
    assert "U" not in strict.index


def test_emerging_players_kind(cfg, emerging_data):
    families, applicants, segments = emerging_data
    cfg["years"].update(min=2010, max=2025, last_complete=2022)
    cfg["split_year"], cfg["window"] = 2015, 3
    first_patent = pd.Series({1: 2012, 3: 1890, 5: 2021, 6: 2009})
    e = landscape.emerging_players(applicants, families, segments, cfg, first_patent=first_patent)
    assert e.loc["P", "kind"] == "new" and e.loc["P", "first_patent_year"] == 2012    # from 2010 on
    assert e.loc["R", "kind"] == "established" and e.loc["U", "kind"] == "established"
    assert e.loc["T", "kind"] == "new"


def test_top_applicants(cfg, emerging_data):
    families, applicants, segments = emerging_data
    cfg["years"].update(min=2010, max=2025, last_complete=2022)
    cfg["split_year"], cfg["window"], cfg["cpc_break_year"] = 2015, 3, 2016
    t = landscape.top_applicants(applicants, families, segments, cfg, n=3, scored=pd.Index(["P"]))
    # 2016-2022: P 3 families, Q 2, R 2, T 1, U 1, V 1 (S none, T's 2024 family out): 10 in all
    assert t.index[0] == "P" and len(t) == 3
    assert t.loc["P", "families_2016-2022"] == 3.0 and t.loc["P", "share_pct"] == 30.0
    assert t.loc["P", "intl_pct"] == 33.3 and t.loc["P", "families_2020-2022"] == 1.0
    assert bool(t.loc["P", "in_step3"]) and t.loc["P", "first_year"] == 2016
    no_cn = landscape.top_applicants(applicants, families, segments, cfg, scope="without China")
    assert set(no_cn.index) == {"P", "U", "V"} and no_cn.loc["P", "share_pct"] == 60.0


# ---------------------------------------------------------------- Step 2 · subfields

def test_subfield_growth(cfg):
    cfg["years"].update(min=2010, max=2025, last_complete=2019)
    cfg["cpc_break_year"] = 2016
    years = [2016, 2017, 2018, 2019] * 3
    families = pd.DataFrame({"docdb_family_id": range(1, 13), "year": years})
    # G1: 1, 2, 3, 3 families a year, outside China; G2: 3 Chinese families (2016, 2016, 2017)
    cpc_rows = [(1, "G1"), (2, "G1"), (6, "G1"), (3, "G1"), (7, "G1"), (11, "G1"), (4, "G1"),
                (8, "G1"), (12, "G1"), (5, "G2"), (9, "G2"), (10, "G2")]
    cpc = pd.DataFrame(cpc_rows, columns=["docdb_family_id", "main_group"])
    country = {i: "US" for i in range(1, 13)}
    country.update({5: "CN", 9: "CN", 10: "CN"})
    applicants = pd.DataFrame({"docdb_family_id": list(country), "ctry": list(country.values()), "share": 1.0})
    t = landscape.subfield_growth(cpc, families, applicants, cfg)
    assert list(t.index) == ["G1", "G2"] and t.loc["G1", "families"] == 9
    assert t.loc["G1", "share_pct"] == 75.0 and t.loc["G2", "china_share_pct"] == 100.0
    assert t.loc["G1", "trend_2016-2019_rest_pct"] > 0
    only = landscape.subfield_growth(cpc, families, applicants, cfg, ids=[5, 9])
    assert list(only.index) == ["G2"] and only.loc["G2", "share_pct"] == 100.0


def test_indexing_codes_are_not_technologies(cfg):
    assert landscape.is_technology("C08L67") and landscape.is_technology("A61L31")
    assert not landscape.is_technology("C08L2201") and not landscape.is_technology("A61L2430")
    assert not landscape.is_technology("Y02W90")
    assert landscape.is_technology("C08L101")                           # three digits, not 2000-series
    cfg["years"].update(min=2010, max=2025, last_complete=2019)
    cfg["cpc_break_year"] = 2016
    families = pd.DataFrame({"docdb_family_id": [1, 2], "year": [2016, 2017]})
    cpc = pd.DataFrame({"docdb_family_id": [1, 1, 2], "main_group": ["C08L67", "C08L2201", "Y02W90"]})
    applicants = pd.DataFrame({"docdb_family_id": [1, 2], "ctry": ["US", "US"], "share": 1.0})
    assert list(landscape.subfield_growth(cpc, families, applicants, cfg).index) == ["C08L67"]
    every = landscape.subfield_growth(cpc, families, applicants, cfg, technology_only=False)
    assert set(every.index) == {"C08L67", "C08L2201", "Y02W90"}


# ---------------------------------------------------------------- topics

@pytest.fixture
def corpus():
    """Three clear themes, 20 abstracts each: starch films, PHA fermentation, resorbable stents."""
    themes = {
        0: "Starch film. A thermoplastic starch film with glycerol plasticizer for food packaging bags {}",
        1: "PHA production. Polyhydroxyalkanoate fermentation by bacteria cultured on sugar feedstock {}",
        2: "Resorbable stent. A bioresorbable polylactide stent implanted in a coronary artery vessel {}",
    }
    docs = {100 * t + i: text.format(f"variant{i}") for t, text in themes.items() for i in range(20)}
    return pd.Series(docs, name="text")


def test_family_texts(cfg):
    text = pd.DataFrame({"docdb_family_id": [1, 2, 3, 3, 4],
                         "appln_title": ["Old film", "Starch film", "PHA", "PHA again", None],
                         "appln_abstract": ["A film made of starch and more", "A film made of starch and more",
                                            "Polyhydroxyalkanoate by fermentation", "duplicate", "short"]})
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4], "year": [2012, 2013, 2015, 2014]})
    docs = landscape.family_texts(text, families, cfg)
    # 1 is before the CPC break (2013), 3 keeps its first row, 4 is too short to be a document
    assert list(docs.index) == [2, 3]
    assert docs[3] == "PHA. Polyhydroxyalkanoate by fermentation"


def vectors_of(corpus):
    """Unit-length TF-IDF vectors: a stand-in for the embeddings, without the model download."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize

    return normalize(TfidfVectorizer().fit_transform(corpus).toarray())


def test_embed_needs_sentence_transformers(corpus, cfg, monkeypatch):
    import builtins

    real_import = builtins.__import__

    def no_st(name, *args, **kwargs):
        if name == "sentence_transformers":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_st)
    with pytest.raises(ImportError):      # no silent fallback: the topic names belong to the embeddings
        landscape.embed(corpus, cfg, cache=False)


def test_choose_k_and_cluster(corpus):
    v = vectors_of(corpus)
    ks = landscape.choose_k(v, ks=[2, 3])
    assert ks["silhouette"].idxmax() == 3
    labels, centres = landscape.cluster(v, 3)
    # each theme is one topic, and topics are numbered by size
    assert pd.crosstab(corpus.index // 100, labels).gt(0).sum(axis=1).eq(1).all()
    assert centres.shape == (3, v.shape[1])
    sizes = pd.Series(labels).value_counts().sort_index()
    assert sizes.is_monotonic_decreasing


def test_topic_terms(corpus):
    labels = np.asarray(corpus.index // 100)
    terms = landscape.topic_terms(corpus, labels, n=5)
    assert "starch" in terms[0] and "bacteria" in terms[1] and "stent" in terms[2]
    # words in every abstract (variantN appears in all three themes) do not lead a topic
    assert not any(w.startswith("variant") for ws in terms.values() for w in ws)


def test_topic_examples(corpus):
    v = vectors_of(corpus)
    labels, centres = landscape.cluster(v, 3)
    examples = landscape.topic_examples(corpus, v, labels, centres, n=2)
    theme = {t: corpus.index[labels == t][0] // 100 for t in range(3)}
    title = {0: "starch film", 1: "pha production", 2: "resorbable stent"}
    assert all(examples[t] == f"{title[theme[t]]} | {title[theme[t]]}" for t in range(3))


def test_topic_growth(cfg):
    # topic 1 is Chinese; topic 0 is outside China, with 2, 3 and 1 families in 2013, 2014 and 2015
    families = pd.DataFrame({"docdb_family_id": range(1, 12),
                             "year": [2012, 2013, 2014, 2014, 2013, 2013, 2014, 2014, 2013, 2014, 2015]})
    applicants = pd.DataFrame({"docdb_family_id": range(1, 12),
                               "ctry": ["DE"] * 4 + ["CN"] * 4 + ["US", "US", "US"], "share": 1.0})
    assigned = pd.Series([0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 0], index=range(1, 12))
    cfg["years"]["last_complete"] = 2015
    t = landscape.topic_growth(assigned, families, applicants, cfg, terms={0: ["a", "b"], 1: ["c"]},
                               names={1: "Chinese topic"})
    span = landscape.since_break(cfg)[0]
    # family 1 (2012) is before the CPC break; topic 0 has 6 families, topic 1 has 4
    assert list(t.index) == ["T00", "T01"]
    assert t.loc["T00", "families"] == 6 and t.loc["T01", "families"] == 4
    assert t.loc["T00", "share_pct"] == 60.0 and t.loc["T01", "china_share_pct"] == 100.0
    assert t.loc["T01", "name"] == "Chinese topic" and t.loc["T00", "terms"] == "a, b"
    assert t.loc["T00", "families_rest"] == 6 and t.loc["T01", "families_china"] == 4
    assert np.isnan(t.loc["T00", f"trend_{span}_china_pct"])
    assert t.loc["T00", f"trend_{span}_rest_pct"] < 0     # 2, 3, 1 outside China


def test_topic_leaders(cfg):
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4, 5], "year": [2013, 2014, 2014, 2014, 2012]})
    applicants = pd.DataFrame({
        "docdb_family_id": [1, 2, 2, 3, 4, 5],
        "applicant": ["ACME", "ACME", "BETA", "DONGHUA UNIVERSITY", "SMITH JOHN", "ACME"],
        "type": ["company", "company", "company", "university", "individual", "company"],
        "ctry": ["DE", "DE", "US", "CN", "DE", "DE"],
        "share": [1.0, 0.5, 0.5, 1.0, 1.0, 1.0]})
    assigned = pd.Series([0, 0, 0, 0, 0], index=[1, 2, 3, 4, 5])
    leaders = landscape.topic_leaders(assigned, families, applicants, cfg, n=2)
    # family 5 is before the CPC break and the individual is left out
    assert leaders[(0, False)] == "ACME (1.5) | BETA (0.5)"
    assert leaders[(0, True)] == "DONGHUA UNIVERSITY (1)"


def test_plot_marks_thin_groups(cfg, tmp_path):
    span = landscape.since_break(cfg)[0]
    t = pd.DataFrame({f"trend_{span}_china_pct": [-3.0, 4.0], f"trend_{span}_rest_pct": [6.0, -2.0],
                      "families_china": [500, 20], "families_rest": [300, 150]}, index=["T00", "T01"])
    landscape.plot_subfield_growth(t, cfg, tmp_path / "g.png", titles={"T00": "a", "T01": "b"})
    landscape.plot_subfield_growth(t.drop(columns=["families_china", "families_rest"]), cfg, tmp_path / "h.png")
    assert (tmp_path / "g.png").exists() and (tmp_path / "h.png").exists()


def test_plot_concentration_entry(cfg, tmp_path):
    w = [x[0] for x in landscape.windows(cfg)]
    conc = pd.DataFrame({"window": w * 2, "scope": ["all"] * len(w) + ["without China"] * len(w),
                         "hhi": [100.0] * 2 * len(w), "cr4_pct": [5.0] * 2 * len(w)})
    years = range(cfg["years"]["min"], cfg["years"]["last_complete"] + 1)
    entry = pd.DataFrame({"entrants": 10, "gone_pct": [80.0] * (len(years) - 1) + [np.nan],
                          "left_censored": [y < cfg["years"]["min"] + 1 for y in years]}, index=years)
    landscape.plot_concentration_entry(conc, entry, entry, cfg, tmp_path / "ce.png")
    assert (tmp_path / "ce.png").exists()


def test_frozen_topics_are_assigned_to_the_nearest_centre(corpus, tmp_path):
    v = vectors_of(corpus)
    labels, centres = landscape.cluster(v, 3)
    path = tmp_path / "centres.npz"
    landscape.freeze(path, centres, corpus.index, labels)
    ref = np.load(path)
    # same vectors: every document back in its topic, numbers unchanged
    assert (landscape.assign(v, ref["centres"]) == labels).all()
    assert list(ref["ids"]) == list(corpus.index) and str(ref["model"]) == landscape.TEXT_MODEL
    # slightly different vectors (another machine): still the same topics
    noisy = v + np.random.default_rng(0).normal(0, 0.002, v.shape)
    noisy /= np.linalg.norm(noisy, axis=1, keepdims=True)
    assert (landscape.assign(noisy, ref["centres"]) == labels).mean() > 0.95


def test_topic_stability(corpus):
    v = vectors_of(corpus)
    labels, _ = landscape.cluster(v, 3)
    stable = landscape.topic_stability(v, labels, 3)
    assert list(stable.index) == ["T00", "T01", "T02"] and (stable == 1).all()   # three clear themes
    shuffled = np.random.default_rng(0).permutation(labels)                        # topics that mean nothing
    assert (landscape.topic_stability(v, shuffled, 3) < 0.6).all()


def test_assign_is_euclidean_like_kmeans():
    """Centres are means, not unit vectors: the nearest centre is not the one of highest cosine. Here the
    cosine picks the short centre along the document, KMeans (Euclidean) the long one."""
    v = np.array([[1.0, 0.0]])
    centres = np.array([[0.3, 0.0], [0.8, 0.6]])
    assert landscape.assign(v, centres)[0] == 1                       # |v - c|: 0.70 against 0.63
    assert (v @ (centres / np.linalg.norm(centres, axis=1, keepdims=True)).T).argmax() == 0   # cosine
    from sklearn.cluster import KMeans                                # on real clusters: KMeans' own labels
    x = np.random.default_rng(0).normal(size=(300, 8))
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    km = KMeans(6, n_init=4, random_state=0).fit(x)
    assert (landscape.assign(x, km.cluster_centers_) == km.labels_).all()