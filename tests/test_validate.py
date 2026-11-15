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
    assert out.loc[1, "decision"] == "team"


def test_an_old_label_on_a_new_disagreement_stays_provisional():
    sheet = pd.DataFrame({"docdb_family_id": [1], "note": ["new doubt"], "is_bioplastic": [None]})
    previous = pd.DataFrame({"docdb_family_id": [1], "is_bioplastic": [1], "note": ["Claude: film"], "decision": ["agreed"]})
    out = validate.keep_resolved(sheet, previous)
    assert out.loc[0, "is_bioplastic"] == 1 and out.loc[0, "decision"] == "provisional"
    assert out.loc[0, "note"] == "new doubt"                 # not a team decision: the old note is not carried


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


def test_family_routes_do_not_depend_on_row_order():
    rows = pd.DataFrame({
        "docdb_family_id": [1, 1, 1],
        "route": ["keyword"] * 3,
        "segment": ["unspecified", "pla_polyhydroxy_acids", "pha_bio_production"],
    })
    for seed in range(5):
        shuffled = rows.sample(frac=1, random_state=seed)
        assert validate.family_routes(shuffled)["segment"].tolist() == ["pha_bio_production"]


def test_stratified_sample_repeats_whatever_order_the_database_returns():
    families = pd.DataFrame({"docdb_family_id": range(300), "route": ["core", "broad", "keyword"] * 100})
    again = families.sample(frac=1, random_state=7)
    one = validate.stratified_sample(families, n=30, seed=31)
    two = validate.stratified_sample(again, n=30, seed=31)
    assert one["docdb_family_id"].tolist() == two["docdb_family_id"].tolist()


def test_best_text_skips_blank_and_foreign_members():
    texts = pd.DataFrame({
        "docdb_family_id": [1, 1, 1, 2, 3],
        "appln_abstract": [None, "kort tekst", "an english abstract", "only korean", " "],
        "appln_abstract_lg": ["en", "da", "en", "ko", "en"],
    })
    best = validate.best_text(texts, "appln_abstract", "appln_abstract_lg")
    assert best[1] == "an english abstract"
    assert best[2] == "only korean"                         # a foreign text is better than none
    assert 3 not in best.index                              # blank is no text


def test_in_window_keeps_patents_of_invention_in_the_years():
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4], "route": "core"})
    raw = pd.DataFrame({"docdb_family_id": [1, 2, 3], "year": [1998, 2010, 2025]})   # 4: utility model only
    kept = validate.in_window(families, raw, {"min": 2000, "max": 2025})
    assert kept["docdb_family_id"].tolist() == [2, 3]


def test_player_of_matches_like_patterns():
    names = pd.Series(["NOVAMONT S.P.A.", "BIO-ON S.P.A.", "BIO-ONE SCIENTIFIC", "DANIMER IPCO, LLC"])
    players = validate.player_of(names, ["NOVAMONT%", "BIO-ON S%", "DANIMER%"])
    assert players.tolist()[:2] == ["NOVAMONT%", "BIO-ON S%"]
    assert pd.isna(players[2])                              # BIO-ON S% does not catch BIO-ONE
    assert players[3] == "DANIMER%"


def test_recall_table_leaves_each_player_out():
    known = pd.DataFrame({"player": ["A"] * 4 + ["B"] * 6, "caught": [True] * 4 + [True, True] + [False] * 4})
    table = validate.recall_table(known)
    assert table.loc["all", "recall"] == 0.6
    assert table.loc["A", "recall"] == 1.0
    assert table.loc["B", "recall_without"] == 1.0          # without B, only A's families are left
    assert round(table.loc["A", "recall_without"], 3) == round(2 / 6, 3)


def test_plasticizer_only_finds_families_that_a_plasticizer_let_in():
    texts = pd.DataFrame({
        "docdb_family_id": [1, 2, 3, 4],
        "appln_title": ["Biodegradable plasticizer for PVC", "Biodegradable plastic bag",
                        "Bioplasticiser from soy oil", "Biodegradable plasticizer for polylactide"],
        "appln_abstract": ["", "", "", ""],
    })
    rows = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4, 1], "route": ["keyword"] * 4 + ["keyword"],
                         "segment": "unspecified"})
    keywords = ["biodegradable plastic", "bioplastic", "polylact"]
    found = validate.plasticizer_only(texts, rows, keywords)
    assert sorted(found["docdb_family_id"]) == [1, 3]       # 2 is a real plastic; 4 also says polylactide
    rows_with_code = pd.concat([rows, pd.DataFrame({"docdb_family_id": [1], "route": ["core"], "segment": "x"})])
    assert sorted(validate.plasticizer_only(texts, rows_with_code, keywords)["docdb_family_id"]) == [3]   # a code keeps 1 in


def test_spot_sample_draws_the_code_and_the_new_keyword_families():
    texts = pd.DataFrame({
        "docdb_family_id": [1, 2, 3, 4, 5, 6],
        "appln_title": ["Resorbable implant", "PLLA", "PLLA", "Absorbable polymer stent", "Old one", "Cell sheet"],
        "appln_abstract": ["a", "poly-l-lactic acid film", "poly-l-lactic acid and polylactide", "b", "polylactide", None],
    })
    rows = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4, 5, 6], "segment": "x",
                         "route": ["core", "keyword", "keyword", "keyword", "keyword", "core"]})
    cpc = pd.DataFrame({"docdb_family_id": [1, 6, 4], "cpc": ["A61L27/58", "A61L27/58", "A61L31/148"]})
    sample, sizes = validate.spot_sample(texts, rows, cpc, [1, 2, 3, 4, 5, 6], "A61L27/58",
                                         ["polylact", "poly-l-lactic", "absorbable polymer"],
                                         ["poly-l-lactic", "absorbable polymer"], n=5, seed=31)
    groups = sample.groupby("group")["docdb_family_id"].apply(sorted).to_dict()
    assert groups["A61L27/58"] == [1]                       # 6 has no abstract
    assert groups["new keywords"] == [2, 4]                 # 3 also has an old keyword, 5 only old ones
    assert sizes == {"A61L27/58": 1, "new keywords": 2}


def test_ipc_candidates_apply_our_rules_to_families_without_cpc():
    cfg = {
        "keywords": ["polylact"], "context_keywords": ["biodegradab"],
        "segments": {
            "pla": {"core": ["C08L67/04"]},
            "medical": {"broad": ["A61L27/58"], "broad_context": ["resorbab"]},
            "pack": {"broad": ["B65D65/466"]},
        },
    }
    ipc_rows = pd.DataFrame({
        "docdb_family_id": [1, 2, 3, 4, 5, 6, 6],
        "ipc": ["C08L67/04", "A61L27/58", "A61L27/58", "B65D65/466", "C08L67/04", "B65D65/466", "C08L67/04"],
        "appln_auth": ["CN", "CN", "CN", "KR", "CN", "CN", "CN"],
    })
    texts = pd.DataFrame({
        "docdb_family_id": [2, 3, 4],
        "appln_title": ["Bone screw", "Bone screw", "Box"],
        "appln_abstract": ["of a resorbable copolymer", "of titanium", "made of resorbable pulp"],
    })
    fam = validate.ipc_candidates(ipc_rows, has_cpc=[5], sector_ids=[6], texts=texts, cfg=cfg).set_index("docdb_family_id")
    assert 5 not in fam.index                               # has CPC: our CPC rules already decide it
    assert fam.loc[1, "would_enter"]                        # core code alone, even without English text
    assert fam.loc[2, "would_enter"]                        # broad code, the segment's own context word
    assert not fam.loc[3, "would_enter"]                    # broad code without a context word
    assert not fam.loc[4, "would_enter"]                    # "resorbab" counts for the medical segment only
    assert fam.loc[6, "in_sector"] and not fam.loc[6, "would_enter"]   # already in by keyword
    assert fam.loc[6, "route"] == "core" and fam.loc[6, "codes"] == "B65D65/466,C08L67/04"


def test_codes_of_needs_the_whole_code():
    symbols = pd.Series(["A61L31/14", "A61L31/148", "C08L67/04", "C08L67/02"])
    assert validate.codes_of(symbols, ["A61L31/148", "C08L67/04"]).tolist() == ["", "A61L31/148", "C08L67/04", ""]
def test_family_routes_put_ipc_last():
    rows = pd.DataFrame({"docdb_family_id": [1, 1, 2], "route": ["ipc", "keyword", "ipc"],
                         "segment": ["pla_polyhydroxy_acids", "unspecified", "bio_packaging"]})
    assert validate.family_routes(rows).set_index("docdb_family_id")["route"].to_dict() == {1: "keyword", 2: "ipc"}


def test_load_labels_adds_the_route_samples(tmp_path, monkeypatch):
    pd.DataFrame({"docdb_family_id": [1, 2], "route": "core", "is_bioplastic": [1, 0]}).to_csv(
        tmp_path / "sample_labelled.csv", index=False)
    pd.DataFrame({"docdb_family_id": [2, 3], "route": "ipc", "is_bioplastic": [1, 1]}).to_csv(
        tmp_path / "ipc_spot_check_labelled.csv", index=False)
    labels = validate.load_labels(tmp_path).set_index("docdb_family_id")
    assert list(labels.index) == [1, 2, 3]
    assert labels.loc[2, "is_bioplastic"] == 0              # the stratified sample's label wins
    monkeypatch.setattr(validate, "EXTRA_LABELS", ["missing.csv"])
    assert len(validate.load_labels(tmp_path)) == 2         # a missing extra file is skipped
