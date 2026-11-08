import importlib

import pandas as pd

validate = importlib.import_module("01b_validate_query")


def test_family_routes_keeps_most_reliable_route():
    rows = pd.DataFrame({
        "docdb_family_id": [1, 1, 2],
        "route": ["keyword", "core", "broad"],
        "segment": ["unassigned", "pla_polyhydroxy_acids", "natural_polymers"],
    })
    families = validate.family_routes(rows).set_index("docdb_family_id")
    assert families.loc[1, "route"] == "core"
    assert families.loc[1, "segment"] == "pla_polyhydroxy_acids"


def test_hand_decisions_survive_a_rerun_of_agree():
    sheet = pd.DataFrame({"docdb_family_id": [1, 2], "note": ["", ""], "is_bioplastic": [1.0, None]})
    previous = pd.DataFrame({"docdb_family_id": [1, 2], "is_bioplastic": [1, 0], "note": ["", "resolved 0"]})
    out = validate.keep_resolved(sheet, previous)
    assert out["is_bioplastic"].tolist() == [1, 0]
    assert out.loc[1, "note"] == "resolved 0"


def test_labels_follow_the_current_query():
    labelled = pd.DataFrame({"docdb_family_id": [1, 2, 3], "route": ["core"] * 3,
                             "segment": "x", "is_bioplastic": [1, 0, 1]})
    families = pd.DataFrame({"docdb_family_id": [1, 3], "route": ["core", "broad"], "segment": "y"})
    current = validate.current_routes(labelled, families).set_index("docdb_family_id")
    assert list(current.index) == [1, 3]                  # family 2 left the sector
    assert current.loc[3, "route"] == "broad"             # family 3 moved route, label kept
    assert current.loc[3, "is_bioplastic"] == 1


def test_stratified_sample_is_balanced_and_reproducible():
    families = pd.DataFrame({
        "docdb_family_id": range(1000),
        "route": ["core"] * 900 + ["broad"] * 60 + ["keyword"] * 40,
        "segment": "x",
    })
    sample = validate.stratified_sample(families, n=90, seed=31)
    assert sample["route"].value_counts().to_dict() == {"core": 30, "broad": 30, "keyword": 30}
    again = validate.stratified_sample(families, n=90, seed=31)
    assert sample["docdb_family_id"].tolist() == again["docdb_family_id"].tolist()


def test_labelling_sheet_shares_the_work_and_hides_the_route():
    sample = pd.DataFrame({
        "docdb_family_id": range(99),
        "route": ["core", "broad", "keyword"] * 33,
        "segment": "x", "appln_title": "t", "appln_abstract": "a",
    })
    names = ["A", "B", "C", "D", "E"]
    sheet = validate.labelling_sheet(sample, names)
    assert "route" not in sheet and "segment" not in sheet
    assert (sheet["labellers"] == "all").sum() == 9                  # 3 calibration families per route
    assert sheet["labellers"].str.contains(r"\+").sum() == 20        # 4 cross-checked per labeller
    workload = {n: (sheet["labellers"].eq("all") | sheet["labellers"].str.contains(n)).sum() for n in names}
    assert set(workload.values()) == {31}                             # 9 + 18 own + 4 of a neighbour


def test_consensus_leaves_disagreements_open():
    sheet = pd.DataFrame({"label_a": [1, 1, None, None], "label_b": [1, 0, 0, None]})
    result = validate.consensus(sheet)
    assert result[0] == 1 and pd.isna(result[1]) and result[2] == 0 and pd.isna(result[3])
    assert validate.label_pairs(sheet).values.tolist() == [[1, 1], [1, 0]]
