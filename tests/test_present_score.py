import importlib
import math

import numpy as np

import pandas as pd
import pytest

from config import load_config

score = importlib.import_module("04_present_score")


@pytest.fixture
def cfg():
    cfg = load_config()
    cfg["present_score"] = dict(cfg["present_score"], min_families=2, top=2, select_by="all")
    return cfg


def make_data():
    """Three firms, an individual and the client, families 1-9 in 2016-2018 and one in 2010."""
    families = pd.DataFrame({
        "docdb_family_id": range(1, 11),
        "year":       [2016, 2016, 2017, 2016, 2017, 2018, 2016, 2017, 2016, 2010],
        "fwd_cites":  [10, 2, 4, 0, 4, 1, 6, 6, 3, 50],
        "is_granted": [1, 1, 0, 0, 1, 0, 1, 1, 1, 1],
        "n_offices":  [4, 2, 3, 1, 1, 1, 5, 5, 2, 9],
    })
    applicants = pd.DataFrame({
        "docdb_family_id": [1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 10],
        "applicant": ["NOVAMONT"] * 3 + ["SMALL CO"] * 3 + ["JOHNSON & JOHNSON"] * 2 + ["LONE FIRM", "A PERSON",
                      "NOVAMONT"],
        "type": ["firm"] * 3 + ["unknown"] * 3 + ["firm"] * 2 + ["firm", "individual", "firm"],
        "ctry": ["IT", "IT", None, "CN", "CN", "CN", "US", "US", "DE", "DE", "IT"],
        "is_client": [False] * 6 + [True] * 2 + [False] * 3,
        "share": [1, 1, 1, 1, 1, 1, 1, 1, 0.5, 0.5, 1],
    })
    cpc = pd.DataFrame({"docdb_family_id": [1, 1, 2, 3, 4, 5, 6, 7, 8, 9],
                        "subclass": ["C08L", "C08G", "C08L", "C08L", "C08L", "C08L", "C08L", "A61L", "A61L", "C08L"]})
    return families, applicants, cpc


def test_selection_keeps_large_targets_and_the_client(cfg):
    families, applicants, _ = make_data()
    firms = score.select_firms(applicants, score.window_families(families, cfg), cfg)
    assert list(firms.index) == ["NOVAMONT", "SMALL CO", "JOHNSON & JOHNSON"]   # LONE FIRM: 1 family < 2
    assert firms.loc["NOVAMONT", "families"] == 3            # the 2010 family is outside the window
    assert firms.loc["NOVAMONT", "country"] == "IT"
    assert "A PERSON" not in firms.index                      # individuals are never targets


def test_international_selection_counts_families_filed_abroad(cfg):
    families, applicants, _ = make_data()
    cfg["present_score"] = dict(cfg["present_score"], select_by="international", min_offices=2, min_families=1)
    firms = score.select_firms(applicants, score.window_families(families, cfg), cfg)
    # SMALL CO files only at home (1 office each): out; LONE FIRM's one family is at 2 offices: in
    assert list(firms.index) == ["NOVAMONT", "LONE FIRM", "JOHNSON & JOHNSON"]
    assert firms.loc["NOVAMONT", "families_international"] == 3
    assert firms.loc["LONE FIRM", "families"] == 1


def test_influence_is_relative_to_the_cohort():
    families, _, cpc = make_data()
    infl = score.family_influence(families, cpc)
    # family 7 (A61L, 2016) is alone in its cohort: exactly as cited as its cohort
    assert infl[7] == pytest.approx(1.0)
    # C08L 2016 cohort = families 1 (10 cites; C08G ties with C08L, C08G sorts first), 2, 4, 9
    assert score.main_subclass(cpc)[1] == "C08G"
    assert infl[2] == pytest.approx(2 / ((2 + 0 + 3) / 3))


def test_segment_leaders_join_the_selection(cfg):
    families, applicants, _ = make_data()
    cfg["present_score"] = dict(cfg["present_score"], top=1, segment_top=1, segment_min_families=1)
    segments = pd.DataFrame({"docdb_family_id": [4, 5, 9], "segment": ["pha", "pha", "medical_resorbable"]})
    cfg["segments"] = {"pha": {}, "medical_resorbable": {}}
    firms = score.select_firms(applicants, score.window_families(families, cfg), cfg, segments)
    assert firms.loc["NOVAMONT", "selected_by"] == "top"
    assert firms.loc["SMALL CO", "selected_by"] == "pha"
    assert firms.loc["LONE FIRM", "selected_by"] == "medical_resorbable"   # 1 family, kept as segment leader
    assert firms.loc["JOHNSON & JOHNSON", "selected_by"] == "client"


def test_chinese_families_form_their_own_citation_cohort():
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4], "year": [2016] * 4, "fwd_cites": [8, 4, 1, 3],
                             "first_office": ["CN", "CN", "US", None]})
    cpc = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4], "subclass": ["C08L"] * 4})
    infl = score.family_influence(families, cpc, cohort_offices=["CN"])
    assert infl[1] == pytest.approx(8 / 6) and infl[3] == pytest.approx(1 / 2)   # CN vs CN, the rest together
    pooled = score.family_influence(families, cpc)
    assert pooled[1] == pytest.approx(8 / 4)


def test_percentile_uses_mid_ranks_and_places_the_client_against_targets():
    reference = pd.Series([1.0, 2.0, 2.0, 4.0])
    values = pd.Series([2.0, 5.0, float("nan")])
    out = score.percentile_against(values, reference)
    assert out[0] == pytest.approx(0.25 + 0.5 * 0.5)          # one below, two tied
    assert out[1] == pytest.approx(1.0)
    assert math.isnan(out[2])


def test_combine_gives_an_undefined_area_weight_to_the_others():
    pct = pd.DataFrame({"influence": [1.0, 0.5], "volume": [0.0, 0.5],
                        "success": [float("nan"), 0.5], "globalisation": [0.5, 0.5]})
    weights = {"influence": 0.25, "volume": 0.25, "success": 0.25, "globalisation": 0.25}
    out = score.combine(pct, weights)
    assert out[0] == pytest.approx((1.0 + 0.0 + 0.5) / 3)
    assert out[1] == pytest.approx(0.5)


def test_present_score_table(cfg):
    families, applicants, cpc = make_data()
    table = score.present_score(applicants, families, cpc, cfg)
    assert table.index[-1] == "JOHNSON & JOHNSON"            # the client last, without a rank
    assert pd.isna(table.loc["JOHNSON & JOHNSON", "rank"])
    assert table.loc["NOVAMONT", "volume"] == pytest.approx(3 / 9)
    assert table.loc["NOVAMONT", "globalisation"] == pytest.approx(3.0)
    assert table["present_score"].between(0, 1).all()
    assert set(table["rank"].dropna()) == {1, 2}
    sens = score.sensitivity(table, cfg["present_score"]["weights"])
    assert len(sens) == 8 and sens["same_top10"].le(2).all()


def test_sensitivity_keeps_ties_at_rank_10():
    """A tie at rank 10 keeps all its firms in the top 10, whatever the row order."""
    n = 12
    pct = pd.DataFrame({a: [1 - i / n for i in range(n)] for a in score.AREAS}, index=[f"F{i}" for i in range(n)])
    pct.iloc[9:12] = 0.2                                        # F9, F10, F11 share rank 10
    weights = {a: 0.25 for a in score.AREAS}
    table = pct.add_suffix("_pct").assign(is_client=False, present_score=score.combine(pct, weights).round(3))
    assert score.top_n(table["present_score"]) == {f"F{i}" for i in range(n)}
    sens = score.sensitivity(table, weights)
    assert sens["top10_size"].eq(12).all() and sens["same_top10"].eq(12).all()
    shuffled = score.sensitivity(table.iloc[::-1], weights)    # row order does not matter any more
    assert shuffled["same_top10"].tolist() == sens["same_top10"].tolist()


def test_family_table_gives_the_same_areas_as_area_values(cfg):
    """The bootstrap starts from the same numbers as the table: no resampling, same four areas."""
    families, applicants, cpc = make_data()
    fam = score.window_families(families, cfg)
    table = score.present_score(applicants, families, cpc, cfg)
    rows = score.firm_family_table(table, applicants, fam, cpc, cfg)
    cols = ["influence", "share", "is_granted", "n_offices", "eligible"]
    for firm, g in rows.groupby("applicant"):
        got = score.areas_of({c: g[c].to_numpy() for c in cols}, len(fam))
        for area, value in zip(score.AREAS, got):
            assert value == pytest.approx(table.loc[firm, area], nan_ok=True)


def test_percentile_matrix_matches_percentile_against():
    values = np.array([[1.0, 2.0], [2.0, np.nan], [2.0, 1.0], [4.0, 3.0], [3.0, 3.0]])
    is_target = np.array([True, True, True, True, False])
    out = score.percentile_matrix(values, is_target)
    for k in range(2):
        col = pd.Series(values[:, k])
        expected = score.percentile_against(col, col[is_target]).to_numpy()
        assert np.allclose(out[:, k], expected, equal_nan=True)


def test_bootstrap_intervals_contain_the_rank_and_repeat_with_the_seed(cfg):
    families, applicants, cpc = make_data()
    fam = score.window_families(families, cfg)
    table = score.present_score(applicants, families, cpc, cfg)
    boot = score.bootstrap(table, applicants, fam, cpc, cfg, n=200, seed=1)
    targets = boot[~table["is_client"]]
    assert (targets["rank_p05"] <= targets["rank_p95"]).all()
    assert targets["share_top5"].between(0, 1).all()
    assert boot.loc["JOHNSON & JOHNSON", ["rank_p05", "share_top5"]].isna().all()   # the client has no rank
    assert boot.loc["JOHNSON & JOHNSON", "score_p05"] <= boot.loc["JOHNSON & JOHNSON", "score_p95"]
    again = score.bootstrap(table, applicants, fam, cpc, cfg, n=200, seed=1)
    pd.testing.assert_frame_equal(boot, again)


def with_self_citations(families):
    """make_data families with the citation split of 02_clean: half of NOVAMONT's citations are its own."""
    f = families.copy()
    f["fwd_cites_table"] = f["fwd_cites"]
    f["self_cites"] = [5, 1, 2, 0, 0, 0, 0, 0, 0, 0]
    f["fwd_cites_noself"] = f["fwd_cites_table"] - f["self_cites"]
    return f


def test_influence_can_leave_out_self_citations():
    families, _, cpc = make_data()
    f = with_self_citations(families)
    assert score.family_influence(f, cpc, cites_col="fwd_cites_noself")[2] < score.family_influence(f, cpc)[2]


def test_self_citation_check(cfg):
    families, applicants, cpc = make_data()
    f = with_self_citations(families)
    table = score.present_score(applicants, f, cpc, cfg)
    out, summary = score.self_citation_check(table, applicants, f, cpc, cfg)
    assert out.loc["NOVAMONT", "self_cites_pct"] == pytest.approx(100 * 8 / 16)
    assert out.loc["NOVAMONT", "influence_noself"] < out.loc["NOVAMONT", "influence"]
    assert out.loc["SMALL CO", "self_cites_pct"] == 0
    assert out.loc["NOVAMONT", "score"] == table.loc["NOVAMONT", "present_score"]   # same counts: same score
    assert set(summary) >= {"spearman", "same_top5", "same_top10"}
    assert score.self_citation_check(table, applicants, families, cpc, cfg) == (None, None)   # no split: skipped


def test_ep_only_families_are_counted_and_can_change_the_selection(cfg):
    families, applicants, cpc = make_data()
    cfg["present_score"] = dict(cfg["present_score"], select_by="international", min_offices=2, min_families=2)
    table = score.present_score(applicants, families, cpc, cfg)
    offices = pd.DataFrame({"docdb_family_id": [4, 4, 5, 6, 6, 1, 1],
                            "office": ["EP", "WO", "EP", "CN", "EP", "EP", "US"]})
    # SMALL CO's families 4 and 5 are EP only (WO aside); 6 is CN + EP. As international, SMALL CO enters
    per, summary = score.ep_only_check(table, applicants, families, offices, cfg)
    assert "SMALL CO" not in table.index and summary["enter_if_international"] == ["SMALL CO"]
    assert summary["ep_only"] == 2
    assert per.loc["NOVAMONT", "ep_only"] == 0



def test_llm_check_flags_firms_and_rescores_without_non_bioplastics(cfg):
    families, applicants, cpc = make_data()
    table = score.present_score(applicants, families, cpc, cfg)
    labels = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4, 5, 6, 7], "llm_label": [1, 1, 0, 0, 0, 1, 1]})
    per, summary = score.llm_check(table, applicants, families, cpc, cfg, labels)
    assert per.loc["NOVAMONT", "bioplastic_share"] == pytest.approx(0.667, abs=1e-3)
    assert per.loc["NOVAMONT", "verdict"] == "flagged"                  # 2 of 3: below 0.7
    assert per.loc["SMALL CO", "verdict"] == "out of the quadrant"      # 1 of 3: below 0.5
    assert per.loc["JOHNSON & JOHNSON", "verdict"] == "ok"              # family 8 unlabelled: 1 of 1 labelled
    assert per.loc["NOVAMONT", "score"] == table.loc["NOVAMONT", "present_score"]
    assert summary["families_dropped"] == 3 and summary["families_labelled"] == 7
    assert isinstance(summary["into_step0"], bool)


def test_llm_filter_leaves_out_families_labelled_0(cfg, tmp_path, monkeypatch):
    families, _, _ = make_data()
    path = tmp_path / "labels.csv"
    pd.DataFrame({"docdb_family_id": [1, 2, 3], "llm_label": [1, 0, 0]}).to_csv(path, index=False)
    monkeypatch.setattr(score, "ROOT", tmp_path)
    cfg["present_score"]["llm_check"] = dict(cfg["present_score"]["llm_check"], labels="labels.csv", use_in_score=True)
    kept, n_out = score.llm_filtered(families, cfg)
    assert n_out == 2 and set(kept["docdb_family_id"]) == set(range(1, 11)) - {2, 3}
    cfg["present_score"]["llm_check"]["use_in_score"] = False
    assert score.llm_filtered(families, cfg)[1] == 0                   # off: nothing left out


def test_firms_can_be_selected_on_other_families_than_they_are_scored_on(cfg):
    families, applicants, cpc = make_data()
    kept = families[~families["docdb_family_id"].isin([5, 6])]          # SMALL CO keeps 1 family of 3
    assert "SMALL CO" not in score.present_score(applicants, kept, cpc, cfg).index   # below min_families
    table = score.present_score(applicants, kept, cpc, cfg, selection_families=families)
    assert "SMALL CO" in table.index                                     # selected on all its families
    assert table.loc["SMALL CO", "volume"] == pytest.approx(1 / len(score.window_families(kept, cfg)))


def test_firms_resting_on_noise_can_be_excluded_but_never_the_client(cfg):
    families, applicants, cpc = make_data()
    table = score.present_score(applicants, families, cpc, cfg, exclude=["SMALL CO", "JOHNSON & JOHNSON"])
    assert "SMALL CO" not in table.index
    assert "JOHNSON & JOHNSON" in table.index                         # the client stays as benchmark
    assert table.loc["NOVAMONT", "rank"] == 1                          # the others are ranked without it


def test_majority_labels_replace_the_original_ones_where_they_exist(cfg, tmp_path, monkeypatch):
    families, _, _ = make_data()
    pd.DataFrame({"docdb_family_id": [1, 2, 3], "llm_label": [1, 0, 0]}).to_csv(tmp_path / "labels.csv", index=False)
    pd.DataFrame({"docdb_family_id": [2, 4], "llm_label": [1, 0]}).to_csv(tmp_path / "majority.csv", index=False)
    monkeypatch.setattr(score, "ROOT", tmp_path)
    cfg["present_score"]["llm_check"] = dict(cfg["present_score"]["llm_check"], labels="labels.csv",
                                             labels_majority="majority.csv", use_in_score=True)
    labels = score.llm_labels(cfg).set_index("docdb_family_id")["llm_label"]
    assert labels.to_dict() == {1: 1, 2: 1, 3: 0, 4: 0}                 # 2 overridden, 3 kept, 4 added
    kept, n_out = score.llm_filtered(families, cfg)
    assert n_out == 2 and set(kept["docdb_family_id"]) == set(range(1, 11)) - {3, 4}
    cfg["present_score"]["llm_check"]["labels_majority"] = "missing.csv"
    assert score.llm_filtered(families, cfg)[1] == 2                   # no majority file: the original labels


def test_ep_only_families_count_as_international_when_the_rule_is_on(cfg):
    families, applicants, _ = make_data()
    cfg["present_score"] = dict(cfg["present_score"], select_by="international", min_offices=2, min_families=2,
                                segment_top=0)
    fam = score.window_families(families, cfg).assign(ep_only=lambda d: d["docdb_family_id"].isin([4, 5]))
    off = score.select_firms(applicants, fam, dict(cfg, present_score=dict(cfg["present_score"], ep_only_international=False)))
    on = score.select_firms(applicants, fam, dict(cfg, present_score=dict(cfg["present_score"], ep_only_international=True)))
    assert on.loc["SMALL CO", "families_international"] == 2          # families 4 and 5: EP only
    assert "SMALL CO" in on.index and "SMALL CO" not in off.index


def test_ep_only_ids_ignore_wo_and_need_the_ep_alone():
    offices = pd.DataFrame({"docdb_family_id": [1, 1, 2, 2, 3, 4], "office": ["EP", "WO", "EP", "US", "EP", "CN"]})
    assert score.ep_only_ids(offices) == {1, 3}
