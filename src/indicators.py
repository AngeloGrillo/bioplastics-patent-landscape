"""Indicator functions on pandas objects: no database access, so they can be unit-tested locally."""

import numpy as np
import pandas as pd


def herfindahl(counts):
    """Herfindahl-Hirschman Index in [0, 1]: sum of squared shares (1 = monopoly)."""
    counts = pd.Series(counts, dtype=float)
    shares = counts / counts.sum()
    return float((shares**2).sum())


def diversity(class_counts):
    """1 - sum of squared shares over CPC classes: originality on cited patents,
    generality on citing patents (Trajtenberg, Henderson & Jaffe, 1997). 0 = one class only."""
    if len(class_counts) == 0:
        return np.nan
    return 1.0 - herfindahl(class_counts)


def relative_citations(df, cites_col="fwd_cites_5y", cohort_cols=("cpc_subclass", "year")):
    """Citations divided by the mean of the same cohort (Hall, Jaffe & Trajtenberg, 2001).
    1 = as cited as the average family of its CPC subclass and priority year."""
    cohort_mean = df.groupby(list(cohort_cols))[cites_col].transform("mean")
    return df[cites_col] / cohort_mean.replace(0, np.nan)


def wilson_interval(successes, n, z=1.96):
    """95% Wilson confidence interval for a proportion: stays inside [0, 1] even with small n."""
    if n == 0:
        return (np.nan, np.nan)
    p = successes / n
    centre = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    return (centre - half, centre + half)


def route_precision(labelled, route_sizes):
    """Precision of the sector query per route, from a hand-labelled stratified sample.

    labelled: one row per sampled family, with "route" and "is_bioplastic" (1/0).
    route_sizes: number of families per route in the whole sector.
    The "all" row weights each route by its size, because the sample is stratified; its interval is the
    normal approximation for a stratified mean (Wilson has no stratified form).
    """
    labelled = labelled.dropna(subset=["is_bioplastic"])
    table = labelled.groupby("route")["is_bioplastic"].agg(n="size", hits="sum")
    table["precision"] = table["hits"] / table["n"]
    ci = [wilson_interval(h, n) for h, n in zip(table["hits"], table["n"])]
    table["ci_low"], table["ci_high"] = zip(*ci)
    table["families"] = route_sizes.reindex(table.index)
    weights = table["families"] / table["families"].sum()
    table.loc["all", ["n", "hits", "families"]] = table[["n", "hits", "families"]].sum()
    routes = table.drop("all")
    overall = (routes["precision"] * weights).sum()
    # stratified sample: the variance of the weighted mean adds each route's, weighted by its share squared
    se = np.sqrt((weights**2 * routes["precision"] * (1 - routes["precision"]) / routes["n"]).sum())
    table.loc["all", ["precision", "ci_low", "ci_high"]] = [overall, max(0.0, overall - 1.96 * se), min(1.0, overall + 1.96 * se)]
    return table


def pairwise_scores(gold, predicted):
    """Pairwise precision, recall and F1 of a grouping of names against gold groups (tutorial 11).

    A pair of names is merged correctly when both groupings put it together. Precision: share of the
    pairs we merged that belong together; recall: share of the pairs that belong together we merged.
    """
    from math import comb

    pairs = lambda sizes: sum(comb(int(n), 2) for n in sizes)
    df = pd.DataFrame({"gold": list(gold), "pred": list(predicted)})
    tp = pairs(df.groupby(["gold", "pred"]).size())
    merged, together = pairs(df.groupby("pred").size()), pairs(df.groupby("gold").size())
    precision = tp / merged if merged else 1.0
    recall = tp / together if together else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"groups": df["pred"].nunique(), "precision": precision, "recall": recall, "f1": f1}


def cohen_kappa(a, b):
    """Agreement between two labellers beyond chance (Cohen, 1960): (p_o - p_e) / (1 - p_e).

    a, b: sequences of 0/1 labels given to the same items, in the same order.
    p_o: share of items with the same label.
    p_e: agreement expected by chance, if each labeller gave 1s at their own rate.
    Returns 1 for perfect agreement, 0 for chance level, < 0 for worse than chance,
    and NaN when p_e == 1 (both gave one and the same label to everything).
    """
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    p_o = np.mean(a == b)
    p_a, p_b = a.mean(), b.mean()
    p_e = p_a * p_b + (1 - p_a) * (1 - p_b)
    if p_e == 1:
        return np.nan
    return float((p_o - p_e) / (1 - p_e))


def grant_rate(families, as_of_year, min_age):
    """Success indicator (Guellec & van Pottelsberghe, 2000): granted / filed, only on
    families old enough to have been decided.

    families: one row per DOCDB family, with columns "year" (earliest priority year)
              and "is_granted" (1 if any application in the family was granted).
    as_of_year: the year the data refer to (the extraction year, or T in a backtest).
    min_age: how many years a family needs before it counts as "decided".

    Returns a float in [0, 1], or NaN if no family is old enough.
    """
    eligible = families[families["year"] <= as_of_year - min_age]   # old enough to have been decided
    if eligible.empty:
        return float("nan")
    return float(eligible["is_granted"].mean())
