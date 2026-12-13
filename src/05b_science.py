"""Step 4 · Closeness to science, the seventh signal of the future score (lecture 6, "Rule 3").

    python src/05b_science.py     # on TIP, after 02_clean.py and 01_extract.py text; before 05_future_score.py

How close each family is to the science of the field when it was filed. The lecture's recipe: find the
papers of the field, link each new filing to them by text (Sentence-BERT), and compare each firm's share
of filings close to them with its competitors'. Here:

    papers     the bioplastics papers of angelo_paper_similarity.ipynb (OpenAlex, English journal articles
               from 2000 with an abstract, keyword AND OpenAlex topic T10661), `future_score.science.papers`
    window     only papers published in the `years` years up to the family's priority year: none after
               the filing, so the signal at T uses nothing published after T
    closeness  mean cosine of the family's title and abstract with its `k` nearest papers of that window
               (lecture 6: "a paper among the 5 closest"); no value with fewer than `min_papers` papers
               or without an English abstract

Two simplifications, stated in docs/step4_future_score.md: the lecture asks for the papers "becoming
fundamental" (fastest growing citations); the corpus has no citations per year, so all recent papers of
the field count. And the encoder was trained after the backtest years, so it may already "know" some later
vocabulary (lecture 6, limitation 2).

Output: data/processed/science_<env>.parquet (docdb_family_id, science), read by 05_future_score.py.
Embeddings are cached next to it, so a rerun only encodes new texts.
"""

import importlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from config import DATA_DIR, ROOT, load_config

present = importlib.import_module("04_present_score")
future = importlib.import_module("05_future_score")


def closeness(fam_years, fam_vecs, paper_years, paper_vecs, years=5, k=5, min_papers=20):
    """Mean cosine of each family with its k nearest papers published in the `years` years up to the
    family's priority year. Vectors must be L2-normalised. NaN where the window has too few papers."""
    fam_years, paper_years = np.asarray(fam_years), np.asarray(paper_years)
    out = np.full(len(fam_years), np.nan)
    for y in np.unique(fam_years):
        papers = paper_vecs[(paper_years <= y) & (paper_years > y - years)]
        if len(papers) < max(k, min_papers):
            continue
        rows = fam_years == y
        sims = fam_vecs[rows] @ papers.T
        out[rows] = np.sort(sims, axis=1)[:, -k:].mean(axis=1)
    return out


def encode(texts, ids, model_name, cache):
    """L2-normalised vectors of `texts`, cached by id in `cache` (.npz): only texts not cached are encoded."""
    ids = np.asarray(ids)
    if ids.dtype == object:                       # paper ids are text: a fixed-width string array saves and reloads
        ids = ids.astype(str)
    have_ids, have = np.array([], dtype=ids.dtype), np.zeros((0, 0), dtype="float32")
    if cache.exists():
        saved = np.load(cache, allow_pickle=False)
        have_ids, have = saved["ids"], saved["vectors"]
    known = dict(zip(have_ids.tolist(), range(len(have_ids))))
    todo = [i for i, x in enumerate(ids.tolist()) if x not in known]
    if todo:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(model_name, device="cpu")
        new = model.encode([texts[i] for i in todo], batch_size=64, show_progress_bar=True,
                           normalize_embeddings=True).astype("float32")
        have_ids = np.concatenate([have_ids, ids[todo]]) if len(have_ids) else ids[todo]
        have = np.vstack([have, new]) if have.size else new
        np.savez_compressed(cache, ids=have_ids, vectors=have)
        known = dict(zip(have_ids.tolist(), range(len(have_ids))))
    return have[[known[x] for x in ids.tolist()]]


def main():
    cfg = load_config()
    env = cfg["env"].lower()
    s = cfg["future_score"]["science"]
    f = cfg["future_score"]
    first = min(f["backtest_years"]) - f["recent_years"] + 1          # the earliest recent family a signal reads
    last = cfg["years"]["last_complete"]

    data = present.load_processed(cfg, names=("families", "applicants"))
    rows = future.firm_rows(data["applicants"], cfg)
    fam = data["families"][data["families"]["year"].between(first, last)
                           & data["families"]["docdb_family_id"].isin(rows["docdb_family_id"])]
    text = pd.read_parquet(DATA_DIR / "raw" / f"text_{env}.parquet").drop_duplicates("docdb_family_id")
    fam = fam.merge(text[["docdb_family_id", "appln_title", "appln_abstract"]], on="docdb_family_id")
    fam = fam[fam["appln_abstract"].notna()]
    fam_text = (fam["appln_title"].fillna("") + ". " + fam["appln_abstract"]).str.strip().tolist()

    papers_path = ROOT / s["papers"]
    if not papers_path.exists():
        sys.exit(f"{papers_path} missing: run section 1 of notebooks/angelo_paper_similarity.ipynb on TIP")
    papers = pd.read_parquet(papers_path).dropna(subset=["year"]).drop_duplicates("id")
    papers_text = (papers["title"].fillna("") + ". " + papers["abstract"].fillna("")).str.strip().tolist()

    short = s["model"].split("/")[-1]
    out_dir = DATA_DIR / "processed"
    print(f"Step 4 science | env {cfg['env']} | {len(fam):,} families {first}-{last} of scorable applicants "
          f"with an English abstract | {len(papers):,} papers | {s['model']}")
    fam_vecs = encode(fam_text, fam["docdb_family_id"].to_numpy(), s["model"], out_dir / f"emb_science_{env}_{short}.npz")
    paper_vecs = encode(papers_text, papers["id"].astype(str).to_numpy(), s["model"],
                        papers_path.parent / f"emb_science_papers_{short}.npz")

    fam["science"] = closeness(fam["year"].to_numpy(), fam_vecs, papers["year"].astype(int).to_numpy(), paper_vecs,
                               years=s["years"], k=s["k"], min_papers=s.get("min_papers", 20))
    fam[["docdb_family_id", "science"]].to_parquet(out_dir / f"science_{env}.parquet", index=False)

    per_year = pd.DataFrame({
        "papers_in_window": [int(((papers["year"] <= y) & (papers["year"] > y - s["years"])).sum())
                             for y in range(first, last + 1)],
        "families": fam.groupby("year").size().reindex(range(first, last + 1), fill_value=0),
        "closeness_mean": fam.groupby("year")["science"].mean().reindex(range(first, last + 1)).round(3),
    }, index=pd.Index(range(first, last + 1), name="year"))
    print(per_year.to_string())
    print(f"-> {out_dir / f'science_{env}.parquet'} ({fam['science'].notna().sum():,} families with a value)")


if __name__ == "__main__":
    main()
