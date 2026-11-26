"""Step 4 · Future score of the selected firms (x-axis of the quadrant): our own algorithm.

    python src/05_future_score.py      # on TIP, after 02_clean.py and 04_present_score.py

Grants and citations do not exist yet for recent filings, so the score reads six signals a firm
shows at a year T, each from what was public at T: families with priority year up to T, citations
from families up to T, filings at other offices up to T.

    momentum       growth of the firm's families: T-2..T against T-5..T-3 (log ratio)
    hot_fields     how fast the sector grows in the main CPC subclasses of the firm's recent families
                   ("early filing in hot subfields", kickoff)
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

Each signal becomes a percentile among the firms scored; the score is their weighted mean (equal
weights by default). Generality is left out: it needs forward citations, which recent families do
not have yet.

Backtest (kickoff: "freeze time at T"). For each T in `backtest_years`, firms with `min_families`
international families in T-5..T-1 (international as known at T) are scored with data up to T only,
and compared with what happened in T+1..T+5:
    growth   log ratio of the firm's fractional families T+1..T+5 against T-4..T
    impact   mean citations of its families filed in T+1..T+5, relative to their cohort
    outcome  mean percentile of growth and impact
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

SIGNALS = ("momentum", "hot_fields", "novelty", "originality", "early_impact", "global_intent")
BASELINES = ("size", "past_impact")       # momentum alone is the third baseline (trend)
OUTCOMES = ("growth", "impact", "outcome")


# ---------------------------------------------------------------- data

def load(cfg):
    env = cfg["env"].lower()
    data = present.load_processed(cfg, names=("families", "applicants", "cpc"))
    for name in ("forward_citations", "offices"):
        data[name] = pd.read_parquet(DATA_DIR / "raw" / f"{name}_{env}.parquet")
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
    """The six signals of every applicant at T, from data up to T only. One row per applicant."""
    f = cfg["future_score"]
    r = f["recent_years"]
    recent, base = (T - r + 1, T), (T - 2 * r + 1, T - r)
    fam = families[families["year"] <= T]
    rows = rows.merge(fam[["docdb_family_id", "year"]], on="docdb_family_id")

    out = pd.DataFrame(index=rows["applicant"].unique())
    out["momentum"] = np.log((fractional(rows, *recent).reindex(out.index).fillna(0) + 1)
                             / (fractional(rows, *base).reindex(out.index).fillna(0) + 1))
    sub = fam["docdb_family_id"].map(present.main_subclass(cpc)).fillna("none").set_axis(fam["docdb_family_id"])
    size = lambda a, b: sub[fam.set_index("docdb_family_id")["year"].between(a, b)].value_counts()
    growth = np.log((size(*recent) + 5) / (size(*base).reindex(size(*recent).index).fillna(0) + 5))
    out["hot_fields"] = window_mean(rows, sub.map(growth), *recent)
    out["novelty"] = window_mean(rows, flags["novel"], *recent)
    out["originality"] = window_mean(rows, fam.set_index("docdb_family_id").get("originality"), *recent) \
        if "originality" in fam else np.nan
    w = f["early_window"]
    early = cohort_relative(fam[fam["year"] <= T - w], citations_known(citations, fam, T, w), cpc,
                            cfg["present_score"].get("cohort_offices", ()))
    out["early_impact"] = window_mean(rows, early, T - w - 2, T - w)
    out["global_intent"] = window_mean(rows, flags["global"], T - 3, T - 1)

    # baselines and the sample rule, also from data up to T
    out["size"] = fractional(rows, T - 4, T).reindex(out.index).fillna(0)
    past = cohort_relative(fam, citations_known(citations, fam, T), cpc, cfg["present_score"].get("cohort_offices", ()))
    out["past_impact"] = window_mean(rows, past, T - 9, T - 1)
    intl = rows[rows["year"].between(T - 5, T - 1) & rows["docdb_family_id"].map(flags["global"]).eq(1)]
    out["families_international"] = intl.groupby("applicant")["docdb_family_id"].nunique().reindex(out.index).fillna(0)
    out["is_client"] = rows.groupby("applicant")["is_client"].any().reindex(out.index)
    return out


def score(signals, weights, targets):
    """Percentile of each signal among the targets, then the weighted mean (an undefined signal gives its
    weight to the others)."""
    ref = signals[targets]
    pct = pd.DataFrame({s: present.percentile_against(signals[s], ref[s]) for s in SIGNALS})
    return pct, present.combine(pct, weights)


# ---------------------------------------------------------------- what happened after T

def outcomes_after(T, rows, families, cpc, cfg):
    """Growth and impact of every applicant over T+1..T+H, from today's data (the realised future)."""
    H = cfg["future_score"]["horizon"]
    df = rows.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    after, before = fractional(df, T + 1, T + H), fractional(df, T - H + 1, T)
    firms = df["applicant"].unique()
    out = pd.DataFrame(index=firms)
    out["growth"] = np.log((after.reindex(firms).fillna(0) + 1) / (before.reindex(firms).fillna(0) + 1))
    influence = present.family_influence(families, cpc, cfg["present_score"].get("cohort_offices", ()))
    out["impact"] = window_mean(df, influence, T + 1, T + H)
    return out


def spearman(x, y):
    ok = x.notna() & y.notna()
    return float(x[ok].rank().corr(y[ok].rank())) if ok.sum() > 2 else np.nan


def hit_rate(pred, real, share):
    """Share of the real top `share` found in the predicted top `share`."""
    ok = pred.notna() & real.notna()
    k = max(1, int(round(share * ok.sum())))
    return len(set(pred[ok].nlargest(k).index) & set(real[ok].nlargest(k).index)) / k


def learned_weights(pct, outcome):
    """Non-negative least squares on percentiles (projected): weights that best rank the outcome at one T."""
    ok = pct.notna().all(axis=1) & outcome.notna()
    X, y = pct[ok].to_numpy() - 0.5, outcome[ok].to_numpy() - 0.5
    coef = np.clip(np.linalg.lstsq(X, y, rcond=None)[0], 0, None)
    if coef.sum() == 0:
        coef = np.ones_like(coef)
    return dict(zip(pct.columns, coef / coef.sum()))


def backtest(data, cfg, flags):
    """Score at each T, compare with what happened next; returns (metrics, firm table)."""
    f = cfg["future_score"]
    rows = firm_rows(data["applicants"], cfg)
    metrics, firms, learned = [], [], None
    for T in f["backtest_years"]:
        sig = signals_at(T, rows, data["families"], data["cpc"], flags, data["forward_citations"], cfg)
        sample = sig[~sig["is_client"].fillna(False) & sig["families_international"].ge(f["min_families"])]
        out = outcomes_after(T, rows, data["families"], data["cpc"], cfg).reindex(sample.index)
        out["outcome"] = present.combine(pd.DataFrame(
            {o: present.percentile_against(out[o], out[o]) for o in ("growth", "impact")}), {"growth": 1, "impact": 1})
        targets = pd.Series(True, index=sample.index)
        pct, sc = score(sample, f["weights"], targets)
        predictors = {"future_score": sc, **{s: pct[s] for s in SIGNALS}, **{b: sample[b] for b in BASELINES}}
        if learned is not None:
            predictors["future_score_learned"] = present.combine(pct, learned)
        for name, pred in predictors.items():
            row = {"T": T, "predictor": name, "firms": int(pred.notna().sum())}
            for o in OUTCOMES:
                row[f"spearman_{o}"] = round(spearman(pred, out[o]), 3)
            row["hit_rate_outcome"] = round(hit_rate(pred, out["outcome"], f["top_share"]), 3)
            metrics.append(row)
        if learned is None:
            learned = learned_weights(pct, out["outcome"])
            metrics.append({"T": T, "predictor": "learned weights: " + ", ".join(
                f"{k} {v:.2f}" for k, v in learned.items() if v > 0)})
        firms.append(sample.join(pct.add_suffix("_pct")).assign(T=T, future_score=sc).join(out))
    return pd.DataFrame(metrics), pd.concat(firms)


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
    table["signals_scored"] = pct.notna().sum(axis=1)       # a firm with few recent families has gaps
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
    live = live_score(data, cfg, flags, step3)
    ensure_dirs()
    live.to_csv(TABLES_DIR / "future_score.csv")
    metrics.to_csv(TABLES_DIR / "future_score_backtest.csv", index=False)
    firms.to_csv(TABLES_DIR / "future_score_backtest_firms.csv")

    f = cfg["future_score"]
    print(f"Step 4 | {cfg['sector']} | env {cfg['env']} | backtest at T = {f['backtest_years']}, "
          f"horizon {f['horizon']} years, firms with {f['min_families']}+ international families")
    show = metrics.dropna(subset=["firms"]).pivot(index="predictor", columns="T", values="spearman_outcome")
    hits = metrics.dropna(subset=["firms"]).pivot(index="predictor", columns="T", values="hit_rate_outcome")
    order = ["future_score", "future_score_learned", *SIGNALS, *BASELINES]
    with pd.option_context("display.width", 200, "display.precision", 2):
        print("Spearman with the outcome (growth and impact after T):")
        print(show.reindex([o for o in order if o in show.index]))
        print(f"hit rate in the top {f['top_share']:.0%} (chance = {f['top_share']:.2f}):")
        print(hits.reindex([o for o in order if o in hits.index]))
        for line in metrics.loc[metrics["firms"].isna(), "predictor"]:
            print(line)
        print(f"\nfuture score at T = {cfg['years']['last_complete']}, Step 3 firms:")
        print(live[["future_score", "rank", "signals_scored", *[f"{s}_pct" for s in SIGNALS]]].rename(
            index=lambda s: s[:34]).round(2).to_string())
    print(f"-> {TABLES_DIR}/future_score.csv, future_score_backtest.csv, future_score_backtest_firms.csv")


if __name__ == "__main__":
    main()
