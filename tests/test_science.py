import importlib

import numpy as np

sci = importlib.import_module("05b_science")


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_closeness_uses_only_papers_of_the_window_before_the_family():
    papers = unit([[1, 0], [1, 0.1], [0, 1], [0.1, 1]])
    paper_years = [2008, 2009, 2011, 2011]                  # the two papers close to [1, 0] are old
    fams = unit([[1, 0], [1, 0], [0, 1]])
    out = sci.closeness([2010, 2014, 2010], fams, paper_years, papers, years=3, k=1, min_papers=1)
    assert out[0] > 0.99                                     # 2010: papers of 2008-2010, the close one counts
    assert np.isnan(out[1])                                  # 2014: only papers of 2012-2014 count, and there are none
    assert out[2] < 0.2                                      # 2010: the papers close to [0, 1] are of 2011, later


def test_closeness_is_nan_with_too_few_papers_and_means_the_k_nearest():
    papers = unit([[1, 0], [0.6, 0.8], [0, 1]])
    fams = unit([[1, 0]])
    two = sci.closeness([2010], fams, [2010, 2010, 2010], papers, years=1, k=2, min_papers=1)
    assert two[0] == np.mean([1.0, 0.6])
    assert np.isnan(sci.closeness([2010], fams, [2010, 2010, 2010], papers, years=1, k=2, min_papers=5)[0])
