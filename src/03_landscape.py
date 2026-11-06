"""Steps 1–2 · Sector landscape and competitive landscape.

Step 1: volumes over time, CPC subclass mix, geography.
Step 2: concentration (HHI), new entrants and exits, subfield growth.
"""
import pandas as pd

from utils import load_config, read_clean


def families_per_year(families: pd.DataFrame) -> pd.DataFrame:
    return families.groupby("priority_year").size().rename("n_families").reset_index()


def cpc_mix(family_cpc: pd.DataFrame, families: pd.DataFrame) -> pd.DataFrame:
    """Share of families by CPC subclass and priority year."""
    raise NotImplementedError


def hhi(shares: pd.Series) -> float:
    """Herfindahl–Hirschman Index from market shares (0–1). Returns a value in [0, 1]."""
    return float((shares ** 2).sum())


def hhi_by_year(family_applicants: pd.DataFrame, families: pd.DataFrame) -> pd.DataFrame:
    raise NotImplementedError


def new_entrants(family_applicants: pd.DataFrame, families: pd.DataFrame) -> pd.DataFrame:
    """Applicants filing for the first time each year, and their share of families."""
    raise NotImplementedError


def main(cfg: dict) -> None:
    families = read_clean(cfg, "families")
    # TODO: compute and save figures/tables for Steps 1–2
    raise NotImplementedError


if __name__ == "__main__":
    main(load_config())
