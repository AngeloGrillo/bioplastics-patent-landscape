"""Step 3 · Present score of the selected firms (y-axis of the quadrant). Run after 02_clean.py.

    python src/04_present_score.py      # -> outputs/tables/present_score.csv, present_score_sensitivity.csv

Firms: the `present_score.top` largest applicants by fractional families in the window
(`present_score.first_year` to the last complete year), of the types in `present_score.types`, with at
least `min_families` families; the client is added as a benchmark and never counts as a target.

Four areas, one indicator each, computed on the firm's families in the window (full count):
- Influence: mean forward citations relative to the cohort of the same main CPC subclass and priority
  year (Hall, Jaffe & Trajtenberg, 2001). The cohort removes the age effect: a 2021 family is compared
  with other 2021 families, so recent firms are not penalised for having had less time to be cited.
- Volume: fractional families of the firm / all sector families in the window.
- Success: grant rate on the families old enough to have been decided (indicators.grant_rate).
- Globalisation: mean number of distinct filing offices per family (WO not counted).

Each area becomes a percentile among the target firms (mid-rank for ties), so a single giant does
not flatten the others; the score is the weighted mean of the percentiles available. A firm with an
area undefined (no family old enough for the grant rate) is scored on the others and flagged.
The sensitivity table shows how much the ranking moves when an area is dropped or doubled.
"""

import pandas as pd

from config import DATA_DIR, TABLES_DIR, ensure_dirs, load_config
from indicators import grant_rate, relative_citations

AREAS = ("influence", "volume", "success", "globalisation")


def load_processed(cfg, names=("families", "applicants", "cpc")):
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


def family_influence(families, cpc):
    """Forward citations of each family relative to its cohort (main subclass x priority year).

    Families without a class form a cohort of their own per year, so they are not dropped.
    """
    df = families[["docdb_family_id", "year", "fwd_cites"]].copy()
    df["cpc_subclass"] = df["docdb_family_id"].map(main_subclass(cpc)).fillna("none")
    df["influence"] = relative_citations(df, cites_col="fwd_cites", cohort_cols=("cpc_subclass", "year"))
    return df.set_index("docdb_family_id")["influence"]


def select_firms(applicants, families, cfg):
    """Applicants scored: one row each with type, main country, client flag, full and fractional families.

    Targets are the `top` largest by fractional families among those with at least `min_families`;
    the client is appended whatever its size.
    """
    p = cfg["present_score"]
    rows = applicants[applicants["docdb_family_id"].isin(families["docdb_family_id"])]
    rows = rows[rows["type"].isin(p["types"]) | rows["is_client"]]
    firms = rows.groupby("applicant").agg(families=("docdb_family_id", "nunique"),
                                          families_fractional=("share", "sum"),
                                          is_client=("is_client", "any"))
    firms["type"] = rows.groupby("applicant")["type"].agg(lambda t: t.value_counts().index[0])
    by_country = rows.dropna(subset=["ctry"]).groupby(["applicant", "ctry"])["share"].sum().reset_index()
    by_country = by_country.sort_values(["applicant", "share", "ctry"], ascending=[True, False, True])
    firms["country"] = by_country.drop_duplicates("applicant").set_index("applicant")["ctry"]   # largest share
    eligible = firms[~firms["is_client"] & (firms["families"] >= p["min_families"])]
    targets = eligible.sort_values(["families_fractional", "families"], ascending=False).head(p["top"])
    return pd.concat([targets, firms[firms["is_client"]]])


def area_values(firms, applicants, families, cpc, cfg):
    """Raw value of the four areas for each selected firm (columns of AREAS)."""
    p = cfg["present_score"]
    influence = family_influence(families, cpc)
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


def present_score(applicants, families, cpc, cfg):
    """The Step 3 table: one row per selected firm, raw areas, percentiles, score and rank."""
    p = cfg["present_score"]
    fam = window_families(families, cfg)
    firms = select_firms(applicants, fam, cfg)
    raw = area_values(firms, applicants, fam, cpc, cfg)
    targets = ~firms["is_client"]
    pct = pd.DataFrame({a: percentile_against(raw[a], raw.loc[targets, a]) for a in AREAS})
    table = firms.join(raw).join(pct.add_suffix("_pct"))
    table["areas_scored"] = pct.notna().sum(axis=1)
    table["present_score"] = combine(pct, p["weights"]).round(3)
    table["rank"] = table.loc[targets, "present_score"].rank(ascending=False, method="min")
    table.index.name = "applicant"
    return table.sort_values(["is_client", "present_score"], ascending=[True, False])


def sensitivity(table, weights):
    """Spearman correlation of the targets' ranking with the base one, each area dropped or doubled."""
    targets = table[~table["is_client"]]
    pct = targets[[f"{a}_pct" for a in AREAS]].set_axis(list(AREAS), axis=1)
    base = targets["present_score"]
    rows = []
    for area in AREAS:
        for label, factor in (("dropped", 0.0), ("doubled", 2.0)):
            w = dict(weights, **{area: weights[area] * factor})
            alt = combine(pct, w)
            top10 = set(base.nlargest(10).index) & set(alt.nlargest(10).index)
            rows.append({"area": area, "change": label, "spearman": round(base.rank().corr(alt.rank()), 3),   # Pearson on ranks
                         "same_top10": len(top10)})
    return pd.DataFrame(rows)


def main():
    cfg = load_config()
    data = load_processed(cfg)
    table = present_score(data["applicants"], data["families"], data["cpc"], cfg)
    sens = sensitivity(table, cfg["present_score"]["weights"])
    ensure_dirs()
    table.to_csv(TABLES_DIR / "present_score.csv")
    sens.to_csv(TABLES_DIR / "present_score_sensitivity.csv", index=False)

    p, last = cfg["present_score"], cfg["years"]["last_complete"]
    print(f"Step 3 | {cfg['sector']} | env {cfg['env']} | window {p['first_year']}-{last} | "
          f"{(~table['is_client']).sum()} firms with {p['min_families']}+ families, plus the client")
    cols = ["type", "country", "families", "influence", "success", "globalisation", "present_score"]
    with pd.option_context("display.width", 160, "display.max_columns", 20, "display.precision", 2):
        print(table[cols].head(15))
        print(table.loc[table["is_client"], cols + ["areas_scored"]])
    print(f"ranking robust to the weights: Spearman {sens['spearman'].min():.2f} at worst, "
          f"{sens['same_top10'].min()} of the top 10 kept at worst")
    print(f"-> {TABLES_DIR}/present_score.csv, present_score_sensitivity.csv")


if __name__ == "__main__":
    main()
