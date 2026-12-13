"""Clean the raw extracts into analysis-ready tables (data/processed/, run after 01_extract.py).

- Unit of analysis: the DOCDB family, so each invention is counted once.
- Time: earliest priority year; families outside config `years` are dropped, the last
  `years.truncated` years are flagged as incomplete (18-month publication lag), not read as a decline.
- Applicants: PATSTAT standardised names (PSN), cleaned as in tutorial 11, then grouped by owner
  with our own rules for subsidiaries (config `applicant_groups`).

    python src/02_clean.py         # the tables below
    python src/02_clean.py names   # checks of the name harmonisation (runs where the raw data is)

Output, one parquet each:
  families     one row per family: year, flags, route and main segment, grant, offices, office of
               first filing, citations (self-citations apart, with the citing_applicants table),
               originality and generality
  segments     one row per (family, segment) the family belongs to
  applicants   one row per (family, applicant): name, group, type, country and its source, fractional share
  cpc          one row per (family, CPC symbol), with subclass and main group; IPC symbols for the
               families with no CPC code (scheme = ipc)
"""

import importlib
import re
import sys
import unicodedata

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
    "JOHNSON AND JOHNSON" are one name. Accents are dropped, not the letters that carry them, so
    "SOCIÉTÉ DES PRODUITS NESTLÉ" becomes SOCIETE DES PRODUITS NESTLE, not "SOCI T DES PRODUITS NESTL".

    A country code in brackets is dropped: PATSTAT writes some Chinese names as "万华化学集团股份有限公司（CN）",
    whose only Latin letters are the code, so fifteen unrelated applicants (Wanhua Chemical, Peking
    University...) all cleaned to "CN" and were merged. A single letter left is dropped too
    ("詹姆斯·J·麦考奈里" gave "J"): such names clean to nothing and keep their PATSTAT form.
    """
    if pd.isna(name):
        return ""
    name = "".join(c for c in unicodedata.normalize("NFKD", str(name)) if not unicodedata.combining(c))
    name = name.upper().replace(".", "").replace("&", " AND ")
    name = re.sub(r"\(\s*[A-Z]{2}\s*\)", " ", name)           # (CN), （CN） after NFKD
    words = re.sub(r"[^A-Z0-9 ]", " ", name).split()
    while words and words[-1] in LEGAL_FORMS:
        words.pop()
    while words and words[0] in LEGAL_FORMS:
        words.pop(0)
    out = " ".join(words)
    return "" if len(out) == 1 else out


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


REGIONAL_OFFICES = {"WO", "EP", "EA", "AP", "OA", "GC"}   # PCT and regional offices: no single country


def first_office(offices):
    """The national office of each family's first filing, from one row per (family, office, first
    filing date there). No office when the first filing went to a regional office (a PCT filing says
    nothing of where the applicant is), when two national offices share the first date, or when the
    date is PATSTAT's placeholder (9999-12-31)."""
    df = offices.assign(first_filing=pd.to_datetime(offices["first_filing"], errors="coerce"))
    df = df[df["first_filing"].dt.year < 9999]          # NaT and the placeholder out
    first = df[df["first_filing"].eq(df.groupby("docdb_family_id")["first_filing"].transform("min"))]
    national = first[~first["appln_auth"].isin(REGIONAL_OFFICES)]
    # a regional filing on the first date leaves the national one alone (priority and PCT filed together)
    one = national.groupby("docdb_family_id")["appln_auth"].agg(lambda a: a.iloc[0] if a.nunique() == 1 else None)
    return one.dropna()


def split_homonyms(df, homonyms, first_offices):
    """Two organisations under one PSN name: the rows of `name` whose family was first filed at
    `office` get `new_name` and `ctry` (config `applicant_homonyms`). Needs the first offices."""
    if not homonyms or first_offices is None:
        return df
    office = df["docdb_family_id"].map(first_offices)
    for name, rule in homonyms.items():
        mask = df["name"].eq(name) & office.eq(rule["office"])
        df.loc[mask, "name"] = rule["name"]
        df.loc[mask, "ctry"] = rule["ctry"]
    return df


def clean_applicants(raw, cfg, first_offices=None):
    df = raw.copy()
    # a name in another script (Chinese, Cyrillic...) cleans to nothing: keep it as PATSTAT writes it,
    # or the PSN id, so that unrelated applicants are not merged into one blank "firm"
    df["name"] = df["psn_name"].map(clean_name)
    blank = df["name"].eq("")
    df.loc[blank, "name"] = df.loc[blank, "psn_name"].fillna("").str.strip()
    blank = df["name"].eq("")
    df.loc[blank, "name"] = "PSN " + df.loc[blank, "psn_id"].astype(str)
    df = split_homonyms(df, cfg.get("applicant_homonyms"), first_offices)
    df["type"] = df["psn_sector"].map(applicant_type)
    df["applicant"] = owner_group(df["name"], df["type"], cfg["applicant_groups"], cfg["applicant_aliases"])
    df["is_client"] = df["applicant"].eq(cfg["client"])

    # one country per applicant: the most frequent known one (tutorial 11)
    known = df[df["ctry"].fillna("").str.len() == 2].drop_duplicates(["docdb_family_id", "applicant", "ctry"])
    main_country = known.groupby("applicant")["ctry"].agg(lambda c: c.value_counts().index[0])
    df["ctry"] = df["applicant"].map(main_country)
    df["ctry_source"] = df["ctry"].notna().map({True: "applicant", False: None})

    df = df.drop_duplicates(["docdb_family_id", "applicant"])
    if first_offices is not None:
        # no country anywhere for this applicant (many Chinese ones): the office where its families were
        # first filed, the most frequent one, ties broken by name. One country per applicant, as above
        office = df["docdb_family_id"].map(first_offices)
        counts = office.groupby(df["applicant"]).value_counts()
        guess = counts.sort_index().groupby(level=0).idxmax().str[1] if len(counts) else pd.Series(dtype=object)
        fill = df["ctry"].isna() & df["applicant"].isin(guess.index)
        df.loc[fill, "ctry"] = df.loc[fill, "applicant"].map(guess)
        df.loc[fill, "ctry_source"] = "first_office"
    # fractional count: a family with k applicants gives 1/k to each, so firm shares sum to the sector
    df["share"] = 1 / df.groupby("docdb_family_id")["applicant"].transform("size")
    return df[["docdb_family_id", "applicant", "psn_id", "type", "ctry", "ctry_source", "is_client", "share"]]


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


def self_citations(citations, applicants, citing_raw, cfg):
    """Forward citations from the citations table, split into self and other citations.

    A citation is a self-citation when the citing family and the cited one share an owner after the
    same harmonisation as our applicants (clean_name, then applicant_groups and aliases): Ethicon
    citing J&J counts as J&J citing itself. Individuals are left out on both sides, as a person named
    as applicant is usually the inventor. Returns, per cited family: fwd_cites_table (distinct citing
    families in the table; close to PATSTAT's nb_citing_docdb_fam), self_cites and fwd_cites_noself.
    """
    c = citing_raw.copy()
    c["name"] = c["psn_name"].map(clean_name)
    c.loc[c["name"].eq(""), "name"] = "PSN " + c["psn_id"].astype(str)
    c["type"] = c["psn_sector"].map(applicant_type)
    c["applicant"] = owner_group(c["name"], c["type"], cfg["applicant_groups"], cfg.get("applicant_aliases"))
    citing = c.loc[c["type"].ne("individual"), ["citing_family_id", "applicant"]].drop_duplicates()
    cited = applicants.loc[applicants["type"].ne("individual"), ["docdb_family_id", "applicant"]].drop_duplicates()

    pairs = citations[["docdb_family_id", "citing_family_id"]].drop_duplicates()
    pairs = pairs[pairs["docdb_family_id"] != pairs["citing_family_id"]]
    common = pairs.merge(cited, on="docdb_family_id").merge(citing, on=["citing_family_id", "applicant"])
    is_self = common[["docdb_family_id", "citing_family_id"]].drop_duplicates()
    total = pairs.groupby("docdb_family_id").size()
    own = is_self.groupby("docdb_family_id").size()
    out = pd.DataFrame({"fwd_cites_table": total}).join(own.rename("self_cites")).fillna(0).astype(int)
    out["fwd_cites_noself"] = out["fwd_cites_table"] - out["self_cites"]
    return out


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


def clean_cpc(raw, families, ipc=None):
    """One row per (family, symbol). A family with no CPC code at all (the ipc route) takes its IPC
    symbols instead, marked `scheme` = ipc: at subclass and main-group level the two schemes share
    their codes, so it still counts in the technology breakdowns."""
    df = raw[raw["docdb_family_id"].isin(families["docdb_family_id"])].assign(scheme="cpc")
    if ipc is not None:
        without = families.loc[~families["docdb_family_id"].isin(df["docdb_family_id"]), "docdb_family_id"]
        extra = ipc[ipc["docdb_family_id"].isin(without)].rename(columns={"ipc": "cpc"}).assign(scheme="ipc")
        df = pd.concat([df, extra], ignore_index=True)
    df["subclass"] = df["cpc"].str[:4]
    df["main_group"] = df["cpc"].str.split("/").str[0]
    return df


def metal_only(cpc, rule):
    """Families classified as metals or alloys and never as a polymer: resorbable magnesium, zinc and
    iron implants. The labelling guide counts degradable metals as not bioplastics (decided 8 Nov 2026),
    so they are false positives of the query. `rule`: CPC symbol prefixes `metal` and `polymer`
    (config `exclude_metals`); a family with any metal prefix and no polymer prefix is returned."""
    if not rule:
        return pd.Index([])
    symbols = cpc[["docdb_family_id", "cpc"]].dropna()
    has = lambda prefixes: set(symbols.loc[symbols["cpc"].str.startswith(tuple(prefixes)), "docdb_family_id"])
    return pd.Index(sorted(has(rule["metal"]) - has(rule["polymer"])))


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
    optional = {name: DATA_DIR / "raw" / f"{name}_{env}.parquet" for name in ("offices", "ipc")}
    optional = {name: pd.read_parquet(p) for name, p in optional.items() if p.exists()}  # since 16 Nov 2026
    if len(optional) < 2:
        print("no raw offices or ipc table: rerun `01_extract.py tables` for the country and IPC fallbacks")
    first_offices = first_office(optional["offices"]) if "offices" in optional else None
    if first_offices is not None:
        families["first_office"] = families["docdb_family_id"].map(first_offices)
    keep = raw["families"]["docdb_family_id"].isin(families["docdb_family_id"])
    print(f"families: {len(families):,} in {cfg['years']['min']}-{cfg['years']['max']} "
          f"({(~keep).sum():,} outside the window dropped), {families['truncated'].sum():,} in truncated years")

    in_window = lambda df: df[df["docdb_family_id"].isin(families["docdb_family_id"])]
    segments = in_window(raw["sector_rows"])[["docdb_family_id", "segment", "route"]].drop_duplicates()
    applicants = clean_applicants(in_window(raw["applicants"]), cfg, first_offices)
    cpc = clean_cpc(raw["cpc"], families, optional.get("ipc"))
    metals = metal_only(cpc, cfg.get("exclude_metals"))
    if len(metals):
        families = families[~families["docdb_family_id"].isin(metals)]
        segments, applicants, cpc = (in_window(t) for t in (segments, applicants, cpc))
        print(f"metals: {len(metals):,} families classified as metal alloys and never as a polymer dropped "
              f"(degradable metals are not bioplastics); {len(families):,} families left")

    no_applicant = ~families["docdb_family_id"].isin(applicants["docdb_family_id"])
    print(f"applicants: {applicants['applicant'].nunique():,} after harmonisation "
          f"(from {raw['applicants']['psn_id'].nunique():,} PATSTAT names); "
          f"{no_applicant.sum():,} families without a known applicant")
    filled = applicants["ctry_source"].eq("first_office")
    print(f"countries: {applicants.loc[filled, 'applicant'].nunique():,} applicants without one take the office "
          f"of first filing; {applicants['ctry'].isna().mean():.1%} of applicant rows still have none")
    by_ipc = cpc.loc[cpc["scheme"].eq("ipc"), "docdb_family_id"].nunique()
    print(f"classes: {by_ipc:,} families without CPC codes take their IPC codes")
    client = applicants.loc[applicants["is_client"], "docdb_family_id"].nunique()
    print(f"client: {cfg['client']} on {client:,} families")
    citing_path = DATA_DIR / "raw" / f"citing_applicants_{env}.parquet"
    if citing_path.exists():   # since 2 Dec 2026: `01_extract.py tables citing_applicants`
        split = self_citations(raw["forward_citations"], applicants, pd.read_parquet(citing_path), cfg)
        for col in split.columns:
            families[col] = families["docdb_family_id"].map(split[col]).fillna(0).astype(int)
        print(f"self-citations: {families['self_cites'].sum():,} of {families['fwd_cites_table'].sum():,} "
              f"forward citations ({families['self_cites'].sum() / max(families['fwd_cites_table'].sum(), 1):.1%})")
    else:
        print("no raw citing_applicants table: `01_extract.py tables citing_applicants` for the self-citation check")

    out = DATA_DIR / "processed"
    for name, table in (("families", families), ("segments", segments),
                        ("applicants", applicants), ("cpc", cpc)):
        table.to_parquet(out / f"{name}_{env}.parquet")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
