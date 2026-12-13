import importlib

import pandas as pd
import pytest

from config import load_config

rec = importlib.import_module("07_recommend")


@pytest.fixture
def cfg():
    cfg = load_config()
    cfg["segments"] = {"medical_resorbable": {}, "bio_packaging": {}}
    return cfg


def make_data():
    """J&J and MEDCO file in medical (A61L), PACKCO in packaging (B65D); MEDCO cites J&J, J&J cites PACKCO."""
    families = pd.DataFrame({"docdb_family_id": range(1, 9), "year": [2016, 2017, 2018, 2019, 2016, 2017, 2018, 2010]})
    applicants = pd.DataFrame({
        "docdb_family_id": [1, 2, 3, 4, 5, 6, 7, 8, 4],
        "applicant": ["JOHNSON & JOHNSON", "JOHNSON & JOHNSON", "MEDCO", "MEDCO", "PACKCO", "PACKCO", "PACKCO",
                      "MEDCO", "JOHNSON & JOHNSON"]})
    cpc = pd.DataFrame({"docdb_family_id": range(1, 9),
                        "subclass": ["A61L"] * 4 + ["B65D"] * 3 + ["A61L"],
                        "main_group": ["A61L31", "A61L31", "A61L31", "A61L27", "B65D65", "B65D65", "B65D81", "A61L31"]})
    segments = pd.DataFrame({"docdb_family_id": range(1, 9),
                             "segment": ["medical_resorbable"] * 4 + ["bio_packaging"] * 3 + ["medical_resorbable"]})
    citations = pd.DataFrame({"docdb_family_id": [1, 5, 3], "citing_family_id": [3, 2, 6], "citing_year": 2019})
    return {"families": families, "applicants": applicants, "cpc": cpc, "segments": segments,
            "forward_citations": citations}


def test_profile_of_the_firms(cfg):
    d = make_data()
    firms = pd.DataFrame({"quadrant": ["Leaders", "Visionaries", "Challengers"]},
                         index=["MEDCO", "PACKCO", "JOHNSON & JOHNSON"])
    table, groups = rec.profile(d, cfg, firms)
    # RTA: MEDCO has all its window families in medical (2 of 2), the sector 4 of 7
    assert table.loc["MEDCO", "rta_medical_resorbable"] == pytest.approx(1 / (4 / 7))
    assert table.loc["PACKCO", "proximity"] == 0 and table.loc["MEDCO", "proximity"] > 0.9
    assert table.loc["JOHNSON & JOHNSON", "proximity"] == pytest.approx(1)
    assert table.loc["PACKCO", "complement"] == 1 and table.loc["MEDCO", "complement"] == 0
    assert table.loc["PACKCO", "jj_cites_firm"] == 1 and table.loc["MEDCO", "firm_cites_jj"] == 1
    assert table.loc["MEDCO", "co_filed"] == 1                  # family 4 filed with J&J
    assert table.loc["MEDCO", "centrality"] == 1                 # cited by PACKCO only
    assert table.loc["MEDCO", "years_active"] == 3 and table.loc["MEDCO", "first_year"] == 2010
    assert set(groups.loc[groups["applicant"].eq("PACKCO"), "main_group"]) == {"B65D65", "B65D81"}


def test_families_left_out_by_the_filter_do_not_count(cfg):
    d = make_data()
    d["families"] = d["families"][d["families"]["docdb_family_id"] != 7]     # labelled not bioplastics
    firms = pd.DataFrame({"quadrant": ["Visionaries", "Challengers"]}, index=["PACKCO", "JOHNSON & JOHNSON"])
    table, groups = rec.profile(d, cfg, firms)
    assert "B65D81" not in set(groups["main_group"])                        # family 7 was PACKCO's only B65D81
