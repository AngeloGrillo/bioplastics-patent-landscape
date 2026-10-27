"""Step 4 · Future score of the selected firms (x-axis of the quadrant): our own algorithm.

Scores the last 1-2 years of published applications with forward-looking signals
(e.g. originality, novel CPC recombination, early entry in hot segments, text novelty).
Validation: freeze time at T, score with data available at T only, and compare with
what happened after T (5-year forward citations, grants, family growth) and with baselines.
"""

from config import load_config


def main():
    cfg = load_config()
    # TODO: ingredients -> score; backtest at T against the literature baselines
    raise NotImplementedError


if __name__ == "__main__":
    main()
