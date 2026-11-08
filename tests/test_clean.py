import importlib

import numpy as np
import pandas as pd
import pytest

from config import load_config

clean = importlib.import_module("02_clean")


def test_clean_name_drops_legal_forms_at_both_ends():
    assert clean.clean_name("TOYOTA JIDOSHA KABUSHIKI KAISHA") == "TOYOTA JIDOSHA"
    assert clean.clean_name("Kabushiki Kaisha Toshiba") == "TOSHIBA"
    assert clean.clean_name("JOHNSON & JOHNSON") == clean.clean_name("Johnson and Johnson") == "JOHNSON AND JOHNSON"
    assert clean.clean_name("Novamont S.p.A.") == "NOVAMONT"


def test_owner_group_matches_whole_words_and_firms_only():
    names = pd.Series(["SYNTHES", "SYNTHESIS LABS", "DEPUY SYNTHES PRODUCTS", "JANSSEN PETER", "ETHICON"])
    types = pd.Series(["firm", "firm", "firm", "individual", "unknown"])
    groups = {"JOHNSON & JOHNSON": ["SYNTHES", "DEPUY", "JANSSEN", "ETHICON"]}
    assert clean.owner_group(names, types, groups).tolist() == [
        "JOHNSON & JOHNSON", "SYNTHESIS LABS", "JOHNSON & JOHNSON", "JANSSEN PETER", "JOHNSON & JOHNSON"]


def test_aliases_are_exact_names():
    names = pd.Series(["ZHEJIANG UNIV", "ZHEJIANG UNIVERSITY OF TECHNOLOGY", "ZHEJIANG UNIVERSITY"])
    types = pd.Series(["university"] * 3)
    owners = clean.owner_group(names, types, {}, {"ZHEJIANG UNIVERSITY": ["ZHEJIANG UNIV"]})
    assert owners.tolist() == ["ZHEJIANG UNIVERSITY", "ZHEJIANG UNIVERSITY OF TECHNOLOGY", "ZHEJIANG UNIVERSITY"]


def test_names_in_other_scripts_are_not_merged_into_one_blank():
    raw = pd.DataFrame({
        "docdb_family_id": [1, 2, 3],
        "psn_id": [10, 11, 12],
        "psn_name": ["浙江大学", "清华大学", None],
        "psn_sector": ["UNIVERSITY"] * 3,
        "ctry": ["CN"] * 3,
    })
    out = clean.clean_applicants(raw, load_config())
    assert out["applicant"].tolist() == ["浙江大学", "清华大学", "PSN 12"]


def test_applicants_one_row_per_owner_with_fractional_share():
    raw = pd.DataFrame({
        "docdb_family_id": [1, 1, 1, 2],
        "psn_id": [10, 11, 12, 13],
        "psn_name": ["ETHICON INC", "ETHICON LLC", "NOVAMONT SPA", "NOVAMONT S.P.A."],
        "psn_sector": ["COMPANY"] * 4,
        "ctry": ["US", "US", "IT", ""],
    })
    out = clean.clean_applicants(raw, load_config()).set_index(["docdb_family_id", "applicant"])
    assert len(out) == 3                                   # the two Ethicon entities are one owner
    assert out.loc[(1, "JOHNSON & JOHNSON"), "share"] == 0.5
    assert out.loc[(1, "JOHNSON & JOHNSON"), "is_client"]
    assert out.loc[(2, "NOVAMONT"), "ctry"] == "IT"       # missing country filled from the same owner


def test_originality_weighs_each_cited_family_once():
    pairs = pd.DataFrame({
        "docdb_family_id": [1, 1, 1, 2, 2],
        "cited_docdb_family_id": [8, 8, 9, 8, 9],
        "subclass": ["C08L", "C08G", "C08L", "C08L", "C08L"],
    })
    out = clean.citation_diversity(pairs, "cited_docdb_family_id")
    assert out[1] == pytest.approx(1 - (0.75**2 + 0.25**2))   # family 8 split over 2 classes, 9 in one
    assert out[2] == pytest.approx(0.0)                       # everything it cites is in C08L


def test_forward_citations_count_only_inside_the_window():
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3], "year": [2010, 2012, 2020]})
    citations = pd.DataFrame({"docdb_family_id": [1, 1, 1, 2], "citing_year": [2011, 2015, 2016, 2013]})
    counts = clean.forward_citations_within(families, citations, window=5, last_complete=2022)
    assert counts.iloc[0] == 2                             # 2016 is six years after 2010: not counted
    assert counts.iloc[1] == 1
    assert np.isnan(counts.iloc[2])                        # 2020 + 5 > 2022: window not over yet
