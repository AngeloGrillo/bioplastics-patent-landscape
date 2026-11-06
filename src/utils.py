"""Shared helpers: config loading, paths, I/O."""
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "sector.yaml"


def load_config(path: Path = CONFIG_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def path(cfg: dict, key: str) -> Path:
    """Absolute path for a key in cfg['paths'], created if missing."""
    p = ROOT / cfg["paths"][key]
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_clean(cfg: dict, name: str) -> pd.DataFrame:
    return pd.read_parquet(path(cfg, "clean") / f"{name}.parquet")


def write_table(cfg: dict, df: pd.DataFrame, name: str) -> None:
    df.to_csv(path(cfg, "tables") / f"{name}.csv", index=False)


def save_figure(cfg: dict, fig, name: str) -> None:
    fig.savefig(path(cfg, "figures") / f"{name}.png", dpi=200, bbox_inches="tight")
