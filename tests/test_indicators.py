"""Unit tests for the indicators. Add one test per indicator as you implement it."""
import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))


def load(name):
    spec = importlib.util.spec_from_file_location(name, SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


landscape = load("03_landscape")
present = load("04_present_score")


def test_hhi_monopoly():
    assert landscape.hhi(pd.Series([1.0])) == pytest.approx(1.0)


def test_hhi_equal_shares():
    assert landscape.hhi(pd.Series([0.25] * 4)) == pytest.approx(0.25)


def test_volume_shares_sum_to_one_without_coapplicants():
    fa = pd.DataFrame({"docdb_family_id": [1, 2, 3, 4], "applicant_name": ["A", "A", "B", "C"]})
    v = present.volume(fa)
    assert v["A"] == pytest.approx(0.5)
    assert v.sum() == pytest.approx(1.0)


def test_globalization_mean_jurisdictions():
    fam = pd.DataFrame({"docdb_family_id": [1, 2], "n_jurisdictions": [1, 3]})
    fa = pd.DataFrame({"docdb_family_id": [1, 2], "applicant_name": ["A", "A"]})
    assert present.globalization(fam, fa)["A"] == pytest.approx(2.0)


def test_normalise_range():
    s = present.normalise(pd.Series([2.0, 4.0, 6.0]))
    assert s.min() == 0 and s.max() == 1
