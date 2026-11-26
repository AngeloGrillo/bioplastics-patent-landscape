"""Step 3 · Present score of the selected firms (y-axis of the quadrant). Run after 02_clean.py.

    python src/04_present_score.py      # -> outputs/tables/present_score.csv, present_score_sensitivity.csv

Firms: the `present_score.top` largest applicants by fractional families in the window
(`present_score.first_year` to the last complete year), of the types in `present_score.types`, with at
least `min_families` families, plus the `segment_top` largest of each segment; with `select_by:
international` (the default since the second run) "largest" counts only the families filed at
`min_offices` or more offices, the ones that can protect the client in its markets. The client is
added as a benchmark and never counts as a target.

Four areas, one indicator each, computed on the firm's families in the window (full count):
- Influence: mean forward citations relative to the cohort of the same main CPC subclass, priority
  year and office group (Hall, Jaffe & Trajtenberg, 2001). The cohort removes the age effect: a 2021
  family is compared with other 2021 families, so recent firms are not penalised for having had less
  time to be cited; families first filed in China form their own cohort (`cohort_offices`).
- Volume: fractional families of the firm / all sector families in the window.
- Success: grant rate on the families old enough to have been decided (indicators.grant_rate).
- Globalisation: mean number of distinct filing offices per family (WO not counted).

Each area becomes a percentile among the target firms (mid-rank for ties), so a single giant does
not flatten the others; the score is the weighted mean of the percentiles available. A firm with an
area undefined (no family old enough for the grant rate) is scored on the others and flagged.
The sensitivity table shows how much the ranking moves when an area is dropped or doubled.
"""

import numpy as np
import pandas as pd

from config import DATA_DIR, TABLES_DIR, ensure_dirs, load_config
from indicators import grant_rate, relative_citations

AREAS = ("influence", "volume", "success", "globalisation")


def load_processed(cfg, names=("families", "applicants", "cpc", "segments")):
    env = cfg["env"].lower()
    return {name: pd.read_parquet(DATA_DIR / "processed" / f"{name}_{env}.parquet") for name in names}


def window_families(families, cfg):
    """The families of the window: first_year .. last complete year."""
    first, last = cfg["present_score"]["first_year"], cfg["years"]["last_complete"]
    return families[families["year"].between(first, last)]


def main_subclass(cpc):
    """Most frequent CPC subclass of each family (ties: alphabetical), the cohort for citations."""
    counts = cpc.groupby(["docdb_family_id", "subclass"]).size().rename("n").reset_index()
    counts = counts.sort_values(["docdb_family_id", "n", "subclass"], ascending=[True, False, True])
    return counts.drop_duplicates("docdb_family_id").set_index("docdb_family_id")["subclass"]


def family_influence(families, cpc, cohort_offices=()):
    """Forward citations of each family relative to its cohort (main subclass x priority year x office).

    The office part keeps apart the families first filed at `cohort_offices` (e.g. CN), whose
    examiners cite mostly domestic patents; all other families share one cohort. Families without a
    class form a cohort of their own per year, so they are not dropped.
    """
    df = families[["docdb_family_id", "year", "fwd_cites"]].copy()
    df["cpc_subclass"] = df["docdb_family_id"].map(main_subclass(cpc)).fillna("none")
    office = families["first_office"] if "first_office" in families else pd.Series(None, index=families.index)
    df["office"] = office.where(office.isin(list(cohort_offices)), "other")
    df["influence"] = relative_citations(df, cites_col="fwd_cites", cohort_cols=("cpc_subclass", "year", "office"))
    return df.set_index("docdb_family_id")["influence"]


def largest(table, n, min_families):
    """The n largest rows by fractional families, among those with at least min_families (full count)."""
    eligible = table[table["families"] >= min_families]
    return eligible.sort_values(["families_fractional", "families"], ascending=False).head(n)


def count_families(rows):
    """Full and fractional families per applicant."""
    return rows.groupby("applicant").agg(families=("docdb_family_id", "nunique"), families_fractional=("share", "sum"))


def select_firms(applicants, families, cfg, segments=None):
    """Applicants scored: one row each with type, main country, client flag, full and fractional families.

    Targets: the `top` largest (at least `min_families`), plus the `segment_top` largest of each
    segment (at least `segment_min_families` in it), so that small segments keep their players;
    `selected_by` says why each is there. With `select_by: international`, "largest" counts only the
    families filed at `min_offices` or more offices (`families_international`). The client is appended
    whatever its size.
    """
    p = cfg["present_score"]
    rows = applicants[applicants["docdb_family_id"].isin(families["docdb_family_id"])]
    rows = rows[rows["type"].isin(p["types"]) | rows["is_client"]]
    abroad = families.loc[families["n_offices"] >= p.get("min_offices", 2), "docdb_family_id"]
    intl = count_families(rows[rows["docdb_family_id"].isin(abroad)]).add_suffix("_international")
    firms = count_families(rows).join(intl).fillna({"families_international": 0, "families_fractional_international": 0})
    firms = firms.join(rows.groupby("applicant")["is_client"].any())
    international = p.get("select_by", "all") == "international"
    pool = rows[rows["docdb_family_id"].isin(abroad)] if international else rows
    firms["type"] = rows.groupby("applicant")["type"].agg(lambda t: t.value_counts().index[0])
    by_country = rows.dropna(subset=["ctry"]).groupby(["applicant", "ctry"])["share"].sum().reset_index()
    by_country = by_country.sort_values(["applicant", "share", "ctry"], ascending=[True, False, True])
    firms["country"] = by_country.drop_duplicates("applicant").set_index("applicant")["ctry"]   # largest share

    others = pool[~pool["is_client"]]
    reasons = {firm: ["top"] for firm in largest(count_families(others), p["top"], p["min_families"]).index}
    if segments is not None and p.get("segment_top"):
        member = others.merge(segments[["docdb_family_id", "segment"]].drop_duplicates(), on="docdb_family_id")
        for seg in cfg["segments"]:
            in_seg = count_families(member[member["segment"] == seg])
            for firm in largest(in_seg, p["segment_top"], p["segment_min_families"]).index:
                reasons.setdefault(firm, []).append(seg)
    targets = firms.loc[list(reasons)].assign(selected_by=[", ".join(r) for r in reasons.values()])
    key = "families_fractional_international" if international else "families_fractional"
    targets = targets.sort_values([key, "families"], ascending=False)
    return pd.concat([targets, firms[firms["is_client"]].assign(selected_by="client")])


def area_values(firms, applicants, families, cpc, cfg):
    """Raw value of the four areas for each selected firm (columns of AREAS)."""
    p = cfg["present_score"]
    influence = family_influence(families, cpc, p.get("cohort_offices", ()))
    fam = families.set_index("docdb_family_id")
    rows = applicants[applicants["applicant"].isin(firms.index)
                      & applicants["docdb_family_id"].isin(families["docdb_family_id"])]
    out = {}
    for firm, group in rows.groupby("applicant"):
        ids = group["docdb_family_id"].unique()
        own = fam.loc[ids]
        out[firm] = {"influence": influence.reindex(ids).mean(),
                     "volume": group["share"].sum() / len(families),
                     "success": grant_rate(own.reset_index(), as_of_year=cfg["years"]["max"], min_age=p["min_age"]),
                     "globalisation": own["n_offices"].mean()}
    return pd.DataFrame.from_dict(out, orient="index").reindex(firms.index)[list(AREAS)]


def percentile_against(values, reference):
    """Share of the reference values below each value, ties counted half (mid-rank), in [0, 1].

    The client is placed against the targets without changing their percentiles. NaN stays NaN.
    """
    ref = reference.dropna().to_numpy()
    if len(ref) == 0:
        return values * float("nan")
    return values.apply(lambda v: float("nan") if pd.isna(v) else ((ref < v).mean() + 0.5 * (ref == v).mean()))


def combine(percentiles, weights):
    """Weighted mean of the available percentiles: an undefined area gives its weight to the others."""
    w = pd.Series(weights, dtype=float)[list(percentiles.columns)]
    available = percentiles.notna()
    return (percentiles.fillna(0) * w).sum(axis=1) / (available * w).sum(axis=1).where(lambda s: s > 0)


def present_score(applicants, families, cpc, cfg, segments=None):
    """The Step 3 table: one row per selected firm, raw areas, percentiles, score and rank."""
    p = cfg["present_score"]
    fam = window_families(families, cfg)
    firms = select_firms(applicants, fam, cfg, segments)
    raw = area_values(firms, applicants, fam, cpc, cfg)
    targets = ~firms["is_client"]
    pct = pd.DataFrame({a: percentile_against(raw[a], raw.loc[targets, a]) for a in AREAS})
    table = firms.join(raw).join(pct.add_suffix("_pct"))
    table["areas_scored"] = pct.notna().sum(axis=1)
    table["present_score"] = combine(pct, p["weights"]).round(3)
    table["rank"] = table.loc[targets, "present_score"].rank(ascending=False, method="min")
    table.index.name = "applicant"
    return table.sort_values(["is_client", "present_score"], ascending=[True, False])


def top_n(score, n=10):
    """Firms ranked n or better, ties included: a tie at rank n keeps all its firms, so the set can
    hold more than n (nlargest kept the first ones in row order)."""
    return set(score.index[score.rank(ascending=False, method="min") <= n])


def sensitivity(table, weights):
    """Spearman correlation of the targets' ranking with the base one, each area dropped or doubled.

    same_top10: firms of the base top 10 still in the top 10, ties at rank 10 kept on both sides;
    top10_size: how many firms the base top 10 holds (more than 10 when rank 10 is shared).
    """
    targets = table[~table["is_client"]]
    pct = targets[[f"{a}_pct" for a in AREAS]].set_axis(list(AREAS), axis=1)
    base = targets["present_score"]
    base_top = top_n(base)
    rows = []
    for area in AREAS:
        for label, factor in (("dropped", 0.0), ("doubled", 2.0)):
            w = dict(weights, **{area: weights[area] * factor})
            alt = combine(pct, w).round(3)                   # rounded as the base score, so ties match
            rows.append({"area": area, "change": label, "spearman": round(base.rank().corr(alt.rank()), 3),   # Pearson on ranks
                         "same_top10": len(base_top & top_n(alt)), "top10_size": len(base_top)})
    return pd.DataFrame(rows)


def firm_family_table(firms, applicants, families, cpc, cfg):
    """One row per (selected firm, family in the window): what the four areas are computed from.

    Same inputs as area_values, so the areas of the full sample are the same numbers (tested).
    """
    p = cfg["present_score"]
    influence = family_influence(families, cpc, p.get("cohort_offices", ()))
    fam = families.set_index("docdb_family_id")
    rows = applicants[applicants["applicant"].isin(firms.index)
                      & applicants["docdb_family_id"].isin(families["docdb_family_id"])]
    rows = rows.groupby(["applicant", "docdb_family_id"], as_index=False)["share"].sum()
    ids = rows["docdb_family_id"]
    return rows.assign(influence=ids.map(influence).to_numpy(),
                       n_offices=ids.map(fam["n_offices"]).to_numpy(),
                       is_granted=ids.map(fam["is_granted"]).to_numpy(),
                       eligible=(ids.map(fam["year"]) <= cfg["years"]["max"] - p["min_age"]).to_numpy())


def areas_of(sample, n_sector):
    """The four raw areas of one firm from the rows of its families (a dict of numpy arrays)."""
    old = sample["eligible"]
    infl = sample["influence"][~np.isnan(sample["influence"])]
    return (infl.mean() if len(infl) else np.nan,
            sample["share"].sum() / n_sector,
            sample["is_granted"][old].mean() if old.any() else np.nan,
            sample["n_offices"].mean())


def percentile_matrix(values, is_target):
    """percentile_against for every column of a firms x areas array, the targets as reference."""
    out = np.full(values.shape, np.nan)
    for k in range(values.shape[1]):
        ref = values[is_target, k]
        ref = ref[~np.isnan(ref)]
        if len(ref) == 0:
            continue
        v = values[:, k][:, None]
        pct = (ref < v).mean(axis=1) + 0.5 * (ref == v).mean(axis=1)
        out[:, k] = np.where(np.isnan(values[:, k]), np.nan, pct)
    return out


def bootstrap(table, applicants, families, cpc, cfg, n=1000, seed=31):
    """How sure each firm's rank is: its families resampled with replacement, n times.

    In each replicate every selected firm (the client too) draws as many families as it has, with
    replacement; the four areas, percentiles, score and rank are recomputed as in present_score.
    Cohort means and the sector total stay fixed: the uncertainty measured is that of each firm's
    own portfolio (a few highly cited families can carry a small firm's influence). Returns, per
    firm, the 5th, 50th and 95th percentile of its rank and score, and how often it is in the top
    5 and top 10 (ties included, as top_n).
    """
    rng = np.random.default_rng(seed)
    weights = np.array([cfg["present_score"]["weights"][a] for a in AREAS], dtype=float)
    rows = firm_family_table(table, applicants, families, cpc, cfg)
    cols = ["influence", "share", "is_granted", "n_offices", "eligible"]
    by_firm = {f: {c: g[c].to_numpy() for c in cols} for f, g in rows.groupby("applicant")}
    by_firm = {f: {**d, "eligible": d["eligible"].astype(bool)} for f, d in by_firm.items()}
    firms = list(table.index)
    is_target = ~table["is_client"].to_numpy()
    n_sector = len(families)
    ranks = np.full((n, len(firms)), np.nan)
    scores = np.full((n, len(firms)), np.nan)
    for b in range(n):
        values = np.full((len(firms), len(AREAS)), np.nan)
        for i, firm in enumerate(firms):
            d = by_firm[firm]
            pick = rng.integers(0, len(d["share"]), len(d["share"]))
            values[i] = areas_of({c: d[c][pick] for c in cols}, n_sector)
        pct = percentile_matrix(values, is_target)
        available = ~np.isnan(pct)
        score = np.round((np.nan_to_num(pct) * weights).sum(axis=1) / (available * weights).sum(axis=1), 3)
        scores[b] = score
        ranks[b, is_target] = pd.Series(score[is_target]).rank(ascending=False, method="min").to_numpy()
    out = pd.DataFrame({"rank": table["rank"].to_numpy(), "score": table["present_score"].to_numpy(),
                        "score_p05": np.percentile(scores, 5, axis=0), "score_p95": np.percentile(scores, 95, axis=0)},
                       index=table.index)
    t = ranks[:, is_target]                      # the client has no rank
    for col, values in (("rank_p05", np.percentile(t, 5, axis=0)), ("rank_p50", np.percentile(t, 50, axis=0)),
                        ("rank_p95", np.percentile(t, 95, axis=0)),
                        ("share_top5", (t <= 5).mean(axis=0)), ("share_top10", (t <= 10).mean(axis=0))):
        out.loc[is_target, col] = values
    order = ["rank", "rank_p05", "rank_p50", "rank_p95", "share_top5", "share_top10", "score", "score_p05", "score_p95"]
    return out[order]


def main():
    cfg = load_config()
    data = load_processed(cfg)
    table = present_score(data["applicants"], data["families"], data["cpc"], cfg, data["segments"])
    sens = sensitivity(table, cfg["present_score"]["weights"])
    p = cfg["present_score"]
    boot = bootstrap(table, data["applicants"], window_families(data["families"], cfg), data["cpc"], cfg,
                     n=p.get("bootstrap", 1000), seed=p.get("seed", 31))
    ensure_dirs()
    table.to_csv(TABLES_DIR / "present_score.csv")
    sens.to_csv(TABLES_DIR / "present_score_sensitivity.csv", index=False)
    boot.to_csv(TABLES_DIR / "present_score_bootstrap.csv")

    last = cfg["years"]["last_complete"]
    targets = table[~table["is_client"]]
    by_size = targets["selected_by"].str.startswith("top").sum()
    print(f"Step 3 | {cfg['sector']} | env {cfg['env']} | window {p['first_year']}-{last} | {len(targets)} firms: "
          f"{by_size} largest with {p['min_families']}+ families (of at most {p['top']}) plus "
          f"{len(targets) - by_size} segment leaders, by {p.get('select_by', 'all')} families; and the client")
    cols = ["type", "country", "families", "families_international", "influence", "success", "globalisation", "present_score", "rank"]
    short = table.assign(applicant=table.index.str.slice(0, 40)).set_index("applicant")
    with pd.option_context("display.width", 200, "display.max_columns", 20, "display.max_rows", 200,
                           "display.precision", 2):
        print(short[cols + ["selected_by"]])
    print(f"by country: {targets['country'].value_counts().head(6).to_dict()}; "
          f"by type: {targets['type'].value_counts().to_dict()}")
    print(f"ranking robust to the weights: Spearman {sens['spearman'].min():.2f} at worst, "
          f"{sens['same_top10'].min()} of the top 10 ({sens['top10_size'].iloc[0]} firms with ties) kept at worst")
    n = p.get("bootstrap", 1000)
    print(f"rank uncertainty, {n} bootstrap replicates of each firm's families (90% interval, share of replicates in the top 5):")
    view = boot[boot["rank"].le(15)].sort_values("rank")
    for firm, r in view.iterrows():
        print(f"  {r['rank']:>4.0f}  {firm[:40]:<40}  rank {r['rank_p05']:.0f}-{r['rank_p95']:.0f}  "
              f"score {r['score_p05']:.2f}-{r['score_p95']:.2f}  top 5 in {r['share_top5']:.0%}")
    print(f"-> {TABLES_DIR}/present_score.csv, present_score_sensitivity.csv, present_score_bootstrap.csv")


if __name__ == "__main__":
    main()
