"""Step 4 · Future score (x-axis of the Magic Quadrant): our own algorithm.

Scores the last N years of published applications with forward-looking signals.
Candidate ingredients: originality, novel CPC recombination, early filing in hot subfields,
text-based novelty. Validation: freeze time at T, compute the score with data available at T,
compare with what happened after T and with literature baselines.
"""
import pandas as pd

from utils import load_config, read_clean


def originality(citations: pd.DataFrame, family_cpc: pd.DataFrame) -> pd.Series:
    """1 − Σ s² over the CPC subclasses of cited patents (Trajtenberg, Henderson & Jaffe 1997)."""
    raise NotImplementedError


def novel_cpc_pairs(family_cpc: pd.DataFrame, families: pd.DataFrame) -> pd.Series:
    """Number of CPC pairs never seen before the family's priority year (Fleming 2001)."""
    raise NotImplementedError


def future_score(families, family_cpc, citations, texts, cfg, as_of_year=None) -> pd.Series:
    """Firm-level future score using only data up to as_of_year (None = latest)."""
    raise NotImplementedError


def backtest(cfg: dict) -> pd.DataFrame:
    """Freeze at T, score, then correlate with outcomes after T vs baselines."""
    raise NotImplementedError


def main(cfg: dict) -> None:
    raise NotImplementedError


if __name__ == "__main__":
    main(load_config())
