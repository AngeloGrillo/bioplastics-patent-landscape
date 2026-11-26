import importlib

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
