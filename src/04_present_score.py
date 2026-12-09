"""Step 3 · Present score of the selected firms (y-axis of the quadrant). Run after 02_clean.py.

    python src/04_present_score.py      # -> outputs/tables/present_score.csv, present_score_sensitivity.csv
    python src/04_present_score.py checks   # review checks: self-citations, EP-only families, LLM labels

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

import sys

import numpy as np
import pandas as pd

from config import DATA_DIR, ROOT, TABLES_DIR, ensure_dirs, load_config
from indicators import grant_rate, relative_citations

AREAS = ("influence", "volume", "success", "globalisation")


def load_processed(cfg, names=("families", "applicants", "cpc", "segments")):
    """The processed tables. `families` gets `ep_only` (filed only at the EPO, WO aside) when
    data/raw/offices_<env>.parquet exists: select_firms counts those families as international."""
    env = cfg["env"].lower()
    data = {name: pd.read_parquet(DATA_DIR / "processed" / f"{name}_{env}.parquet") for name in names}
    offices_path = DATA_DIR / "raw" / f"offices_{env}.parquet"
    if "families" in data and offices_path.exists():
        offices = pd.read_parquet(offices_path).rename(columns={"appln_auth": "office"})
        data["families"] = data["families"].assign(
            ep_only=data["families"]["docdb_family_id"].isin(ep_only_ids(offices)))
    return data


def ep_only_ids(offices):
    """Families whose only office other than WO is the EPO. `offices`: docdb_family_id, office."""
    sets = offices[offices["office"].ne("WO")].groupby("docdb_family_id")["office"].agg(frozenset)
    return set(sets.index[sets.map(lambda o: o == frozenset({"EP"}))])


def window_families(families, cfg):
    """The families of the window: first_year .. last complete year."""
    first, last = cfg["present_score"]["first_year"], cfg["years"]["last_complete"]
    return families[families["year"].between(first, last)]


def main_subclass(cpc):
    """Most frequent CPC subclass of each family (ties: alphabetical), the cohort for citations."""
    counts = cpc.groupby(["docdb_family_id", "subclass"]).size().rename("n").reset_index()
    counts = counts.sort_values(["docdb_family_id", "n", "subclass"], ascending=[True, False, True])
    return counts.drop_duplicates("docdb_family_id").set_index("docdb_family_id")["subclass"]


def family_influence(families, cpc, cohort_offices=(), cites_col="fwd_cites"):
    """Forward citations of each family relative to its cohort (main subclass x priority year x office).

    The office part keeps apart the families first filed at `cohort_offices` (e.g. CN), whose
    examiners cite mostly domestic patents; all other families share one cohort. Families without a
    class form a cohort of their own per year, so they are not dropped. `cites_col`: fwd_cites
    (PATSTAT's count) or, for the self-citation check, fwd_cites_noself.
    """
    df = families[["docdb_family_id", "year", cites_col]].copy()
    df["cpc_subclass"] = df["docdb_family_id"].map(main_subclass(cpc)).fillna("none")
    office = families["first_office"] if "first_office" in families else pd.Series(None, index=families.index)
    df["office"] = office.where(office.isin(list(cohort_offices)), "other")
    df["influence"] = relative_citations(df, cites_col=cites_col, cohort_cols=("cpc_subclass", "year", "office"))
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
    intl = families["n_offices"] >= p.get("min_offices", 2)
    if p.get("ep_only_international") and "ep_only" in families:
        intl = intl | families["ep_only"].astype(bool)       # rule of 2 Dec, applied 9 Dec 2026 (EP-only check)
    abroad = families.loc[intl, "docdb_family_id"]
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


def area_values(firms, applicants, families, cpc, cfg, cites_col="fwd_cites"):
    """Raw value of the four areas for each selected firm (columns of AREAS)."""
    p = cfg["present_score"]
    influence = family_influence(families, cpc, p.get("cohort_offices", ()), cites_col)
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


def present_score(applicants, families, cpc, cfg, segments=None, selection_families=None, exclude=()):
    """The Step 3 table: one row per selected firm, raw areas, percentiles, score and rank.

    `exclude`: firms left out after the selection (not the client): those whose score rests on noise by
    the LLM check ("out of the quadrant"), so they are neither scored nor a reference for the others.
    `selection_families`: the families the firms are selected on, when they differ from those they are
    scored on. With the LLM filter, firms are selected on the query's families and scored on the kept
    ones, so the filter cleans the scores without moving firms across the size thresholds (2 Dec 2026:
    selecting on the kept families dropped BD, Toray, Ricoh and CNRS, all above 70% bioplastics).
    """
    p = cfg["present_score"]
    fam = window_families(families, cfg)
    pool = fam if selection_families is None else window_families(selection_families, cfg)
    firms = select_firms(applicants, pool, cfg, segments)
    firms = firms.drop([f for f in exclude if f in firms.index and not firms.loc[f, "is_client"]])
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
            d = by_firm.get(firm)
            if d is None:                        # selected, but none of its families kept (LLM filter)
                continue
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


# ---------------------------------------------------------------- checks (review of 2 Dec 2026)

def rescore(table, raw, weights):
    """Score and rank from raw areas, as present_score: percentiles against the targets, weighted mean."""
    targets = ~table["is_client"]
    pct = pd.DataFrame({a: percentile_against(raw[a], raw.loc[targets, a]) for a in AREAS})
    score = combine(pct, weights).round(3)
    return score, score[targets].rank(ascending=False, method="min")


def compare_rankings(base, alt, is_client):
    """Spearman between two scores of the targets, and the firms kept in the top 5 and top 10 (ties kept)."""
    b, a = base[~is_client], alt[~is_client]
    return {"spearman": round(b.rank().corr(a.rank()), 3), "same_top5": len(top_n(b, 5) & top_n(a, 5)),
            "top5_size": len(top_n(b, 5)), "same_top10": len(top_n(b) & top_n(a)), "top10_size": len(top_n(b))}


def firm_family_ids(table, applicants, families):
    """(applicant, family) pairs of the selected firms among the given families."""
    rows = applicants[applicants["applicant"].isin(table.index) & applicants["docdb_family_id"].isin(families["docdb_family_id"])]
    return rows[["applicant", "docdb_family_id"]].drop_duplicates()


def self_citation_check(table, applicants, families, cpc, cfg):
    """Influence without self-citations, the other three areas unchanged.

    Both rankings are computed from the citations table (fwd_cites_table and fwd_cites_noself, from
    02_clean.self_citations), so the only difference between them is the self-citations. Returns a
    table per firm (share of self-citations, influence and rank with and without) and a summary
    (compare_rankings), or (None, None) when 02_clean.py ran without the citing_applicants table.
    """
    if "fwd_cites_noself" not in families:
        return None, None
    fam = window_families(families, cfg)
    weights = cfg["present_score"]["weights"]
    with_self = area_values(table, applicants, fam, cpc, cfg, cites_col="fwd_cites_table")
    no_self = with_self.assign(
        influence=area_values(table, applicants, fam, cpc, cfg, cites_col="fwd_cites_noself")["influence"])
    s_with, r_with = rescore(table, with_self, weights)
    s_no, r_no = rescore(table, no_self, weights)
    f = fam.set_index("docdb_family_id")
    pairs = firm_family_ids(table, applicants, fam)
    sums = pairs.assign(self_cites=pairs["docdb_family_id"].map(f["self_cites"]),
                        cites=pairs["docdb_family_id"].map(f["fwd_cites_table"])).groupby("applicant")[["self_cites", "cites"]].sum()
    out = pd.DataFrame({"self_cites_pct": (100 * sums["self_cites"] / sums["cites"].replace(0, np.nan)).round(1),
                        "influence": with_self["influence"].round(2), "influence_noself": no_self["influence"].round(2),
                        "score": s_with, "score_noself": s_no, "rank": r_with, "rank_noself": r_no}).reindex(table.index)
    out.index.name = "applicant"
    return out, compare_rankings(s_with, s_no, table["is_client"])


def ep_only_check(table, applicants, families, offices, cfg, segments=None):
    """Families filed only at the EPO (WO aside). n_offices counts the EP as one office, so such a
    family is not international for the selection and counts 1 in globalisation, although the EP
    covers about 39 countries (Harhoff et al., 2003, count jurisdictions). Per selected firm: its
    EP-only families; summary: their share of the window, and the firms that would enter or leave the
    selection if EP-only families counted as international (against not counting them, whatever the
    config says). `offices`: one row per (family, office)."""
    fam = window_families(families, cfg)
    ep_ids = ep_only_ids(offices) & set(fam["docdb_family_id"])
    pairs = firm_family_ids(table, applicants, fam)
    per = pairs.assign(ep_only=pairs["docdb_family_id"].isin(ep_ids)).groupby("applicant")["ep_only"].agg(
        families="size", ep_only="sum")
    per["ep_only_pct"] = (100 * per["ep_only"] / per["families"]).round(1)
    on = dict(cfg, present_score=dict(cfg["present_score"], ep_only_international=True))
    flagged = fam.assign(ep_only=fam["docdb_family_id"].isin(ep_ids))
    with_ep = set(select_firms(applicants, flagged, on, segments).index)
    without = set(select_firms(applicants, flagged.assign(ep_only=False), on, segments).index)
    summary = {"families_window": len(fam), "ep_only": len(ep_ids),
               "ep_only_pct": round(100 * len(ep_ids) / len(fam), 1) if len(fam) else float("nan"),
               "enter_if_international": sorted(with_ep - without),
               "leave_if_international": sorted(without - with_ep)}
    return per.reindex(table.index).rename_axis("applicant"), summary


def llm_verdicts(table, applicants, families, cfg, labels):
    """Per firm of `table`: its families in the window, how many the LLM labelled, how many it calls
    bioplastics, their share, and the verdict of the rules in `present_score.llm_check` (ok, flagged below
    flag_below, out of the quadrant below drop_below, not labelled). `families`: before the LLM filter."""
    c = cfg["present_score"]["llm_check"]
    fam = window_families(families, cfg)
    label = labels.dropna(subset=["llm_label"]).drop_duplicates("docdb_family_id").set_index("docdb_family_id")["llm_label"]
    pairs = firm_family_ids(table, applicants, fam)
    pairs = pairs.assign(llm_label=pairs["docdb_family_id"].map(label))
    per = pairs.groupby("applicant").agg(families=("docdb_family_id", "size"), labelled=("llm_label", "count"),
                                         bioplastic=("llm_label", "sum"))
    per["bioplastic_share"] = (per["bioplastic"] / per["labelled"].replace(0, np.nan)).round(3)
    per["verdict"] = np.select([per["bioplastic_share"].isna(), per["bioplastic_share"] < c["drop_below"],
                                per["bioplastic_share"] < c["flag_below"]],
                               ["not labelled", "out of the quadrant", "flagged"], default="ok")
    per = per.reindex(table.index)
    per.index.name = "applicant"
    return per


def llm_check(table, applicants, families, cpc, cfg, labels):
    """How much of each firm's score rests on families that are not bioplastics, by an LLM's labels.

    `labels`: docdb_family_id, llm_label (1/0), from notebooks/step3_llm_check.ipynb (the team's
    labelling guide as prompt). Per firm: the share of its labelled families in the window that are
    bioplastics and the verdict of the rules in config `present_score.llm_check` (flagged below
    flag_below, out of the quadrant below drop_below). Then every family labelled 0 is removed, as if
    the query had left it out (cohort means and the sector total change with it; unlabelled families
    stay), and the same firms are scored again. Summary: compare_rankings of the two scores, and
    `into_step0`, true when the rules set before the run say the filter must go into Step 0.
    """
    c = cfg["present_score"]["llm_check"]
    weights = cfg["present_score"]["weights"]
    fam = window_families(families, cfg)
    label = labels.dropna(subset=["llm_label"]).drop_duplicates("docdb_family_id").set_index("docdb_family_id")["llm_label"]
    pairs = firm_family_ids(table, applicants, fam)
    pairs = pairs.assign(llm_label=pairs["docdb_family_id"].map(label))
    per = llm_verdicts(table, applicants, families, cfg, labels)

    dropped = set(label.index[label.eq(0)])
    kept = window_families(families[~families["docdb_family_id"].isin(dropped)], cfg)
    s_base, r_base = rescore(table, area_values(table, applicants, fam, cpc, cfg), weights)
    s_kept, r_kept = rescore(table, area_values(table, applicants, kept, cpc, cfg), weights)
    per = per.assign(score=s_base, rank=r_base, score_kept=s_kept, rank_kept=r_kept)
    per.index.name = "applicant"
    summary = compare_rankings(s_base, s_kept, table["is_client"])
    summary["top5_changes"] = summary["top5_size"] - summary["same_top5"]
    summary["families_labelled"] = int(pairs.drop_duplicates("docdb_family_id")["llm_label"].notna().sum())
    summary["families_dropped"] = len(dropped & set(fam["docdb_family_id"]))
    summary["into_step0"] = bool(summary["spearman"] < c["min_spearman"] or summary["top5_changes"] > c["max_top5_changes"])
    return per, summary


def run_checks(cfg, data, table, unfiltered=None):
    """The checks of the 2 Dec review, each written to outputs/tables and summarised. The LLM check
    compares with the families before the LLM filter (`unfiltered`), so its effect stays visible."""
    env = cfg["env"].lower()
    ensure_dirs()
    sc, sc_sum = self_citation_check(table, data["applicants"], data["families"], data["cpc"], cfg)
    if sc is None:
        print("self-citations: no fwd_cites_noself; run `01_extract.py tables citing_applicants`, then 02_clean.py")
    else:
        sc.to_csv(TABLES_DIR / "present_score_selfcites.csv")
        print(f"self-citations, influence without them (other areas unchanged): Spearman {sc_sum['spearman']:.2f}, "
              f"{sc_sum['same_top5']} of the top 5 and {sc_sum['same_top10']} of the top 10 kept")
        print(sc.sort_values("rank").head(15).to_string())
    offices_path = DATA_DIR / "raw" / f"offices_{env}.parquet"
    if offices_path.exists():
        offices = pd.read_parquet(offices_path).rename(columns={"appln_auth": "office"})
        ep, ep_sum = ep_only_check(table, data["applicants"], data["families"], offices, cfg, data["segments"])
        ep.to_csv(TABLES_DIR / "present_score_ep_only.csv")
        print(f"\nEP-only families: {ep_sum['ep_only']:,} of {ep_sum['families_window']:,} in the window "
              f"({ep_sum['ep_only_pct']}%); if they counted as international, entering: "
              f"{ep_sum['enter_if_international'] or 'none'}; leaving: {ep_sum['leave_if_international'] or 'none'}")
        print(ep.sort_values("ep_only_pct", ascending=False).head(10).to_string())
    else:
        print("EP-only: data/raw/offices_*.parquet missing")
    c = cfg["present_score"].get("llm_check")
    labels = llm_labels(cfg)
    if labels is not None:
        base = unfiltered if unfiltered is not None else data
        per, s = llm_check(table, base["applicants"], base["families"], base["cpc"], cfg, labels)
        per.to_csv(TABLES_DIR / "present_score_llm.csv")
        print(f"\nLLM check: {s['families_labelled']:,} families labelled, {s['families_dropped']:,} not bioplastics; "
              f"score on the kept families: Spearman {s['spearman']:.2f}, {s['top5_changes']} of the top 5 changed")
        print(per.sort_values("rank").to_string())
        verdict = "the filter goes into Step 0 (rerun every step)" if s["into_step0"] else "robustness check for the appendix"
        print(f"rule (Spearman >= {c['min_spearman']}, at most {c['max_top5_changes']} top-5 change): {verdict}")
    else:
        print("LLM check: no labels yet; run notebooks/step3_llm_check.ipynb on TIP")


def llm_labels(cfg):
    """The LLM labels of `present_score.llm_check.labels`, or None if there are none. Where the file of
    `labels_majority` exists, its labels replace the original ones (robustness test of 9 Dec 2026: the
    majority of three prompts, notebooks/step3_llm_robustness.ipynb); families it does not cover keep
    their original label."""
    c = cfg["present_score"].get("llm_check") or {}
    path = ROOT / c["labels"] if c.get("labels") else None
    if path is None or not path.is_file():
        return None
    labels = pd.read_csv(path)
    majority = ROOT / c["labels_majority"] if c.get("labels_majority") else None
    if majority is not None and majority.is_file():
        m = pd.read_csv(majority).dropna(subset=["llm_label"]).set_index("docdb_family_id")["llm_label"]
        ids = labels["docdb_family_id"]
        labels["llm_label"] = ids.map(m).fillna(labels["llm_label"]).astype(int)
        extra = m[~m.index.isin(ids)]
        if len(extra):
            labels = pd.concat([labels, extra.rename("llm_label").reset_index()], ignore_index=True)
    return labels


def llm_filtered(families, cfg):
    """The families without those the LLM labelled 0, when `present_score.llm_check.use_in_score` is on.

    Decided on 2 Dec 2026 by the rule set before the LLM check: after query v7 and the fifth labelling
    rule, the ranking on the kept families still changed 2 of the top 5, so the main Step 3 ranking
    uses the kept families. Only families of the scored firms (and J&J) are labelled; the others stay.
    Returns the families and how many were left out.
    """
    c = cfg["present_score"].get("llm_check") or {}
    labels = llm_labels(cfg) if c.get("use_in_score") else None
    if labels is None:
        return families, 0
    zero = set(labels.loc[labels["llm_label"].eq(0), "docdb_family_id"])
    keep = ~families["docdb_family_id"].isin(zero)
    return families[keep], int((~keep).sum())


def llm_table(table, data, cfg):
    """llm_verdicts for the firms of `table` when the LLM labels exist, else None. `data`: unfiltered."""
    labels = llm_labels(cfg)
    return None if labels is None else llm_verdicts(table, data["applicants"], data["families"], cfg, labels)


def main():
    cfg = load_config()
    raw = load_processed(cfg)
    families, n_out = llm_filtered(raw["families"], cfg)
    data = dict(raw, families=families)
    if n_out:
        print(f"LLM filter on: {n_out:,} families of the scored firms labelled not bioplastics are left out")
    table = present_score(data["applicants"], data["families"], data["cpc"], cfg, data["segments"],
                          selection_families=raw["families"])
    verdicts = llm_table(table, raw, cfg)
    if verdicts is not None:
        out = list(verdicts.index[verdicts["verdict"].eq("out of the quadrant")])
        if out:
            print(f"LLM check: {', '.join(out)} out of the quadrant (score resting on noise): not scored")
            table = present_score(data["applicants"], data["families"], data["cpc"], cfg, data["segments"],
                                  selection_families=raw["families"], exclude=out)
        table = table.join(verdicts[["bioplastic_share", "verdict"]].rename(
            columns={"bioplastic_share": "llm_bioplastic_share", "verdict": "llm_verdict"}))
    if sys.argv[1:] == ["checks"]:
        run_checks(cfg, data, table, unfiltered=raw)
        return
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
