"""Step 4 · Future score of the selected firms (x-axis of the quadrant): our own algorithm.

    python src/05_future_score.py      # on TIP, after 02_clean.py and 04_present_score.py

Grants and citations do not exist yet for recent filings, so the score reads seven signals a firm
shows at a year T, each from what was public at T: families with priority year up to T, citations
from families up to T, filings at other offices up to T.

    momentum       growth of the firm's families: T-2..T against T-5..T-3 (log ratio)
    hot_fields     early filing in hot subfields (kickoff: "enters a fast-growing CPC group ahead of the
                   sector's curve"): for each CPC main group of the firm's recent families, how much faster
                   than the sector the group grew (T-2..T against T-5..T-3), times how early the firm
                   entered it (share of the group's families up to T filed after the firm's first one)
    novelty        share of recent families with a pair of CPC main groups never seen together in an
                   earlier family of the sector (Fleming, 2001; Verhoeven, Bakker & Veugelers, 2016)
    originality    mean originality of recent families: 1 - sum of squared shares of the subclasses
                   they cite (Trajtenberg, Henderson & Jaffe, 1997); known at filing
    early_impact   citations received within `early_window` years, relative to the cohort of the same
                   main subclass, year and office group (families T-4..T-2, the youngest with the
                   window closed by T)
    global_intent  share of families filed at WO or at a second office within a year of priority
                   (families T-3..T-1): the applicant pays abroad before any grant, a signal of the value
                   it expects (Putnam, 1996; Harhoff, Scherer & Vopel, 2003)
    science        closeness to science (lecture 6, "Rule 3"): mean over recent families of their
                   closeness to the bioplastics papers of the 5 years up to their priority year (cosine
                   with the 5 nearest, `05b_science.py`); empty if that table was not built

Each signal becomes a percentile among the firms scored; the score is their weighted mean (equal
weights by default). Generality is left out: it needs forward citations, which recent families do
not have yet.

Backtest (kickoff: "freeze time at T"). For each T in `backtest_years`, firms with `min_families`
international families in T-5..T-1 (international as known at T) are scored with data up to T only,
and compared with what happened in T+1..T+5:
    growth   log ratio of the firm's fractional families T+1..T+5 against T-4..T
    impact   mean citations of its families filed in T+1..T+5, relative to their cohort
    outcome  mean percentile of growth and impact
    value    what happened to the families it had filed by T (kickoff: "5-year forward citations"): the
             citations its families of T-2..T received after T and within 5 years of their priority,
             relative to their cohort. These are the families the signals read, so it tests the claim
             itself: the signals see the value of filings that have no citations yet. The window closes
             by T+5, so 2017 is as complete as 2013. Reported apart, not part of `outcome`
    grants   the rest of the kickoff's list, on the same families: share granted (today's status,
             PATSTAT has no grant date here), relative to cohort. Reported apart
    family_growth  offices (WO aside) the same families entered after T and within 5 years of their
             priority, relative to cohort: patents worth more are extended to more countries
             (Harhoff, Scherer & Vopel, 2003). Reported apart
Baselines: the firm's size at T (big stays big), its past impact (citations known at T, relative to
cohort) and its momentum alone (trend extrapolation). Reported per T: Spearman correlation of every
predictor with each outcome, and the hit rate: share of the real top 20% found in the predicted top
20% (0.2 by chance). A learned variant fits non-negative weights on the first T and is tested on the
later ones, out of time.

Output: outputs/tables/future_score.csv (the Step 3 firms at T = last complete year, for the
quadrant), future_score_backtest.csv (one row per T and predictor), future_score_backtest_firms.csv.
"""

import importlib

import numpy as np
import pandas as pd

from config import DATA_DIR, TABLES_DIR, ensure_dirs, load_config
from indicators import relative_citations

present = importlib.import_module("04_present_score")

SIGNALS = ("momentum", "hot_fields", "novelty", "originality", "early_impact", "global_intent", "science")
BASELINES = ("size", "past_impact")       # momentum alone is the third baseline (trend)
OUTCOMES = ("growth", "impact", "outcome", "value", "grants", "family_growth")


# ---------------------------------------------------------------- data

def load(cfg):
    env = cfg["env"].lower()
    data = present.load_processed(cfg, names=("families", "applicants", "cpc"))
    for name in ("forward_citations", "offices"):
        data[name] = pd.read_parquet(DATA_DIR / "raw" / f"{name}_{env}.parquet")
    science = DATA_DIR / "processed" / f"science_{env}.parquet"       # from 05b_science.py, if built
    if science.exists():
        data["families"] = data["families"].merge(pd.read_parquet(science), on="docdb_family_id", how="left")
    return data


def firm_rows(applicants, cfg):
    """(family, applicant, share) of the applicants that can be scored: the Step 3 types and the client."""
    p = cfg["present_score"]
    rows = applicants[applicants["type"].isin(p["types"]) | applicants["is_client"]]
    return rows.groupby(["applicant", "docdb_family_id"], as_index=False).agg(
        share=("share", "sum"), is_client=("is_client", "any"))


# ---------------------------------------------------------------- family signals (each known at its year)

def novel_families(cpc, families):
    """1 if the family holds a pair of CPC main groups that no earlier family of the sector had.

    A pair first seen in year y is new for every family of year y that has it. Only earlier families
    are used, so the flag is known when the family is filed.
    """
    groups = cpc[["docdb_family_id", "main_group"]].dropna().drop_duplicates()
    pairs = groups.merge(groups, on="docdb_family_id")
    pairs = pairs[pairs["main_group_x"] < pairs["main_group_y"]]
    pairs = pairs.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    first = pairs.groupby(["main_group_x", "main_group_y"])["year"].transform("min")
    novel = pairs.loc[pairs["year"].eq(first), "docdb_family_id"].unique()
    return families["docdb_family_id"].isin(novel).astype(float).set_axis(families["docdb_family_id"])


def global_families(offices, families):
    """1 if the family was filed at WO or at two or more offices within the year after its priority year."""
    df = offices.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    df = df[pd.to_datetime(df["first_filing"], errors="coerce").dt.year <= df["year"] + 1]
    wo = df.loc[df["appln_auth"].eq("WO"), "docdb_family_id"].unique()
    n_national = df[df["appln_auth"].ne("WO")].groupby("docdb_family_id")["appln_auth"].nunique()
    flag = families["docdb_family_id"].isin(wo) | families["docdb_family_id"].map(n_national).ge(2)
    return flag.astype(float).set_axis(families["docdb_family_id"])


def cohort_relative(families, counts, cpc, cohort_offices=()):
    """Citation counts of families relative to their cohort (main subclass x year x office group)."""
    df = families[["docdb_family_id", "year"]].copy()
    df["cites"] = df["docdb_family_id"].map(counts).fillna(0)
    df["cpc_subclass"] = df["docdb_family_id"].map(present.main_subclass(cpc)).fillna("none")
    office = families["first_office"] if "first_office" in families else pd.Series(None, index=families.index)
    df["office"] = office.where(office.isin(list(cohort_offices)), "other")
    df["rel"] = relative_citations(df, cites_col="cites", cohort_cols=("cpc_subclass", "year", "office"))
    return df.set_index("docdb_family_id")["rel"]


def citations_known(citations, families, T, window=None):
    """Citations per family from families filed up to T (and within `window` years of the cited one)."""
    df = citations.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    df = df[df["citing_year"] <= T]
    if window is not None:
        lag = df["citing_year"] - df["year"]
        df = df[(lag >= 0) & (lag <= window)]
    return df.groupby("docdb_family_id").size()


# ---------------------------------------------------------------- firm signals at T

def window_mean(rows, values, first, last):
    """Mean of a family-level value over each firm's families with priority year first..last."""
    df = rows[rows["year"].between(first, last)]
    return df.assign(v=df["docdb_family_id"].map(values)).groupby("applicant")["v"].mean()


def fractional(rows, first, last):
    return rows[rows["year"].between(first, last)].groupby("applicant")["share"].sum()


def signals_at(T, rows, families, cpc, flags, citations, cfg):
    """The seven signals of every applicant at T, from data up to T only. One row per applicant."""
    f = cfg["future_score"]
    r = f["recent_years"]
    recent, base = (T - r + 1, T), (T - 2 * r + 1, T - r)
    fam = families[families["year"] <= T]
    rows = rows.merge(fam[["docdb_family_id", "year"]], on="docdb_family_id")

    out = pd.DataFrame(index=rows["applicant"].unique())
    out["momentum"] = np.log((fractional(rows, *recent).reindex(out.index).fillna(0) + 1)
                             / (fractional(rows, *base).reindex(out.index).fillna(0) + 1))
    out["hot_fields"] = hot_fields(rows, fam, cpc, recent, base).reindex(out.index)
    out["novelty"] = window_mean(rows, flags["novel"], *recent)
    out["originality"] = window_mean(rows, fam.set_index("docdb_family_id").get("originality"), *recent) \
        if "originality" in fam else np.nan
    w = f["early_window"]
    early = cohort_relative(fam[fam["year"] <= T - w], citations_known(citations, fam, T, w), cpc,
                            cfg["present_score"].get("cohort_offices", ()))
    out["early_impact"] = window_mean(rows, early, T - w - 2, T - w)
    out["global_intent"] = window_mean(rows, flags["global"], T - 3, T - 1)
    out["science"] = window_mean(rows, fam.set_index("docdb_family_id")["science"], *recent) \
        if "science" in fam else np.nan

    # baselines and the sample rule, also from data up to T
    out["size"] = fractional(rows, T - 4, T).reindex(out.index).fillna(0)
    past = cohort_relative(fam, citations_known(citations, fam, T), cpc, cfg["present_score"].get("cohort_offices", ()))
    out["past_impact"] = window_mean(rows, past, T - 9, T - 1)
    intl = rows[rows["year"].between(T - 5, T - 1) & rows["docdb_family_id"].map(flags["global"]).eq(1)]
    out["families_international"] = intl.groupby("applicant")["docdb_family_id"].nunique().reindex(out.index).fillna(0)
    out["is_client"] = rows.groupby("applicant")["is_client"].any().reindex(out.index)
    return out


def hot_fields(rows, fam, cpc, recent, base, smooth=5):
    """Early filing in hot subfields, per applicant: the mean of `hot_family_values` over its recent families."""
    per_family = hot_family_values(rows, fam, cpc, recent, base, smooth)
    return per_family.groupby(level="applicant").mean() if len(per_family) else pd.Series(dtype=float)


def hot_family_values(rows, fam, cpc, recent, base, smooth=5):
    """Early filing in hot subfields, per (applicant, recent family), from the families in `fam` (all up to T).

    Per CPC main group g:
        hot(g)   = max(0, log((n_g recent + 5) / (n_g base + 5)) - log(N recent / N base)): growth of the
                   group beyond the sector's; 0 for a group that grows no faster than the sector
    Per applicant a and group g it filed in by T:
        early(a, g) = 1 - (families of g filed before a's first family in g) / (families of g up to T)
    The signal is the mean over a's recent families of the mean over their groups of hot x early: a
    firm scores high if its new filings sit in groups that took off, and it was there before they did.
    Groups are counted on the families not first filed in CN: Chinese families carry CPC codes from
    2016 (docs/sector_query.md), which would make any group with Chinese filings look like it took off.
    """
    groups = cpc[["docdb_family_id", "main_group"]].dropna().drop_duplicates()
    groups = groups.merge(fam[["docdb_family_id", "year"]], on="docdb_family_id")
    office = fam.set_index("docdb_family_id")["first_office"] if "first_office" in fam else None
    counted = groups if office is None else groups[groups["docdb_family_id"].map(office).ne("CN")]
    n = lambda a, b: counted[counted["year"].between(a, b)].groupby("main_group").size()
    sector = lambda a, b: counted.loc[counted["year"].between(a, b), "docdb_family_id"].nunique()
    if min(sector(*recent), sector(*base)) == 0:
        return pd.Series(dtype=float)
    idx = pd.Index(groups["main_group"].unique())
    hot = (np.log((n(*recent).reindex(idx).fillna(0) + smooth) / (n(*base).reindex(idx).fillna(0) + smooth))
           - np.log(sector(*recent) / sector(*base))).clip(lower=0)

    mine = rows[["applicant", "docdb_family_id", "year"]].merge(groups[["docdb_family_id", "main_group"]],
                                                               on="docdb_family_id")
    entry = mine.groupby(["applicant", "main_group"])["year"].min().rename("entry").reset_index()
    by_year = counted.groupby(["main_group", "year"]).size().rename("k").reset_index()
    before = entry.merge(by_year, on="main_group")
    before = before[before["year"] < before["entry"]].groupby(["applicant", "main_group"])["k"].sum()
    total = counted.groupby("main_group").size()
    entry["early"] = 1 - (entry.set_index(["applicant", "main_group"]).index.map(before).fillna(0).to_numpy()
                          / entry["main_group"].map(total).to_numpy())
    entry["early"] = entry["early"].where(entry["main_group"].map(total).gt(0), 0.0)

    recent_pairs = mine[mine["year"].between(*recent)].merge(entry[["applicant", "main_group", "early"]],
                                                            on=["applicant", "main_group"])
    recent_pairs["v"] = recent_pairs["main_group"].map(hot).to_numpy() * recent_pairs["early"]
    return recent_pairs.groupby(["applicant", "docdb_family_id"])["v"].mean()


def family_values_at(T, rows, families, cpc, flags, citations, cfg):
    """One row per (applicant, family up to T) with what the seven signals average: year, share, novel,
    originality, early (relative early citations), global, science, hot. `signals_of` on a firm's rows gives
    the signals of `signals_at` (tested); resampling the rows gives the bootstrap of Step 5. Sector
    references (cohorts, group growth, each firm's entry year in a group) stay as computed on all data."""
    f = cfg["future_score"]
    r, w = f["recent_years"], f["early_window"]
    recent, base = (T - r + 1, T), (T - 2 * r + 1, T - r)
    fam = families[families["year"] <= T]
    rows = rows.merge(fam[["docdb_family_id", "year"]], on="docdb_family_id")
    out = rows[["applicant", "docdb_family_id", "year", "share"]].copy()
    ids = out["docdb_family_id"]
    out["novel"] = ids.map(flags["novel"]).to_numpy(dtype=float)
    out["originality"] = ids.map(fam.set_index("docdb_family_id")["originality"]).to_numpy(dtype=float) \
        if "originality" in fam else np.nan
    early = cohort_relative(fam[fam["year"] <= T - w], citations_known(citations, fam, T, w), cpc,
                            cfg["present_score"].get("cohort_offices", ()))
    out["early"] = ids.map(early).to_numpy(dtype=float)
    out["global"] = ids.map(flags["global"]).to_numpy(dtype=float)
    out["science"] = ids.map(fam.set_index("docdb_family_id")["science"]).to_numpy(dtype=float) \
        if "science" in fam else np.nan
    hot = hot_family_values(rows, fam, cpc, recent, base)
    if len(hot):
        out = out.merge(hot.rename("hot").reset_index(), on=["applicant", "docdb_family_id"], how="left")
    else:
        out["hot"] = np.nan
    return out


def _mean(v):
    v = v[~np.isnan(v)]
    return v.mean() if len(v) else np.nan


def signals_of(s, T, cfg):
    """The seven signals (in SIGNALS order) of one firm, from the arrays of its rows of `family_values_at`."""
    f = cfg["future_score"]
    r, w = f["recent_years"], f["early_window"]
    y = s["year"]
    within = lambda a, b: (y >= a) & (y <= b)
    recent, base = within(T - r + 1, T), within(T - 2 * r + 1, T - r)
    return (np.log((s["share"][recent].sum() + 1) / (s["share"][base].sum() + 1)), _mean(s["hot"][recent]),
            _mean(s["novel"][recent]), _mean(s["originality"][recent]), _mean(s["early"][within(T - w - 2, T - w)]),
            _mean(s["global"][within(T - 3, T - 1)]), _mean(s["science"][recent]))


def scored_signals(weights):
    """The signals that enter the score: those with a weight above zero (a signal at weight 0 is still
    computed and reported, e.g. science after the rule of 9 Dec 2026)."""
    return [s for s in SIGNALS if weights.get(s, 1) > 0]


def score(signals, weights, targets):
    """Percentile of each signal among the targets, then the weighted mean (an undefined signal gives its
    weight to the others)."""
    ref = signals[targets]
    pct = pd.DataFrame({s: present.percentile_against(signals[s], ref[s]) for s in SIGNALS})
    return pct, present.combine(pct, weights)


# ---------------------------------------------------------------- what happened after T

def value_after(T, families, citations, cpc, cfg):
    """Citations each family of T-r+1..T received after T and within `horizon` years of its priority,
    relative to its cohort (main subclass x year x office group). Citations known at T are left out."""
    H, r = cfg["future_score"]["horizon"], cfg["future_score"]["recent_years"]
    fam = families[families["year"].between(T - r + 1, T)]
    df = citations.merge(fam[["docdb_family_id", "year"]], on="docdb_family_id")
    df = df[(df["citing_year"] > T) & (df["citing_year"] <= df["year"] + H)]
    return cohort_relative(fam, df.groupby("docdb_family_id").size(), cpc,
                           cfg["present_score"].get("cohort_offices", ()))


def kickoff_outcomes_after(T, families, offices, cpc, cfg):
    """Grants and family growth of each family of T-r+1..T, relative to its cohort (the kickoff's list)."""
    H, r = cfg["future_score"]["horizon"], cfg["future_score"]["recent_years"]
    fam = families[families["year"].between(T - r + 1, T)]
    cohorts = cfg["present_score"].get("cohort_offices", ())
    granted = fam.set_index("docdb_family_id")["is_granted"].astype(float)
    df = offices[offices["appln_auth"].ne("WO")].merge(fam[["docdb_family_id", "year"]], on="docdb_family_id")
    filed = pd.to_datetime(df["first_filing"], errors="coerce").dt.year
    added = df[(filed > T) & (filed <= df["year"] + H)].groupby("docdb_family_id")["appln_auth"].nunique()
    return {"grants": cohort_relative(fam, granted, cpc, cohorts),
            "family_growth": cohort_relative(fam, added, cpc, cohorts)}


def outcomes_after(T, rows, families, cpc, cfg, citations=None, offices=None):
    """Growth, impact and value of every applicant after T, from today's data (the realised future)."""
    H = cfg["future_score"]["horizon"]
    df = rows.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    after, before = fractional(df, T + 1, T + H), fractional(df, T - H + 1, T)
    firms = df["applicant"].unique()
    out = pd.DataFrame(index=firms)
    out["growth"] = np.log((after.reindex(firms).fillna(0) + 1) / (before.reindex(firms).fillna(0) + 1))
    influence = present.family_influence(families, cpc, cfg["present_score"].get("cohort_offices", ()))
    out["impact"] = window_mean(df, influence, T + 1, T + H)
    if citations is not None:
        r = cfg["future_score"]["recent_years"]
        out["value"] = window_mean(df, value_after(T, families, citations, cpc, cfg), T - r + 1, T)
    if offices is not None:
        r = cfg["future_score"]["recent_years"]
        for name, values in kickoff_outcomes_after(T, families, offices, cpc, cfg).items():
            out[name] = window_mean(df, values, T - r + 1, T)
    return out


def spearman(x, y):
    ok = x.notna() & y.notna()
    return float(x[ok].rank().corr(y[ok].rank())) if ok.sum() > 2 else np.nan


def hit_rate(pred, real, share):
    """Expected top-`share` overlap under uniform, independent cutoff tie-breaking.

    If a cutoff score is tied across more firms than there are remaining top-k
    slots, each tied firm receives its inclusion probability. The resulting
    expected overlap / k is independent of row order, and agrees with the
    standard exact top-k hit rate when neither cutoff has ties.
    """
    ok = pred.notna() & real.notna()
    pred, real = pred[ok], real[ok]
    if pred.empty:
        return 0.0
    k = min(len(pred), max(1, int(round(share * len(pred)))))

    def inclusion_probs(values):
        cutoff = values.nlargest(k).iloc[-1]
        above = values.gt(cutoff)
        tied = values.eq(cutoff)
        fraction = (k - int(above.sum())) / int(tied.sum())
        return above.astype(float) + tied.astype(float) * fraction

    return float((inclusion_probs(pred) * inclusion_probs(real)).sum() / k)


def learned_weights(pct, outcome):
    """Non-negative least squares on percentiles (projected): weights that best rank the outcome at one T."""
    ok = pct.notna().all(axis=1) & outcome.notna()
    X, y = pct[ok].to_numpy() - 0.5, outcome[ok].to_numpy() - 0.5
    coef = np.clip(np.linalg.lstsq(X, y, rcond=None)[0], 0, None)
    if coef.sum() == 0:
        coef = np.ones_like(coef)
    return dict(zip(pct.columns, coef / coef.sum()))


def rank_pct(x):
    """Percentile of each value among the others (mid-rank ties), NaN kept."""
    return present.percentile_against(x, x)


def backtest(data, cfg, flags):
    """Score at each T, compare with what happened next.

    Returns (metrics, firms): one metrics row per T and predictor, plus a pooled row (the mean over the
    T's), and one firm row per T with every predictor and outcome, for the intervals of `compare`.
    `past_plus` is past impact and the future score averaged (50/50, fixed beforehand): it tests whether
    our signals add anything to the best baseline.
    """
    f = cfg["future_score"]
    rows = firm_rows(data["applicants"], cfg)
    metrics, firms, learned = [], [], None
    for T in f["backtest_years"]:
        sig = signals_at(T, rows, data["families"], data["cpc"], flags, data["forward_citations"], cfg)
        sample = sig[~sig["is_client"].fillna(False) & sig["families_international"].ge(f["min_families"])]
        out = outcomes_after(T, rows, data["families"], data["cpc"], cfg,
                             data["forward_citations"], data["offices"]).reindex(sample.index)
        out["outcome"] = present.combine(pd.DataFrame({o: rank_pct(out[o]) for o in ("growth", "impact")}),
                                         {"growth": 1, "impact": 1})
        targets = pd.Series(True, index=sample.index)
        pct, sc = score(sample, f["weights"], targets)
        predictors = {"future_score": sc, **{s: pct[s] for s in SIGNALS}, **{b: sample[b] for b in BASELINES}}
        predictors["past_plus"] = present.combine(pd.DataFrame({"a": rank_pct(sc), "b": rank_pct(sample["past_impact"])}),
                                                  {"a": 1, "b": 1})
        if learned is not None:
            predictors["future_score_learned"] = present.combine(pct, learned)
        for name, pred in predictors.items():
            row = {"T": T, "predictor": name, "firms": int(pred.notna().sum())}
            for o in (o for o in OUTCOMES if o in out):
                row[f"spearman_{o}"] = round(spearman(pred, out[o]), 3)
            row["hit_rate_outcome"] = round(hit_rate(pred, out["outcome"], f["top_share"]), 3)
            metrics.append(row)
        if learned is None:
            learned = learned_weights(pct, out["outcome"])
            metrics.append({"T": T, "predictor": "learned weights: " + ", ".join(
                f"{k} {v:.2f}" for k, v in learned.items() if v > 0)})
        firms.append(pd.DataFrame(predictors).join(sample[["families_international"]]).join(out).assign(T=T))
    metrics = pd.DataFrame(metrics)
    scored = metrics.dropna(subset=["firms"])
    pooled = scored.groupby("predictor").agg({c: "mean" for c in scored.columns if c.startswith(("spearman", "hit"))})
    pooled = pooled.round(3).assign(T="mean", firms=scored.groupby("predictor")["firms"].sum()).reset_index()
    return pd.concat([metrics, pooled], ignore_index=True), pd.concat(firms)


def compare(firms, against="past_impact", candidates=("future_score", "past_plus", "future_score_learned"),
            n=1000, seed=31):
    """Spearman of each candidate minus the baseline's, per outcome, with a 90% interval.

    Firms, not rows, are resampled with replacement: a firm drawn twice counts twice in every T
    where it was scored, so one resample serves every T, candidate and outcome. Most firms are scored
    at all three T's and their windows overlap, so the T's are not independent samples; resampling
    each T on its own would make the pooled interval too narrow. The pooled gap is the mean of the
    per-T gaps over the T's where the candidate exists. An interval above 0 means the candidate ranks
    the firms better than the baseline beyond sampling noise.
    """
    rng = np.random.default_rng(seed)
    years = sorted(firms["T"].unique())
    cands = [c for c in candidates if c in firms]
    keys = [(c, o) for c in cands for o in OUTCOMES if o in firms]

    def gaps(d):
        return {(c, o): spearman(d[c], d[o]) - spearman(d[against], d[o]) for c, o in keys}

    point = {T: gaps(firms[firms["T"] == T]) for T in years}
    draws = {T: {k: np.empty(n) for k in keys} for T in years}
    ids = pd.Index(firms.index.unique())
    by_T = {T: firms[firms["T"] == T] for T in years}
    pos = {T: ids.get_indexer(d.index) for T, d in by_T.items()}       # each row's firm in `ids`
    for b in range(n):
        times = np.bincount(rng.integers(0, len(ids), len(ids)), minlength=len(ids))
        for T in years:
            d = by_T[T]
            g = gaps(d.iloc[np.repeat(np.arange(len(d)), times[pos[T]])])
            for k in keys:
                draws[T][k][b] = g[k]
    rows = []
    for c, o in keys:
        valid = [T for T in years if np.isfinite(point[T][(c, o)])]
        for T in years + ["mean"]:
            if T == "mean":
                est = np.mean([point[t][(c, o)] for t in valid]) if valid else np.nan
                sims = np.nanmean(np.array([draws[t][(c, o)] for t in valid]), axis=0) if valid else np.array([np.nan])
            else:
                est, sims = point[T][(c, o)], draws[T][(c, o)]
            lo, hi = np.nanpercentile(sims, [5, 95]) if np.isfinite(sims).any() else (np.nan, np.nan)
            rows.append({"candidate": c, "baseline": against, "outcome": o, "T": T,
                         "gap": round(float(est), 3), "low": round(float(lo), 3), "high": round(float(hi), 3)})
    return pd.DataFrame(rows)


def live_score(data, cfg, flags, firms):
    """The future score at the last complete year for the given firms (the Step 3 targets and the client)."""
    T = cfg["years"]["last_complete"]
    rows = firm_rows(data["applicants"], cfg)
    sig = signals_at(T, rows, data["families"], data["cpc"], flags, data["forward_citations"], cfg)
    sig = sig.reindex(firms.index)
    targets = ~firms["is_client"].astype(bool)
    pct, sc = score(sig, cfg["future_score"]["weights"], targets)
    table = sig[list(SIGNALS)].join(pct.add_suffix("_pct"))
    table["future_score"] = sc.round(3)
    table["signals_scored"] = pct[scored_signals(cfg["future_score"]["weights"])].notna().sum(axis=1)  # gaps: few recent families
    table["rank"] = table.loc[targets, "future_score"].rank(ascending=False, method="min")
    table.insert(0, "is_client", firms["is_client"].astype(bool))
    table.index.name = "applicant"
    return table.sort_values(["is_client", "future_score"], ascending=[True, False])


def main():
    cfg = load_config()
    data = load(cfg)
    fam = data["families"]
    flags = {"novel": novel_families(data["cpc"], fam), "global": global_families(data["offices"], fam)}
    metrics, firms = backtest(data, cfg, flags)

    path = TABLES_DIR / "present_score.csv"
    step3 = pd.read_csv(path, index_col=0) if path.exists() else present.present_score(
        data["applicants"], fam, data["cpc"], cfg, present.load_processed(cfg, ("segments",))["segments"])
    # the live score uses the families Step 3 scores (the LLM filter, if on: present.llm_filtered), so
    # both axes of the quadrant rest on the same families; the sector-wide flags and the backtest (past
    # years, firms without LLM labels) keep all families
    kept, _ = present.llm_filtered(fam, cfg)
    live = live_score(dict(data, families=kept), cfg, flags, step3)
    f = cfg["future_score"]
    # every candidate against past impact; the two main ones also against size and trend (the kickoff:
    # "compare with baselines from the literature"), same resamples for all
    runs = (("past_impact", ("future_score", "past_plus", "future_score_learned")),
            ("size", ("future_score", "past_plus")), ("momentum", ("future_score", "past_plus")))
    gaps = pd.concat([compare(firms, against=b, candidates=c, n=f.get("bootstrap", 1000), seed=f.get("seed", 31))
                      .assign(against=b) for b, c in runs], ignore_index=True)
    ensure_dirs()
    gaps.to_csv(TABLES_DIR / "future_score_compare.csv", index=False)
    live.to_csv(TABLES_DIR / "future_score.csv")
    metrics.to_csv(TABLES_DIR / "future_score_backtest.csv", index=False)
    firms.to_csv(TABLES_DIR / "future_score_backtest_firms.csv")

    print(f"Step 4 | {cfg['sector']} | env {cfg['env']} | backtest at T = {f['backtest_years']}, "
          f"horizon {f['horizon']} years, firms with {f['min_families']}+ international families")
    scored = metrics.dropna(subset=["firms"]).assign(T=lambda d: d["T"].astype(str))
    order = ["future_score", "future_score_learned", "past_plus", *SIGNALS, *BASELINES]
    table = lambda col: scored.pivot(index="predictor", columns="T", values=col).reindex(
        [o for o in order if o in set(scored["predictor"])])
    with pd.option_context("display.width", 200, "display.max_columns", None, "display.precision", 2):
        firms_per_T = scored[scored["predictor"] == "future_score"].set_index("T")["firms"].drop("mean", errors="ignore")
        print("firms per T:", firms_per_T.astype(int).to_dict())
        for col, title in (("spearman_outcome", "Spearman with the outcome (growth and impact after T)"),
                           ("spearman_growth", "Spearman with growth only"),
                           ("spearman_impact", "Spearman with impact only"),
                           ("spearman_value", "Spearman with value: citations after T to the families filed by T"),
                           ("spearman_grants", "Spearman with grants of the families filed by T"),
                           ("spearman_family_growth", "Spearman with family growth: offices entered after T"),
                           ("hit_rate_outcome", f"hit rate in the top {f['top_share']:.0%} (chance = {f['top_share']:.2f})")):
            print(f"{title}:")
            print(table(col))
        names = {"past_impact": "past impact", "size": "size", "momentum": "trend (momentum alone)"}
        for b, _ in runs:
            print(f"gap to the {names[b]} baseline (Spearman difference, 90% interval, pooled over T):")
            mean = gaps[gaps["T"].eq("mean") & gaps["against"].eq(b)]
            pooled = mean.pivot(index="candidate", columns="outcome", values=["gap", "low", "high"])
            for cand in pooled.index:
                cells = [f"{o} {pooled.loc[cand, ('gap', o)]:+.2f} [{pooled.loc[cand, ('low', o)]:+.2f}, "
                         f"{pooled.loc[cand, ('high', o)]:+.2f}]" for o in OUTCOMES if ('gap', o) in pooled]
                print(f"  {cand:<22} " + "   ".join(cells))
        for line in metrics.loc[metrics["firms"].isna(), "predictor"]:
            print(line)
        print(f"\nfuture score at T = {cfg['years']['last_complete']}, Step 3 firms:")
        print(live[["future_score", "rank", "signals_scored", *[f"{s}_pct" for s in SIGNALS]]].rename(
            index=lambda s: s[:34]).round(2).to_string())
    print(f"-> {TABLES_DIR}/future_score.csv, future_score_backtest.csv, future_score_backtest_firms.csv, "
          f"future_score_compare.csv")


if __name__ == "__main__":
    main()
