"""Step 0 · Extract the sector dataset from PATSTAT on TIP.

Runs only inside the EPO TIP platform. SQL lives in src/sql/; parameters in config/sector.yaml.
Output: data/raw/*.parquet (never committed).
"""
from pathlib import Path

from utils import load_config, path

SQL_DIR = Path(__file__).parent / "sql"


def get_client(env: str):
    from epo.tipdata.patstat import PatstatClient  # available only on TIP
    return PatstatClient(env=env)


def build_sector_query(cfg: dict) -> str:
    """Fill the sector query template with CPC codes, keywords and years from the config."""
    # TODO: build the WHERE clause from cfg["query"] (CPC prefixes OR/AND keywords)
    template = (SQL_DIR / "sector_applns.sql").read_text()
    raise NotImplementedError


def extract(cfg: dict) -> None:
    client = get_client(cfg["tip_env"])
    out = path(cfg, "raw")
    # TODO:
    # 1. sector application ids (tls201 + tls224 + tls202/203)
    # 2. CPC (tls224), applicants (tls206 + tls207), citations (tls212), texts (tls202/203)
    # 3. save each as out / "<table>.parquet"
    raise NotImplementedError


if __name__ == "__main__":
    extract(load_config())
