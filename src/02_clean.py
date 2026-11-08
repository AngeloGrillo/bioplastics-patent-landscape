"""Clean the raw extracts into analysis-ready tables (data/processed/, run after 01_extract.py).

- Unit of analysis: the DOCDB family, so each invention is counted once.
- Time: earliest priority year; families outside config `years` are dropped, the last
  `years.truncated` years are flagged as incomplete (18-month publication lag), not read as a decline.
- Applicants: PATSTAT standardised names (PSN), cleaned as in tutorial 11, then grouped by owner
  with our own rules for subsidiaries (config `applicant_groups`).

    python src/02_clean.py         # the tables below
    python src/02_clean.py names   # checks of the name harmonisation (runs where the raw data is)

Output, one parquet each:
  families     one row per family: year, flags, route and main segment, grant, offices, citations,
               originality and generality
  segments     one row per (family, segment) the family belongs to
  applicants   one row per (family, applicant): name, group, type, country, fractional share
  cpc          one row per (family, CPC symbol), with subclass and main group
"""

import importlib
import re
import sys

import pandas as pd

from config import DATA_DIR, ROOT, load_config
from indicators import diversity, pairwise_scores

LEGAL_FORMS = {   # tutorial 11: legal-form words dropped at the start and at the end of a name
    "INC", "INCORPORATED", "CORP", "CORPORATION", "CO", "COMPANY", "LTD", "LIMITED", "LLC", "LP", "PLC",
    "GMBH", "AG", "KG", "MBH", "SE", "SA", "SAS", "SPA", "SRL", "BV", "NV", "AB", "AS", "ASA", "OY", "OYJ",
    "KK", "KABUSHIKI", "KAISHA", "LTDA", "PTY", "THE", "AKTIENGESELLSCHAFT", "GESELLSCHAFT",
}


def clean_name(name):
    """Upper case, letters and digits only, legal-form words dropped at both ends.

    Dots are deleted, not turned into blanks, so "S.P.A." and "B.V." become SPA and BV and are
    dropped (tutorial 11 left them as "S P A"). "&" is read as AND, so "JOHNSON & JOHNSON" and
    "JOHNSON AND JOHNSON" are one name.
    """
    if pd.isna(name):
        return ""
    name = str(name).upper().replace(".", "").replace("&", " AND ")
    words = re.sub(r"[^A-Z0-9 ]", " ", name).split()
    while words and words[-1] in LEGAL_FORMS:
        words.pop()
    while words and words[0] in LEGAL_FORMS:
        words.pop(0)
    return " ".join(words)


def applicant_type(psn_sector):
    """PATSTAT psn_sector in the words of the deck (tutorial 11)."""
    s = str(psn_sector).upper()
    for key, label in (("UNIVERSITY", "university"), ("COMPANY", "firm"), ("GOV", "government / non-profit"),
                       ("HOSPITAL", "hospital"), ("INDIVIDUAL", "individual")):
        if key in s:
            return label
    return "unknown"


def owner_group(names, types, groups, aliases=None):
    """The owner of each applicant: a name that starts with a group's prefix, as a whole word, takes
    the group's name ("SYNTHES" matches "SYNTHES GMBH", not "SYNTHESIS LABS"). Individuals are never
    grouped, so a person named Janssen is not counted as J&J; applicants of unknown type are, because
    PATSTAT leaves the sector blank for some firms ("ETHICON INC.").

    Aliases are exact names, for organisations a prefix would confuse with others: "ZHEJIANG UNIV" is
    Zhejiang University, "ZHEJIANG UNIVERSITY OF TECHNOLOGY" is not.
    """
    owner = names.copy()
    can_group = types.ne("individual")
    for canonical, variants in (aliases or {}).items():
        owner[can_group & names.isin(variants)] = canonical
    for group, prefixes in groups.items():
        pattern = r"^(?:" + "|".join(re.escape(p) for p in prefixes) + r")(?: |$)"
        owner[can_group & names.str.contains(pattern)] = group
    return owner


def clean_applicants(raw, cfg):
    df = raw.copy()
    # a name in another script (Chinese, Cyrillic...) cleans to nothing: keep it as PATSTAT writes it,
    # or the PSN id, so that unrelated applicants are not merged into one blank "firm"
    df["name"] = df["psn_name"].map(clean_name)
    blank = df["name"].eq("")
    df.loc[blank, "name"] = df.loc[blank, "psn_name"].fillna("").str.strip()
    blank = df["name"].eq("")
    df.loc[blank, "name"] = "PSN " + df.loc[blank, "psn_id"].astype(str)
    df["type"] = df["psn_sector"].map(applicant_type)
    df["applicant"] = owner_group(df["name"], df["type"], cfg["applicant_groups"], cfg["applicant_aliases"])
    df["is_client"] = df["applicant"].eq(cfg["client"])

    # one country per applicant: the most frequent known one (tutorial 11)
    known = df[df["ctry"].fillna("").str.len() == 2].drop_duplicates(["docdb_family_id", "applicant", "ctry"])
    main_country = known.groupby("applicant")["ctry"].agg(lambda c: c.value_counts().index[0])
    df["ctry"] = df["applicant"].map(main_country)

    df = df.drop_duplicates(["docdb_family_id", "applicant"])
    # fractional count: a family with k applicants gives 1/k to each, so firm shares sum to the sector
    df["share"] = 1 / df.groupby("docdb_family_id")["applicant"].transform("size")
    return df[["docdb_family_id", "applicant", "psn_id", "type", "ctry", "is_client", "share"]]


def forward_citations_within(families, citations, window, last_complete):
    """Citations received from families filed at most `window` years after the cited one.

    NaN when the window is not over for the family: the citing families of year + window must be
    published, so year + window <= the last complete year. A young family has not been cited less,
    it has had less time.
    """
    pairs = citations.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    lag = pairs["citing_year"] - pairs["year"]
    counts = pairs[(lag >= 0) & (lag <= window)].groupby("docdb_family_id").size()
    counted = families["docdb_family_id"].map(counts).fillna(0)
    return counted.where(families["year"] + window <= last_complete)


def citation_diversity(pairs, other_col):
    """1 - sum of squared shares of the CPC subclasses on the other side of a family's citations
    (Trajtenberg, Henderson & Jaffe, 1997): of the families it cites = originality, of the families
    citing it = generality. Each family on the other side weighs 1, split over its subclasses.
    """
    weight = 1 / pairs.groupby(["docdb_family_id", other_col])["subclass"].transform("size")
    shares = pairs.assign(weight=weight).groupby(["docdb_family_id", "subclass"])["weight"].sum()
    return shares.groupby(level="docdb_family_id").agg(diversity)


def clean_families(raw, sector_rows, citations, cfg):
    years = cfg["years"]
    df = raw[raw["year"].between(years["min"], years["max"])].copy()
    df["truncated"] = df["year"] > years["last_complete"]

    validate = importlib.import_module("01b_validate_query")     # one route and segment per family
    df = df.merge(validate.family_routes(sector_rows), on="docdb_family_id", how="left")

    window = cfg["citation_window"]
    df[f"fwd_cites_{window}y"] = forward_citations_within(df, citations, window, years["last_complete"])
    return df


def clean_cpc(raw, families):
    df = raw[raw["docdb_family_id"].isin(families["docdb_family_id"])].copy()
    df["subclass"] = df["cpc"].str[:4]
    df["main_group"] = df["cpc"].str.split("/").str[0]
    return df


def check_names(cfg):
    """How well names are harmonised: scored on the course gold standard, and the variants left among
    the largest applicants, for a person to read before extending `applicant_groups`."""
    gold_path = ROOT / cfg["name_gold_standard"]
    if gold_path.exists():
        gold = pd.read_csv(gold_path).rename(columns={"comp": "name", "Group": "group"})
        as_firms = pd.Series("firm", index=gold.index)
        ours = owner_group(gold["name"].map(clean_name), as_firms, cfg["applicant_groups"], cfg["applicant_aliases"])
        scores = pd.DataFrame({"PATSTAT names as they are": pairwise_scores(gold["group"], gold["name"]),
                               "our cleaning and groups": pairwise_scores(gold["group"], ours)}).T
        print(f"Gold standard: {len(gold):,} names of {gold['group'].nunique():,} organisations")
        print(scores.round(3).to_string())
        scores.to_csv(ROOT / "validation" / "name_harmonisation.csv")
    else:
        print(f"No gold standard at {gold_path}: clone the course repo next to this one to score the names")

    env = cfg["env"].lower()
    path = DATA_DIR / "processed" / f"applicants_{env}.parquet"
    if not path.exists():
        return
    families = pd.read_parquet(path).groupby("applicant")["docdb_family_id"].nunique()
    top = families.sort_values(ascending=False).head(50)
    first_word = lambda name: name.split()[0] if name.split() else ""
    by_word = families.groupby(families.index.map(first_word))
    rows = []
    for name, n in top.items():
        word = first_word(name)
        if len(word) < 4:              # "THE", "LG": too short to tell a variant from a stranger
            continue
        others = by_word.get_group(word).drop(name, errors="ignore")
        rows += [{"applicant": name, "families": n, "variant": v, "variant_families": m} for v, m in others.items()]
    variants = pd.DataFrame(rows)
    out = ROOT / "validation" / "name_variants.csv"
    variants.to_csv(out, index=False)
    print(f"\n{len(variants)} possible variants of the top 50 applicants (same first word) -> {out}")
    if len(variants):
        print(variants.head(40).to_string(index=False))


def main():
    cfg = load_config()
    if sys.argv[1:] == ["names"]:
        check_names(cfg)
        return
    env = cfg["env"].lower()
    raw = {name: pd.read_parquet(DATA_DIR / "raw" / f"{name}_{env}.parquet")
           for name in ("sector_rows", "families", "applicants", "cpc", "forward_citations")}

    families = clean_families(raw["families"], raw["sector_rows"], raw["forward_citations"], cfg)
    for name, other, column in (("cited_cpc", "cited_docdb_family_id", "originality"),
                                ("citing_cpc", "citing_family_id", "generality")):
        path = DATA_DIR / "raw" / f"{name}_{env}.parquet"
        if path.exists():      # extracted since 9 Nov 2026: rerun `01_extract.py tables` if missing
            families[column] = families["docdb_family_id"].map(citation_diversity(pd.read_parquet(path), other))
    keep = raw["families"]["docdb_family_id"].isin(families["docdb_family_id"])
    print(f"families: {len(families):,} in {cfg['years']['min']}-{cfg['years']['max']} "
          f"({(~keep).sum():,} outside the window dropped), {families['truncated'].sum():,} in truncated years")

    in_window = lambda df: df[df["docdb_family_id"].isin(families["docdb_family_id"])]
    segments = in_window(raw["sector_rows"])[["docdb_family_id", "segment", "route"]].drop_duplicates()
    applicants = clean_applicants(in_window(raw["applicants"]), cfg)
    cpc = clean_cpc(raw["cpc"], families)

    no_applicant = ~families["docdb_family_id"].isin(applicants["docdb_family_id"])
    print(f"applicants: {applicants['applicant'].nunique():,} after harmonisation "
          f"(from {raw['applicants']['psn_id'].nunique():,} PATSTAT names); "
          f"{no_applicant.sum():,} families without a known applicant")
    client = applicants.loc[applicants["is_client"], "docdb_family_id"].nunique()
    print(f"client: {cfg['client']} on {client:,} families")

    out = DATA_DIR / "processed"
    for name, table in (("families", families), ("segments", segments),
                        ("applicants", applicants), ("cpc", cpc)):
        table.to_parquet(out / f"{name}_{env}.parquet")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
