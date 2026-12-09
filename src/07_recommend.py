"""Step 6 · The evidence for the recommendation: core competences of each firm on the quadrant and its fit
with the client. Run after 06_quadrant.py.

    python src/07_recommend.py     # -> outputs/tables/recommendation_profile.csv, recommendation_top_groups.csv

The kickoff asks to justify the pick from the quadrant, explain its core competences (Prahalad &
Hamel, 1990) and weigh acquisition against partnership by the fit with the client's competences and
complementary assets (Teece, 1986). For every firm of the quadrant, over the Step 3 window:

Core competences
    breadth           CPC subclasses and segments it files in, and 1 - HHI over its subclasses
                      ("access to many markets")
    rta_<segment>     revealed technological advantage (Patel & Pavitt, 1997): the firm's share of its
                      families in the segment over the sector's share; above 1 = specialised
    centrality        distinct applicants of the sector whose families cite the firm's ("hard to
                      imitate": others build on it)
    persistence       years with filings over 2000 to the last complete year

Fit with J&J
    proximity         cosine of the firm's and J&J's families over CPC main groups (Jaffe, 1986): close
                      = J&J can absorb it (absorptive capacity, Cohen & Levinthal, 1990)
    complement        share of the firm's families in segments where J&J has no advantage (RTA < 1):
                      what it adds that J&J does not have (Teece, 1986)
    jj_cites_firm     J&J families citing the firm's: J&J already builds on its patents (dependency,
                      freedom to operate)
    firm_cites_jj     the firm's families citing J&J's
    co_filed          families filed together with J&J
"""

import importlib

import numpy as np
import pandas as pd

from config import DATA_DIR, TABLES_DIR, ensure_dirs, load_config

present = importlib.import_module("04_present_score")


def window(families, cfg):
    return families[families["year"].between(cfg["present_score"]["first_year"], cfg["years"]["last_complete"])]


def owned(applicants, firms):
    """(applicant, family) pairs of the given firms, one row each."""
    rows = applicants[applicants["applicant"].isin(firms)]
    return rows[["applicant", "docdb_family_id"]].drop_duplicates()


def cosine(a, b):
    a, b = a.align(b, fill_value=0)
    norm = np.sqrt((a ** 2).sum() * (b ** 2).sum())
    return float((a * b).sum() / norm) if norm else np.nan


def competences(pairs, families, segments, cpc, cfg):
    """Breadth, RTA per segment and persistence of each firm."""
    last = cfg["years"]["last_complete"]
    win = window(families, cfg)["docdb_family_id"]
    inwin = pairs[pairs["docdb_family_id"].isin(win)]
    sub = cpc[["docdb_family_id", "subclass"]].drop_duplicates()
    s = inwin.merge(sub, on="docdb_family_id")
    out = pd.DataFrame(index=pd.Index(pairs["applicant"].unique(), name="applicant"))
    out["subclasses"] = s.groupby("applicant")["subclass"].nunique()
    shares = s.groupby(["applicant", "subclass"]).size()
    shares = shares / shares.groupby(level=0).transform("sum")
    out["diversity"] = 1 - (shares ** 2).groupby(level=0).sum()

    segs = segments[segments["segment"].isin(cfg["segments"])][["docdb_family_id", "segment"]].drop_duplicates()
    seg_win = segs[segs["docdb_family_id"].isin(win)]
    f = inwin.merge(seg_win, on="docdb_family_id")
    out["segments"] = f.groupby("applicant")["segment"].nunique()
    firm_share = f.groupby(["applicant", "segment"]).size() / inwin.groupby("applicant").size()
    sector_share = seg_win.groupby("segment").size() / len(win)
    rta = (firm_share / sector_share.reindex(firm_share.index.get_level_values(1)).to_numpy()).unstack()
    out = out.join(rta.reindex(columns=list(cfg["segments"])).add_prefix("rta_"))

    years = pairs.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    years = years[years["year"].between(cfg["years"]["min"], last)]
    out["years_active"] = years.groupby("applicant")["year"].nunique()
    out["first_year"] = years.groupby("applicant")["year"].min()
    return out


def centrality(pairs, applicants, citations):
    """Distinct other applicants of the sector whose families cite each firm's families (all years)."""
    cited = pairs.merge(citations[["docdb_family_id", "citing_family_id"]], on="docdb_family_id")
    citing = applicants[["docdb_family_id", "applicant"]].drop_duplicates().rename(
        columns={"docdb_family_id": "citing_family_id", "applicant": "citing_applicant"})
    links = cited.merge(citing, on="citing_family_id")
    links = links[links["citing_applicant"] != links["applicant"]]
    return links.groupby("applicant")["citing_applicant"].nunique()


def fit_with_client(pairs, applicants, families, segments, cpc, citations, cfg, rta):
    """Proximity, complementarity, citation links and co-filing of each firm with the client."""
    client = cfg["client"]
    win = window(families, cfg)["docdb_family_id"]
    groups = cpc[["docdb_family_id", "main_group"]].drop_duplicates()
    inwin = pairs[pairs["docdb_family_id"].isin(win)].merge(groups, on="docdb_family_id")
    vectors = inwin.groupby(["applicant", "main_group"]).size()
    mine = applicants.loc[applicants["applicant"].eq(client), "docdb_family_id"].unique()
    mine = np.intersect1d(mine, families["docdb_family_id"])
    jj = groups[groups["docdb_family_id"].isin(np.intersect1d(mine, win))].groupby("main_group").size()

    out = pd.DataFrame(index=pd.Index(pairs["applicant"].unique(), name="applicant"))
    out["proximity"] = [cosine(vectors.loc[a], jj) if a in vectors.index.get_level_values(0) else np.nan
                        for a in out.index]
    weak = [s for s in cfg["segments"] if not (rta.get(f"rta_{s}", pd.Series(dtype=float)).get(client, 0) >= 1)]
    segs = segments[segments["segment"].isin(weak) & segments["docdb_family_id"].isin(win)]
    fam_win = pairs[pairs["docdb_family_id"].isin(win)]
    in_weak = fam_win[fam_win["docdb_family_id"].isin(segs["docdb_family_id"])].groupby("applicant").size()
    out["complement"] = (in_weak / fam_win.groupby("applicant").size()).reindex(out.index).fillna(0)

    cites = citations[["docdb_family_id", "citing_family_id"]]
    firm_fams = pairs.groupby("applicant")["docdb_family_id"].apply(set)
    jj_set = set(mine)
    out["jj_cites_firm"] = [int(cites[cites["citing_family_id"].isin(jj_set)
                                      & cites["docdb_family_id"].isin(firm_fams.get(a, set()))].shape[0])
                            for a in out.index]
    out["firm_cites_jj"] = [int(cites[cites["docdb_family_id"].isin(jj_set)
                                      & cites["citing_family_id"].isin(firm_fams.get(a, set()))].shape[0])
                            for a in out.index]
    out["co_filed"] = [len(firm_fams.get(a, set()) & jj_set) if a != client else np.nan for a in out.index]
    out.loc[out.index == client, ["jj_cites_firm", "firm_cites_jj"]] = np.nan   # the client's own citations
    return out


def top_groups(pairs, families, cpc, cfg, n=5):
    """The n CPC main groups where each firm files most in the window, with their short titles."""
    win = window(families, cfg)["docdb_family_id"]
    groups = cpc[["docdb_family_id", "main_group"]].drop_duplicates()
    g = pairs[pairs["docdb_family_id"].isin(win)].merge(groups, on="docdb_family_id")
    counts = g.groupby(["applicant", "main_group"]).size().rename("families").reset_index()
    counts = counts.sort_values(["applicant", "families", "main_group"], ascending=[True, False, True])
    top = counts.groupby("applicant").head(n)
    titles = cfg.get("cpc_group_titles", {})
    return top.assign(title=top["main_group"].map(titles).fillna(""))


def profile(data, cfg, firms):
    pairs = owned(data["applicants"], list(firms.index))
    pairs = pairs[pairs["docdb_family_id"].isin(data["families"]["docdb_family_id"])]   # the families scored
    comp = competences(pairs, data["families"], data["segments"], data["cpc"], cfg)
    comp["centrality"] = centrality(pairs, data["applicants"], data["forward_citations"]).reindex(comp.index)
    fit = fit_with_client(pairs, data["applicants"], data["families"], data["segments"], data["cpc"],
                          data["forward_citations"], cfg, comp)
    table = firms.join(comp).join(fit)
    return table, top_groups(pairs, data["families"], data["cpc"], cfg)


def main():
    cfg = load_config()
    data = present.load_processed(cfg, ("families", "applicants", "cpc", "segments"))
    # the families Steps 3-5 score: without those the LLM labels not bioplastics (present.llm_filtered)
    data["families"], n_out = present.llm_filtered(data["families"], cfg)
    if n_out:
        print(f"LLM filter on: {n_out:,} families labelled not bioplastics are left out, as in Steps 3-5")
    data["forward_citations"] = pd.read_parquet(DATA_DIR / "raw" / f"forward_citations_{cfg['env'].lower()}.parquet")
    firms = pd.read_csv(TABLES_DIR / "quadrant.csv", index_col=0)
    table, groups = profile(data, cfg, firms)
    ensure_dirs()
    table.to_csv(TABLES_DIR / "recommendation_profile.csv")
    groups.to_csv(TABLES_DIR / "recommendation_top_groups.csv", index=False)

    cols = ["quadrant", "present_score", "future_score", "families", "subclasses", "segments", "diversity",
            "rta_medical_resorbable", "centrality", "years_active", "proximity", "complement",
            "jj_cites_firm", "firm_cites_jj", "co_filed"]
    show = table[[c for c in cols if c in table]].sort_values(["quadrant", "future_score"], ascending=[True, False])
    print(f"Step 6 | {cfg['sector']} | {len(table)} firms of the quadrant, window "
          f"{cfg['present_score']['first_year']}-{cfg['years']['last_complete']}")
    with pd.option_context("display.width", 250, "display.max_columns", None, "display.precision", 2):
        print(show.rename(index=lambda s: str(s)[:28]).to_string())
        rta = table.filter(like="rta_").rename(columns=lambda c: c[4:])
        print("\nrevealed technological advantage by segment (above 1 = specialised):")
        print(rta.rename(index=lambda s: str(s)[:28]).round(1).to_string())
    print(f"-> {TABLES_DIR}/recommendation_profile.csv, recommendation_top_groups.csv")


if __name__ == "__main__":
    main()
