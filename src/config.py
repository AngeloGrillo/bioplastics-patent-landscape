"""Shared setup: sector definition from config/sector.yaml, paths and the PATSTAT session."""

from contextlib import contextmanager
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "config" / "sector.yaml"
DATA_DIR = ROOT / "data"
QUERIES_DIR = ROOT / "queries"
FIGURES_DIR = ROOT / "outputs" / "figures"
TABLES_DIR = ROOT / "outputs" / "tables"


def load_config(path=CONFIG_FILE):
    """sector.yaml as a dict, plus the derived values every step needs."""
    with open(path) as f:
        cfg = yaml.safe_load(f)
    years = cfg["years"]
    years["last_complete"] = years["max"] - years["truncated"]
    for route in ("core", "broad"):
        cfg[f"cpc_{route}"] = [code for seg in cfg["segments"].values() for code in seg.get(route, [])]
    cfg["keyword_segment"] = keyword_segment(cfg)
    return cfg


def keyword_segment(cfg):
    """Segment of each standalone keyword: from `keyword_segments`, else "unspecified"."""
    mapped = {term: seg for seg, terms in cfg.get("keyword_segments", {}).items() for term in terms}
    unknown = set(mapped) - set(cfg["keywords"])
    if unknown:
        raise ValueError(f"keyword_segments names terms that are not in keywords: {sorted(unknown)}")
    return {term: mapped.get(term, "unspecified") for term in cfg["keywords"]}


@contextmanager
def patstat_session(cfg):
    """PatstatClient and its ORM session, closed on exit. Only works on TIP, so it is imported here.

    Left to the client's destructor, the session closes at interpreter exit and prints a harmless traceback.
    """
    from epo.tipdata.patstat import PatstatClient

    patstat = PatstatClient(env=cfg["env"])
    try:
        yield patstat, patstat.orm()
    finally:
        patstat.close_session()


def ensure_dirs():
    for d in (DATA_DIR / "raw", DATA_DIR / "processed", QUERIES_DIR, FIGURES_DIR, TABLES_DIR):
        d.mkdir(parents=True, exist_ok=True)
