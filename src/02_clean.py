"""Step 0 · Clean: DOCDB families, priority year, applicant harmonisation, truncation flag.

Input: data/raw/*.parquet. Output: data/clean/*.parquet following the data contract in the README.
"""
import pandas as pd

from utils import load_config, path


def build_families(appln: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """One row per DOCDB family: earliest priority year, n_jurisdictions, granted, truncated."""
    raise NotImplementedError


def harmonise_applicants(persons: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Use PSN/HAN names, then apply cfg['cleaning']['applicant_aliases']."""
    raise NotImplementedError


def flag_truncated(families: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    last = cfg["years"]["end"]
    n = cfg["years"]["truncated_last_n"]
    families["truncated"] = families["priority_year"] > last - n
    return families


def main(cfg: dict) -> None:
    raw, clean = path(cfg, "raw"), path(cfg, "clean")
    # TODO: read raw tables, build the five clean tables, write them to clean/
    raise NotImplementedError


if __name__ == "__main__":
    main(load_config())
