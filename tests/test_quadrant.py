import importlib

import numpy as np
import pandas as pd

from config import load_config

quad = importlib.import_module("06_quadrant")


def make_tables(tmp_path):
    present = pd.DataFrame({"is_client": [False, False, False, False, True], "type": "firm", "country": "US",
                            "families": [50, 40, 30, 20, 60], "present_score": [0.9, 0.8, 0.2, 0.1, 0.7],
                            "selected_by": "top"}, index=["A", "B", "C", "D", "JOHNSON & JOHNSON"])
    future = pd.DataFrame({"future_score": [0.8, 0.2, 0.9, 0.1, 0.3], "signals_scored": 6}, index=present.index)
    present.to_csv(tmp_path / "present_score.csv")
    future.to_csv(tmp_path / "future_score.csv")
    return quad.load_scores(tmp_path)


def test_quadrants_split_at_the_medians_of_the_targets(tmp_path):
    cfg = load_config()
    cfg["quadrant"] = dict(cfg["quadrant"], recommended="C")
    table, x0, y0 = quad.place(make_tables(tmp_path), cfg)
    assert (x0, y0) == (0.5, 0.5)                        # the client (0.3, 0.7) does not move the lines
    assert table["quadrant"].to_dict() == {"A": "Leaders", "B": "Challengers", "C": "Visionaries",
                                           "D": "Niche players", "JOHNSON & JOHNSON": "Challengers"}
    assert table.loc["C", "recommended"] and not table.loc["A", "recommended"]
    assert table.loc["JOHNSON & JOHNSON", "label"] == "J&J (client)"


def test_labels():
    names = {"P AND G PROCTER AND GAMBLE": "P&G"}
    assert quad.label("P AND G PROCTER AND GAMBLE", names) == "P&G"
    assert quad.label("SUMITOMO CHEMICAL", names) == "Sumitomo Chemical"
    assert quad.label("CNRS X", names) == "CNRS X"
    assert len(quad.label("A VERY LONG NAME OF SOME RESEARCH INSTITUTE", names)) == 22


def test_plot_writes_the_figure(tmp_path):
    cfg = load_config()
    table, x0, y0 = quad.place(make_tables(tmp_path), cfg)
    quad.plot(table, x0, y0, cfg, tmp_path / "q.png")
    assert (tmp_path / "q.png").stat().st_size > 10_000


def test_axes_agreement_counts_against_independence(tmp_path):
    table, _, _ = quad.place(make_tables(tmp_path), load_config())
    rho, counts = quad.axes_agreement(table)
    assert round(rho, 2) == 0.4                         # ranks 4,3,2,1 against 3,2,4,1
    assert counts["firms"].to_dict() == {"Leaders": 1, "Challengers": 1, "Visionaries": 1, "Niche players": 1}
    assert counts["if_independent"].sum() == 4          # the client is not counted


def test_signal_overlap(tmp_path):
    make_tables(tmp_path)
    present = pd.read_csv(tmp_path / "present_score.csv", index_col=0)
    present["influence_pct"] = [0.9, 0.7, 0.3, 0.1, 0.5]
    present.to_csv(tmp_path / "present_score.csv")
    future = pd.read_csv(tmp_path / "future_score.csv", index_col=0)
    future["early_impact_pct"] = [0.8, 0.6, 0.4, 0.2, 0.1]
    future.to_csv(tmp_path / "future_score.csv")
    out = quad.signal_overlap(tmp_path)
    assert out.loc["early_impact", "influence"] == 1.0   # same order over the four targets


def test_vision_beyond_present_is_the_residual_on_the_targets(tmp_path):
    table, _, _ = quad.place(make_tables(tmp_path), load_config())
    r = quad.vision_beyond_present(table)
    targets = r.drop("JOHNSON & JOHNSON")
    assert abs(targets.sum()) < 1e-2                     # least squares residuals of the targets sum to 0
    assert r["C"] > 0 > r["B"]                           # C: weak today, high future; B: the reverse


def joint_setup():
    """The Step 4 test data, with offices per family for Step 3; window 2006-2012, T = 2012."""
    from test_future_score import make_data as future_data
    d = future_data()
    d["families"]["n_offices"] = [1 + i % 4 for i in range(len(d["families"]))]
    cfg = load_config()
    cfg["years"] = dict(cfg["years"], last_complete=2012, max=2014)
    cfg["present_score"] = dict(cfg["present_score"], first_year=2006)
    firms = pd.DataFrame({"is_client": [False, False, False, True]}, index=["GROWER", "FLAT", "THIRD", "SHRINKER"])
    flags = {"novel": quad.future.novel_families(d["cpc"], d["families"]),
             "global": quad.future.global_families(d["offices"], d["families"])}
    return d, cfg, firms, flags


def test_bootstrap_replay_gives_the_scores_of_steps_3_and_4():
    d, cfg, firms, flags = joint_setup()
    boot, replay = quad.quadrant_bootstrap(firms, d, cfg, flags, n=50, seed=1)
    targets = ~firms["is_client"]
    p, f = quad.present, quad.future
    fam = p.window_families(d["families"], cfg)
    areas = p.area_values(firms, d["applicants"], fam, d["cpc"], cfg)
    pct = pd.DataFrame({a: p.percentile_against(areas[a], areas.loc[targets, a]) for a in p.AREAS})
    expected_present = p.combine(pct, cfg["present_score"]["weights"]).round(3)
    sig = f.signals_at(2012, f.firm_rows(d["applicants"], cfg), d["families"], d["cpc"], flags,
                       d["forward_citations"], cfg).reindex(firms.index)
    expected_future = f.score(sig, cfg["future_score"]["weights"], targets)[1].round(3)
    assert np.allclose(replay["present_score"], expected_present, equal_nan=True)
    assert np.allclose(replay["future_score"], expected_future, equal_nan=True)
    shares = boot[list(quad.QUADRANTS.values())]
    assert np.allclose(shares.sum(axis=1), 1)
    assert (boot["future_p05"] <= boot["future_p95"]).all() and (boot["present_p05"] <= boot["present_p95"]).all()
    again, _ = quad.quadrant_bootstrap(firms, d, cfg, flags, n=50, seed=1)
    pd.testing.assert_frame_equal(boot, again)


def test_firm_segments_take_the_group_with_most_families():
    cfg = load_config()
    cfg["years"] = dict(cfg["years"], last_complete=2022)
    families = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4, 5, 6], "year": [2018, 2019, 2020, 2021, 2010, 2020]})
    applicants = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4, 5, 6], "applicant": ["A", "A", "A", "B", "B", "C"]})
    segments = pd.DataFrame({"docdb_family_id": [1, 2, 2, 3, 4, 5, 6],
                             "segment": ["medical_resorbable", "medical_resorbable", "pha_bio_production",
                                         "pla_polyhydroxy_acids", "bio_packaging", "medical_resorbable",
                                         "biodegradable_general"]})
    firms = pd.DataFrame(index=["A", "B", "C"])
    out = quad.firm_segments(firms, applicants, families, segments, cfg)
    assert out.loc["A", "segment"] == "Medical resorbables"          # 2 medical against 2 PLA and PHA: first listed
    assert out.loc["A", "share_pla_and_pha"] == 0.667                # family 2 counted once in the group
    assert out.loc["B", "segment"] == "Packaging and natural polymers"   # family 5 is before the window
    assert out.loc["C", "segment"] == "Other"                         # general tags are not a group


def test_full_figure_and_labels_do_not_overlap(tmp_path):
    cfg = load_config()
    table, x0, y0 = quad.place(make_tables(tmp_path), cfg)
    table = table.assign(segment=["PLA and PHA", "Medical resorbables", "Other", "PLA and PHA", "Medical resorbables"],
                         same_quadrant=[1.0, 0.5, 0.9, 1.0, 1.0], signals_scored=[6, 6, 3, 6, 6],
                         present_p05=table["present_score"] - 0.05, present_p95=table["present_score"] + 0.05,
                         future_p05=table["future_score"] - 0.05, future_p95=table["future_score"] + 0.05)
    cfg["quadrant"] = dict(cfg["quadrant"], competitors=["B"])
    quad.plot(table, x0, y0, cfg, tmp_path / "q.png")
    quad.plot(table, x0, y0, cfg, tmp_path / "p.png", labelled=["A"])
    assert (tmp_path / "q.png").stat().st_size > 10_000 and (tmp_path / "p.png").stat().st_size > 10_000
    pos = quad.label_positions(table, (0, 1), (0, 1), pd.Series(200.0, index=table.index))
    boxes = [(x, y, len(table.loc[n, "label"]) * 7.5 * 0.55 / 650, 7.5 * 1.3 / 480) for n, (x, y) in pos.items()]
    for i, (x, y, w, h) in enumerate(boxes):
        for a, b, wa, _ in boxes[i + 1:]:
            assert x + w < a or a + wa < x or abs(y - b) > h


def test_bootstrap_replay_with_the_llm_filter_matches_steps_3_and_4():
    """As in the PROD run with the LLM filter: flags on all families, every score on the kept ones."""
    d, cfg, firms, flags = joint_setup()
    p, f = quad.present, quad.future
    drop = d["families"]["docdb_family_id"].iloc[::5]                 # the families an LLM labelled 0
    kept = dict(d, families=d["families"][~d["families"]["docdb_family_id"].isin(drop)])
    _, replay = quad.quadrant_bootstrap(firms, kept, cfg, flags, n=10, seed=1)
    targets = ~firms["is_client"]
    fam = p.window_families(kept["families"], cfg)
    areas = p.area_values(firms, d["applicants"], fam, d["cpc"], cfg)
    pct = pd.DataFrame({a: p.percentile_against(areas[a], areas.loc[targets, a]) for a in p.AREAS})
    expected_present = p.combine(pct, cfg["present_score"]["weights"]).round(3)
    live = f.live_score(kept, cfg, flags, firms)                       # Step 4's live score on the kept families
    assert np.allclose(replay["present_score"], expected_present, equal_nan=True)
    assert np.allclose(replay["future_score"], live["future_score"].reindex(firms.index), equal_nan=True)
