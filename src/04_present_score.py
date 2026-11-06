"""Step 3 · Present score (y-axis of the Magic Quadrant).

Influence     forward citations within N years / mean of CPC subclass × priority-year cohort
              (Hall, Jaffe & Trajtenberg 2001, 2005)
Volume        firm's families / all sector families (Ernst 1998)
Success       granted / filed, on filings old enough to be decided (Guellec & van Pottelsberghe 2000)
Globalization mean distinct jurisdictions per family (Harhoff, Scherer & Vopel 2003)
"""
import pandas as pd

from utils import load_config, read_clean


def influence(citations, families, family_cpc, family_applicants, cfg) -> pd.Series:
    raise NotImplementedError


def volume(family_applicants: pd.DataFrame) -> pd.Series:
    counts = family_applicants.groupby("applicant_name")["docdb_family_id"].nunique()
    total = family_applicants["docdb_family_id"].nunique()
    return counts / total


def success(families, family_applicants, cfg) -> pd.Series:
    raise NotImplementedError


def globalization(families: pd.DataFrame, family_applicants: pd.DataFrame) -> pd.Series:
    df = family_applicants.merge(families[["docdb_family_id", "n_jurisdictions"]], on="docdb_family_id")
    return df.groupby("applicant_name")["n_jurisdictions"].mean()


def normalise(s: pd.Series) -> pd.Series:
    """Min–max to [0, 1] so the indicators can be combined."""
    rng = s.max() - s.min()
    return (s - s.min()) / rng if rng else s * 0


def present_score(indicators: pd.DataFrame, weights: dict) -> pd.Series:
    norm = indicators.apply(normalise)
    return sum(norm[k] * w for k, w in weights.items())


def main(cfg: dict) -> None:
    # TODO: compute the four indicators for the selected firms, combine, save table
    raise NotImplementedError


if __name__ == "__main__":
    main(load_config())
