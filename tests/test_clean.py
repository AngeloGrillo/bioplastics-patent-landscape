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
    assert clean.clean_name("SOCIÉTÉ DES PRODUITS NESTLÉ S.A.") == "SOCIETE DES PRODUITS NESTLE"
    assert clean.clean_name("清华大学") == ""                  # other scripts still clean to nothing


def test_clean_name_drops_country_codes_and_single_letters():
    assert clean.clean_name("万华化学集团股份有限公司（CN）") == ""       # was "CN", shared by 15 applicants
    assert clean.clean_name("北京大学 (CN)") == ""
    assert clean.clean_name("ACME (US) INC") == "ACME"
    assert clean.clean_name("詹姆斯·J·麦考奈里") == ""                 # was "J"
    assert clean.clean_name("LG化学株式会社") == "LG"                  # two letters stay: LG CHEM alias
    assert clean.clean_name("フェイコン ビー．ブイ． ＦＥＹＥＣＯＮ Ｂ．Ｖ．") == "FEYECON"
    assert clean.clean_name("3M") == "3M"


def test_chinese_names_with_a_country_code_are_not_merged():
    raw = pd.DataFrame({
        "docdb_family_id": [1, 2],
        "psn_id": [10, 11],
        "psn_name": ["万华化学集团股份有限公司（CN）", "北京大学（CN）"],
        "psn_sector": ["COMPANY", "UNIVERSITY"],
        "ctry": ["CN", "CN"],
    })
    out = clean.clean_applicants(raw, load_config())
    assert out["applicant"].nunique() == 2 and "CN" not in set(out["applicant"])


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


def test_donghua_university_is_chinese():
    """Donghua University (Shanghai) under the Taiwanese name: one TW row no longer decides the country."""
    raw = pd.DataFrame({
        "docdb_family_id": [1, 2, 3, 4, 5, 6],
        "psn_id": [10, 10, 10, 11, 11, 12],
        "psn_name": ["NATIONAL DONG HWA UNIVERSITY"] * 3 + ["DONGHUA UNIVERSITY"] * 2 + ["DONGHUA UNIV"],
        "psn_sector": ["UNIVERSITY"] * 6,
        "ctry": [None, None, "TW", "CN", "CN", None],
    })
    out = clean.clean_applicants(raw, load_config())
    assert set(out["applicant"]) == {"DONGHUA UNIVERSITY"}
    assert set(out["ctry"]) == {"CN"}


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


def test_self_citations_share_an_owner_after_harmonisation():
    citations = pd.DataFrame({"docdb_family_id": [1, 1, 1, 2, 2], "citing_family_id": [10, 11, 12, 10, 2],
                              "citing_year": 2020})
    applicants = pd.DataFrame({"docdb_family_id": [1, 2], "applicant": ["JOHNSON & JOHNSON", "NOVAMONT"],
                               "type": ["firm", "firm"]})
    citing = pd.DataFrame({
        "citing_family_id": [10, 11, 11, 12],
        "psn_id": [1, 2, 3, 4],
        "psn_name": ["ETHICON LLC", "NOVAMONT S.P.A.", "SMITH JOHN", "DEPUY SYNTHES PRODUCTS INC"],
        "psn_sector": ["COMPANY", "COMPANY", "INDIVIDUAL", "COMPANY"],
    })
    out = clean.self_citations(citations, applicants, citing, load_config())
    # J&J's family 1 is cited by Ethicon (J&J), Novamont and DePuy (J&J): 2 self-citations of 3
    assert out.loc[1].tolist() == [3, 2, 1]
    # Novamont's family 2: cited by J&J, and by itself (a family citing itself is dropped)
    assert out.loc[2].tolist() == [1, 0, 1]
    assert list(out.columns) == ["fwd_cites_table", "self_cites", "fwd_cites_noself"]


def test_first_office_is_the_national_office_of_the_first_filing():
    offices = pd.DataFrame({
        "docdb_family_id": [1, 1, 2, 2, 3, 3, 4, 4, 5],
        "appln_auth": ["CN", "US", "WO", "JP", "CN", "WO", "JP", "KR", "CN"],
        "first_filing": ["2014-03-01", "2015-01-01", "2014-01-01", "2014-06-01", "2014-03-01", "2014-03-01",
                         "2014-03-01", "2014-03-01", "9999-12-31"],
    })
    first = clean.first_office(offices)
    assert first.to_dict() == {1: "CN", 3: "CN"}
    # 2: first filed as a PCT application, which says nothing of where the applicant is
    # 3: a national filing and a PCT one on the same day: the national one counts
    # 4: two national offices on the first date: no way to tell; 5: placeholder date


def test_applicants_without_a_country_take_the_office_of_first_filing():
    raw = pd.DataFrame({
        "docdb_family_id": [1, 2, 3, 3, 4],
        "psn_id": [10, 10, 10, 11, 12],
        "psn_name": ["TSINGHUA UNIV", "TSINGHUA UNIV", "TSINGHUA UNIV", "NOVAMONT SPA", "LONE INVENTOR"],
        "psn_sector": ["UNIVERSITY", "UNIVERSITY", "UNIVERSITY", "COMPANY", "INDIVIDUAL"],
        "ctry": [None, None, None, "IT", None],
    })
    offices = pd.Series({1: "CN", 2: "CN", 3: "US"})
    out = clean.clean_applicants(raw, load_config(), offices).set_index(["docdb_family_id", "applicant"])
    tsinghua = out.xs("TSINGHUA UNIVERSITY", level="applicant")    # alias of TSINGHUA UNIV
    assert set(tsinghua["ctry"]) == {"CN"}                 # one country per applicant: its usual office
    assert set(tsinghua["ctry_source"]) == {"first_office"}
    assert out.loc[(3, "NOVAMONT"), ["ctry", "ctry_source"]].tolist() == ["IT", "applicant"]   # known: kept
    assert pd.isna(out.loc[(4, "LONE INVENTOR"), "ctry"])  # family 4 has no first office either
    assert "ctry" in clean.clean_applicants(raw, load_config())   # without offices: as before


def test_families_without_cpc_take_their_ipc_codes():
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3]})
    cpc = pd.DataFrame({"docdb_family_id": [1, 9], "cpc": ["C08L67/04", "C08L3/02"]})
    ipc = pd.DataFrame({"docdb_family_id": [1, 2, 2], "ipc": ["C08K5/00", "C08L3/02", "B65D65/46"]})
    out = clean.clean_cpc(cpc, families, ipc)
    assert out[["docdb_family_id", "cpc", "scheme"]].values.tolist() == [
        [1, "C08L67/04", "cpc"], [2, "C08L3/02", "ipc"], [2, "B65D65/46", "ipc"]]   # 1 keeps its CPC only
    assert out["subclass"].tolist() == ["C08L", "C08L", "B65D"]
    assert clean.clean_cpc(cpc, families)["scheme"].eq("cpc").all()


def test_exxonmobil_and_michelin_are_one_owner_each():
    names = pd.Series(["EXXONMOBIL CHEMICAL PATENTS", "EXXONMOBIL OIL CORP BAYTOWN", "EXXON RESEARCH AND ENGINEERING",
                       "MICHELIN RECHERCHE ET TECHNIQUE", "COMPAGNIE GENERALE DES ETABLISSEMENTS MICHELIN",
                       "MICHELIN JEAN"])
    types = pd.Series(["firm"] * 5 + ["individual"])
    cfg = load_config()
    owners = clean.owner_group(names, types, cfg["applicant_groups"], cfg["applicant_aliases"])
    assert owners.tolist() == ["EXXONMOBIL"] * 3 + ["MICHELIN"] * 2 + ["MICHELIN JEAN"]


def test_homonyms_are_split_by_first_office():
    cfg = load_config()
    cfg["applicant_homonyms"] = {"NORTHEASTERN UNIVERSITY": {"office": "CN", "name": "NORTHEASTERN UNIVERSITY SHENYANG",
                                                             "ctry": "CN"}}
    raw = pd.DataFrame({"docdb_family_id": [1, 2, 3],
                        "psn_id": [7, 7, 7],
                        "psn_name": ["NORTHEASTERN UNIVERSITY"] * 3,
                        "psn_sector": ["UNIVERSITY"] * 3,
                        "ctry": ["US", "US", None]})
    first = pd.Series({1: "US", 2: "CN", 3: "CN"})
    out = clean.clean_applicants(raw, cfg, first).set_index("docdb_family_id")
    assert out.loc[1, "applicant"] == "NORTHEASTERN UNIVERSITY" and out.loc[1, "ctry"] == "US"
    assert (out.loc[[2, 3], "applicant"] == "NORTHEASTERN UNIVERSITY SHENYANG").all()
    assert (out.loc[[2, 3], "ctry"] == "CN").all()
    # without first offices nothing is split
    assert clean.clean_applicants(raw, cfg)["applicant"].eq("NORTHEASTERN UNIVERSITY").all()


def test_metal_only_families_are_found_and_polymers_kept():
    cfg = load_config()
    cpc = pd.DataFrame({"docdb_family_id": [1, 1, 2, 2, 3, 3, 4, 5],
                        "cpc": ["C22C23/00", "A61L31/148", "C22C23/04", "C08L67/04", "A61L31/022", "A61L31/10",
                                "A61L27/047", "C08G63/08"]})
    # 1: Mg alloy, resorbable: out; 2: alloy and PLA: kept; 3: metal stent with a polymer coating: kept;
    # 4: metal implant material only: out; 5: polymer only: kept
    assert list(clean.metal_only(cpc, cfg["exclude_metals"])) == [1, 4]
    assert clean.metal_only(cpc, None).empty
