"""Step 0 · Validate the sector query (run on TIP after 01_extract.py).

Precision: a random sample of families, stratified by route, labelled by hand.
Recall:    the share of the families of known pure players that the query catches.
Codes:     how often the text of a core code's families backs the code up.
Terms:     how many new families each candidate keyword would add, with examples.
Labelling: a shared sheet that says who labels what, then agreement between labellers.

    python src/01b_validate_query.py sample     # writes validation/sample_to_label.csv
    python src/01b_validate_query.py recall     # writes validation/known_players_missed.csv
    python src/01b_validate_query.py evaluate   # reads validation/sample_labelled.csv and EXTRA_LABELS
    python src/01b_validate_query.py codes      # writes validation/code_support.csv
    python src/01b_validate_query.py terms      # writes validation/candidate_terms.csv
    python src/01b_validate_query.py names      # PATSTAT spellings of the candidate players, caught or not
    python src/01b_validate_query.py plasticizers   # families in only because "...plastic" matched "...plasticizer"
    python src/01b_validate_query.py spot       # writes validation/spot_check.csv: families to label by hand
    python src/01b_validate_query.py ipc        # families our codes would catch in IPC but that have no CPC at all
    python src/01b_validate_query.py split      # writes validation/labelling_sheet.csv (local)
    python src/01b_validate_query.py agree      # labelling_sheet.csv -> sample_labelled.csv (local)
"""

import importlib
import re
import sys
from itertools import combinations

import pandas as pd

from config import DATA_DIR, ROOT, ensure_dirs, load_config, patstat_session
from indicators import cohen_kappa, route_precision

VALIDATION_DIR = ROOT / "validation"
# hand labels of a single route, added to the stratified sample: the ipc route of v6 came after it
EXTRA_LABELS = ["ipc_spot_check_labelled.csv"]


def load_sector_rows(cfg):
    return pd.read_parquet(DATA_DIR / "raw" / f"sector_rows_{cfg['env'].lower()}.parquet")


def family_routes(rows):
    """One row per family; a family caught by several routes is assigned to the most reliable one."""
    order = {"core": 0, "broad": 1, "keyword": 2, "ipc": 3}
    # ties broken by name, so a family's route and segment do not depend on the order the database
    # returned the rows ("unspecified" sorts after the material segments)
    rows = rows.assign(rank=rows["route"].map(order)).sort_values(["rank", "segment", "docdb_family_id"], kind="stable")
    return rows.drop_duplicates("docdb_family_id")[["docdb_family_id", "route", "segment"]]


def stratified_sample(families, n, seed):
    """Equal share of the sample per route, so the risky routes (broad, keyword) are measured too."""
    per_route = max(1, n // families["route"].nunique())
    # sorted first: the database returns rows in no fixed order, and the seed only repeats a sample
    # if the input order is the same
    shuffled = families.sort_values("docdb_family_id").sample(frac=1, random_state=seed)
    return shuffled.groupby("route").head(per_route).reset_index(drop=True)


def in_window(families, raw_families, years):
    """The families the analysis uses: patents of invention (the `families` table keeps only those)
    with a priority year inside the window."""
    kept = raw_families.loc[raw_families["year"].between(years["min"], years["max"]), "docdb_family_id"]
    return families[families["docdb_family_id"].isin(kept)]


def best_text(texts, text_col, lang_col):
    """One text per family: English first, then the longest, so a blank or short member is not chosen."""
    rows = texts.dropna(subset=[text_col])
    rows = rows[rows[text_col].str.strip().ne("")]
    rows = rows.assign(is_en=rows[lang_col].eq("en"), length=rows[text_col].str.len())
    rows = rows.sort_values(["is_en", "length", text_col], ascending=[False, False, True], kind="stable")
    return rows.drop_duplicates("docdb_family_id").set_index("docdb_family_id")[text_col]


def player_of(names, patterns):
    """The benchmark pattern (SQL LIKE, e.g. NOVAMONT%) each applicant name matched first."""
    regexes = {p: "^" + re.escape(p).replace("%", ".*").replace("_", ".") + "$" for p in patterns}
    out = pd.Series(pd.NA, index=names.index, dtype="object")
    for pattern, regex in regexes.items():
        out = out.where(out.notna() | ~names.str.match(regex), pattern)
    return out


def plasticizer_only(texts, rows, keywords):
    """Keyword families that are in the sector only because a keyword such as "biodegradable plastic"
    or "bioplastic" matched inside "plasticizer" ("biodegradable plasticizer", "bioplasticiser").

    texts: one title and abstract per family; rows: the sector rows (family, segment, route).
    Families that also enter by a CPC code (core or broad) are left out: the code keeps them in.
    Returns those families with the keywords that matched only inside "plasticizer".
    """
    by_code = rows.loc[rows["route"].ne("keyword"), "docdb_family_id"]
    kw = texts[~texts["docdb_family_id"].isin(by_code)]
    text = (kw["appln_title"].fillna("") + " " + kw["appln_abstract"].fillna("")).str.lower()
    masked = text.str.replace(r"plastici[sz]", "\u00a7", regex=True)     # "plasticizer" can no longer match "plastic"
    terms = [t.lower() for t in keywords]
    before = text.map(lambda s: {t for t in terms if t in s})
    after = masked.map(lambda s: {t for t in terms if t in s})
    lost = [b - a for b, a in zip(before, after)]
    out = kw.assign(lost=[", ".join(sorted(l)) for l in lost], left=[len(a) for a in after])
    return out[out["lost"].ne("") & out["left"].eq(0)]


def spot_sample(texts, rows, cpc, analysed_ids, code, keywords, new_keywords, n, seed):
    """Two groups of families to label, drawn among the families the analysis uses:
    `code`: families carrying the CPC code; `new keywords`: keyword-only families that the keywords
    added in v4 let in (their text has a new keyword and none of the older ones).
    Only families with an English abstract, so the labeller reads the text the query read.
    """
    texts = texts[texts["docdb_family_id"].isin(analysed_ids) & texts["appln_abstract"].notna()]
    texts = texts.sort_values("docdb_family_id")
    with_code = cpc.loc[cpc["cpc"].str.replace(" ", "").str.startswith(code.replace(" ", "")), "docdb_family_id"]
    by_code = rows.loc[rows["route"].ne("keyword"), "docdb_family_id"]
    lower = (texts["appln_title"].fillna("") + " " + texts["appln_abstract"].fillna("")).str.lower()
    old = [k.lower() for k in keywords if k not in new_keywords]
    new = [k.lower() for k in new_keywords]
    is_new = lower.map(lambda s: any(k in s for k in new) and not any(k in s for k in old))
    groups = {
        code: texts[texts["docdb_family_id"].isin(with_code)],
        "new keywords": texts[is_new & ~texts["docdb_family_id"].isin(by_code)],
    }
    picked = [g.sample(n=min(n, len(g)), random_state=seed).assign(group=name) for name, g in groups.items()]
    sample = pd.concat(picked).sample(frac=1, random_state=seed).reset_index(drop=True)
    return sample[["docdb_family_id", "group", "appln_title", "appln_abstract"]], {k: len(g) for k, g in groups.items()}


def code_routes(cfg):
    """Every core and broad CPC code of the sector, with its segment and route."""
    return {code: (segment, route) for segment, routes in cfg["segments"].items()
            for route in ("core", "broad") for code in routes.get(route, [])}


def codes_of(symbols, codes):
    """For each blank-free classification symbol, the sector codes it starts with ("" if none)."""
    plain = {c: c.replace(" ", "") for c in codes}
    return symbols.map(lambda s: ",".join(c for c, p in plain.items() if s.startswith(p)))


def ipc_candidates(ipc_rows, has_cpc, sector_ids, texts, cfg):
    """One row per family that one of our codes catches in IPC and that has no CPC code at all.

    ipc_rows: family, blank-free IPC symbol, filing office; has_cpc: families with any CPC code;
    texts: English title and abstract of some of these families.
    `would_enter` applies our own rules: a core code enters alone, a broad code needs a sector or
    context word (plus the segment's own context words) in the English title or abstract.
    """
    routes = code_routes(cfg)
    rows = ipc_rows[~ipc_rows["docdb_family_id"].isin(has_cpc)].copy()
    rows["codes"] = codes_of(rows["ipc"], list(routes))
    rows = rows[rows["codes"].ne("")]
    fam = rows.groupby("docdb_family_id").agg(
        codes=("codes", lambda c: ",".join(sorted(set(",".join(c).split(","))))),
        offices=("appln_auth", lambda a: ",".join(sorted(set(a)))),
    ).reset_index()
    first_code = fam["codes"].str.split(",")
    fam["route"] = first_code.map(lambda cs: "core" if any(routes[c][1] == "core" for c in cs) else "broad")
    fam["in_sector"] = fam["docdb_family_id"].isin(sector_ids)
    fam = fam.merge(texts, on="docdb_family_id", how="left")
    text = (fam["appln_title"].fillna("") + " " + fam["appln_abstract"].fillna("")).str.lower()
    fam["has_text"] = fam["appln_abstract"].notna()

    def context_words(cs):
        extra = [w for c in cs for w in cfg["segments"][routes[c][0]].get("broad_context", [])]
        return [w.lower() for w in cfg["keywords"] + cfg["context_keywords"] + extra]

    fam["context"] = [any(w in t for w in context_words(cs)) for t, cs in zip(text, first_code)]
    fam["would_enter"] = ~fam["in_sector"] & (fam["route"].eq("core") | (fam["has_text"] & fam["context"]))
    return fam


def recall_table(known):
    """Recall per player, overall, and without each player in turn.

    known: one row per family, with "player" and "caught" (bool). A benchmark player whose portfolio
    is not all bioplastics pulls recall down for reasons that are not the query's: leaving each one
    out in turn shows how much the overall figure rests on a single company.
    """
    table = known.groupby("player")["caught"].agg(caught="sum", families="size")
    table["recall"] = table["caught"] / table["families"]
    total_caught, total = table["caught"].sum(), table["families"].sum()
    table["recall_without"] = (total_caught - table["caught"]) / (total - table["families"])
    table.loc["all"] = [total_caught, total, total_caught / total, float("nan")]
    return table


def family_texts(patstat, db, family_ids):
    """One title and abstract per family, preferring English ones."""
    from epo.tipdata.patstat.database.models import TLS201_APPLN, TLS202_APPLN_TITLE, TLS203_APPLN_ABSTR

    q = (
        db.query(
            TLS201_APPLN.docdb_family_id,
            TLS202_APPLN_TITLE.appln_title,
            TLS202_APPLN_TITLE.appln_title_lg,
            TLS203_APPLN_ABSTR.appln_abstract,
            TLS203_APPLN_ABSTR.appln_abstract_lg,
        )
        .outerjoin(TLS202_APPLN_TITLE, TLS201_APPLN.appln_id == TLS202_APPLN_TITLE.appln_id)
        .outerjoin(TLS203_APPLN_ABSTR, TLS201_APPLN.appln_id == TLS203_APPLN_ABSTR.appln_id)
        .filter(TLS201_APPLN.docdb_family_id.in_([int(f) for f in family_ids]))
    )
    texts = patstat.df(q)
    # title and abstract chosen apart: the English title of one application often comes with no
    # abstract, while another application of the family has the English abstract
    ids = pd.DataFrame({"docdb_family_id": texts["docdb_family_id"].unique()})
    return ids.assign(
        appln_title=ids["docdb_family_id"].map(best_text(texts, "appln_title", "appln_title_lg")),
        appln_abstract=ids["docdb_family_id"].map(best_text(texts, "appln_abstract", "appln_abstract_lg")),
    )


def make_sample(cfg):
    families = family_routes(load_sector_rows(cfg))
    sample = stratified_sample(families, cfg["validation"]["sample_size"], cfg["validation"]["seed"])
    with patstat_session(cfg) as (patstat, db):
        sample = sample.merge(family_texts(patstat, db, sample["docdb_family_id"]), how="left")
    sample = sample.assign(is_bioplastic="", labeller="", note="")
    out = VALIDATION_DIR / "sample_to_label.csv"
    sample.to_csv(out, index=False)
    print(f"{len(sample)} families to label -> {out}")
    print("Fill is_bioplastic with 1/0, save as validation/sample_labelled.csv")


def player_families(db, cfg, patterns):
    """Families of applicants whose name matches one of the LIKE patterns, in the time window."""
    from sqlalchemy import or_
    from epo.tipdata.patstat.database.models import TLS201_APPLN, TLS206_PERSON, TLS207_PERS_APPLN

    return (
        db.query(TLS201_APPLN.docdb_family_id, TLS206_PERSON.psn_name)
        .join(TLS207_PERS_APPLN, TLS201_APPLN.appln_id == TLS207_PERS_APPLN.appln_id)
        .join(TLS206_PERSON, TLS207_PERS_APPLN.person_id == TLS206_PERSON.person_id)
        .filter(TLS207_PERS_APPLN.applt_seq_nr > 0)
        .filter(TLS201_APPLN.earliest_filing_year.between(cfg["years"]["min"], cfg["years"]["max"]))
        .filter(or_(*(TLS206_PERSON.psn_name.like(p) for p in patterns)))
        .distinct()
    )


def candidate_names(cfg):
    """How the candidate players are spelled in PATSTAT, how many families each name has, and how many
    the query catches: read before adding a pattern to known_players (a pattern can catch strangers)."""
    patterns = cfg["validation"].get("candidate_players", [])
    if not patterns:
        sys.exit("No validation.candidate_players in config/sector.yaml")
    sector = load_sector_rows(cfg)["docdb_family_id"]
    with patstat_session(cfg) as (patstat, db):
        found = patstat.df(player_families(db, cfg, patterns))
    found["caught"] = found["docdb_family_id"].isin(sector)
    found["player"] = player_of(found["psn_name"], patterns)
    names = found.groupby(["player", "psn_name"])["caught"].agg(caught="sum", families="size")
    print(names.to_string())
    print()
    print(recall_table(found.drop_duplicates("docdb_family_id")).round(3).to_string())


def plasticizers(cfg):
    path = DATA_DIR / "raw" / f"text_{cfg['env'].lower()}.parquet"
    if not path.exists():
        sys.exit("Run `python src/01_extract.py text` first: it downloads the English titles and abstracts")
    texts, rows = pd.read_parquet(path), load_sector_rows(cfg)
    found = plasticizer_only(texts, rows, cfg["keywords"])
    keyword_only = rows.groupby("docdb_family_id")["route"].agg(set).map(lambda r: r == {"keyword"})
    covered = texts["docdb_family_id"].isin(keyword_only[keyword_only].index).sum()
    print(f"Keyword-only families with an English abstract: {covered:,} of {keyword_only.sum():,}")
    print(f"In the sector only through a plasticizer: {len(found):,}")
    print(found["lost"].value_counts().to_string())
    print()
    print(found[["docdb_family_id", "appln_title"]].head(20).to_string(index=False, max_colwidth=100))
    out = VALIDATION_DIR / "plasticizer_only.csv"
    found.to_csv(out, index=False)
    print(f"-> {out}")


def spot(cfg):
    env = cfg["env"].lower()
    path = DATA_DIR / "raw" / f"text_{env}.parquet"
    if not path.exists():
        sys.exit("Run `python src/01_extract.py text` first")
    rows = load_sector_rows(cfg)
    raw = pd.read_parquet(DATA_DIR / "raw" / f"families_{env}.parquet")
    analysed = in_window(family_routes(rows), raw, cfg["years"])["docdb_family_id"]
    spec = cfg["validation"]["spot_check"]
    sample, sizes = spot_sample(
        pd.read_parquet(path), rows, pd.read_parquet(DATA_DIR / "raw" / f"cpc_{env}.parquet"), analysed,
        spec["code"], cfg["keywords"], spec["new_keywords"], spec["per_group"], cfg["validation"]["seed"],
    )
    print("Families to draw from (in the analysis, with an English abstract):", sizes)
    print(sample["group"].value_counts().to_string())
    out = VALIDATION_DIR / "spot_check.csv"
    sample.to_csv(out, index=False)
    print(f"-> {out}")


def ipc_queries(db, cfg, models):
    """Per sector code: families with it in CPC and in IPC; and the IPC rows of all our codes.

    Both in the analysis window and patents of invention, so the two counts compare like for like.
    """
    from sqlalchemy import func, literal

    extract = importlib.import_module("01_extract")
    A, C, I = models.TLS201_APPLN, models.TLS224_APPLN_CPC, models.TLS209_APPLN_IPC
    window = (A.earliest_filing_year.between(cfg["years"]["min"], cfg["years"]["max"]),
              A.ipr_type == cfg["ipr_type"], A.appln_id < extract.FIRST_DUMMY_APPLN)
    counts = []
    for code in code_routes(cfg):
        for scheme, table, column in (("cpc", C, C.cpc_class_symbol), ("ipc", I, I.ipc_class_symbol)):
            counts.append(
                db.query(literal(code).label("code"), literal(scheme).label("scheme"),
                         func.count(func.distinct(A.docdb_family_id)).label("families"))
                .join(table, A.appln_id == table.appln_id)
                .filter(extract.symbol_prefix_condition(column, [code]), *window)
            )
    rows = (
        db.query(A.docdb_family_id, func.replace(I.ipc_class_symbol, " ", "").label("ipc"), A.appln_auth)
        .join(I, A.appln_id == I.appln_id)
        .filter(extract.symbol_prefix_condition(I.ipc_class_symbol, list(code_routes(cfg))), *window)
        .distinct()
    )
    return counts, rows


def ipc_check(cfg, chunk=5000, examples=15):
    models = importlib.import_module("epo.tipdata.patstat.database.models")
    if not hasattr(models, "TLS209_APPLN_IPC"):
        sys.exit("No TLS209_APPLN_IPC in the PATSTAT models; tables there: "
                 + ", ".join(n for n in dir(models) if n.startswith("TLS2")))
    extract = importlib.import_module("01_extract")
    sector = load_sector_rows(cfg)["docdb_family_id"].unique()
    routes = code_routes(cfg)
    with patstat_session(cfg) as (patstat, db):
        counts, rows = ipc_queries(db, cfg, models)
        by_code = patstat.df(counts[0].union_all(*counts[1:]))
        ipc_rows = patstat.df(rows)
        ids = sorted(ipc_rows["docdb_family_id"].unique().tolist())
        C, A = models.TLS224_APPLN_CPC, models.TLS201_APPLN
        has_cpc = pd.concat([
            patstat.df(db.query(A.docdb_family_id).join(C, A.appln_id == C.appln_id)
                       .filter(A.docdb_family_id.in_(ids[i:i + chunk])).distinct())
            for i in range(0, len(ids), chunk)
        ])["docdb_family_id"]
        no_cpc = sorted(set(ids) - set(has_cpc) - set(sector))
        texts = pd.concat([patstat.df(extract.text_query(db, no_cpc[i:i + chunk], cfg))
                           for i in range(0, len(no_cpc), chunk)] or [pd.DataFrame(
                           columns=["docdb_family_id", "appln_title", "appln_abstract"])])
        texts = texts.drop_duplicates("docdb_family_id")

    table = by_code.pivot(index="code", columns="scheme", values="families").fillna(0).astype(int)
    table["route"] = table.index.map(lambda c: routes[c][1])
    table["ipc_per_cpc"] = (table["ipc"] / table["cpc"].where(table["cpc"] > 0)).round(2)
    table = table[["route", "cpc", "ipc", "ipc_per_cpc"]].sort_values("ipc_per_cpc", ascending=False)
    print(f"Families per code, {cfg['years']['min']}-{cfg['years']['max']}, patents of invention "
          "(ipc 0: a CPC-only code, such as Y02W or the 2000 series)")
    print(table.to_string())
    table.to_csv(VALIDATION_DIR / "ipc_by_code.csv")

    fam = ipc_candidates(ipc_rows, has_cpc, sector, texts, cfg)
    print(f"\nFamilies one of our codes catches in IPC: {len(ids):,}; with no CPC code at all: {len(fam):,}")
    print(f"  already in the sector (by keyword): {int(fam['in_sector'].sum()):,}")
    out = fam[~fam["in_sector"]]
    print(f"  not in the sector: {len(out):,}, of which with an English abstract {int(out['has_text'].sum()):,}")
    enter = out[out["would_enter"]]
    print(f"  would enter under our rules: {len(enter):,} "
          f"(core code {int(enter['route'].eq('core').sum()):,}, broad code with a context word "
          f"{int(enter['route'].eq('broad').sum()):,}), {len(enter) / len(sector):.1%} of the sector")
    offices = enter["offices"].str.split(",").explode().value_counts()
    print("  their filing offices:", offices.head(6).to_dict())
    print("  their codes:", enter["codes"].str.split(",").explode().value_counts().head(8).to_dict())
    print("\nRandom titles of the families that would enter:")
    show = enter.sample(n=min(examples, len(enter)), random_state=cfg["validation"]["seed"])
    print(show[["docdb_family_id", "codes", "appln_title"]].to_string(index=False, max_colwidth=90))
    fam.drop(columns=["appln_abstract"]).to_csv(VALIDATION_DIR / "ipc_only_families.csv", index=False)
    print(f"-> {VALIDATION_DIR / 'ipc_by_code.csv'}, {VALIDATION_DIR / 'ipc_only_families.csv'}")


def check_recall(cfg):
    from sqlalchemy import or_
    from epo.tipdata.patstat.database.models import TLS201_APPLN, TLS206_PERSON, TLS207_PERS_APPLN

    with patstat_session(cfg) as (patstat, db):
        q = (
            db.query(TLS201_APPLN.docdb_family_id, TLS206_PERSON.psn_name)
            .join(TLS207_PERS_APPLN, TLS201_APPLN.appln_id == TLS207_PERS_APPLN.appln_id)
            .join(TLS206_PERSON, TLS207_PERS_APPLN.person_id == TLS206_PERSON.person_id)
            .filter(TLS207_PERS_APPLN.applt_seq_nr > 0)
            .filter(TLS201_APPLN.earliest_filing_year.between(cfg["years"]["min"], cfg["years"]["max"]))
            .filter(or_(*(TLS206_PERSON.psn_name.like(p) for p in cfg["validation"]["known_players"])))
            .distinct()
        )
        known = patstat.df(q).drop_duplicates("docdb_family_id")
        caught = known["docdb_family_id"].isin(load_sector_rows(cfg)["docdb_family_id"])
        print(f"Recall on known players: {caught.mean():.1%} of {len(known)} families")
        print(known.assign(caught=caught).groupby("psn_name")["caught"].agg(["mean", "size"]).to_string())
        by_player = known.assign(caught=caught, player=player_of(known["psn_name"], cfg["validation"]["known_players"]))
        print("\nBy player (recall_without: overall recall if that player left the benchmark)")
        print(recall_table(by_player).round(3).to_string())

        missed = known[~caught]
        missed = missed.merge(family_texts(patstat, db, missed["docdb_family_id"]), how="left")
    out = VALIDATION_DIR / "known_players_missed.csv"
    missed.to_csv(out, index=False)
    print(f"Inspect the missed families: are they bioplastics the query should catch? -> {out}")


def code_support_queries(db, cfg):
    """One row per core code: its families, and those whose title or abstract has a sector or context keyword.

    A specific code is backed by the text of most of its families. A low share flags a code that is
    also given to other inventions, e.g. packaging machinery tagged Y02W90/10.
    """
    from sqlalchemy import case, func, literal
    from epo.tipdata.patstat.database.models import (
        TLS201_APPLN,
        TLS202_APPLN_TITLE,
        TLS203_APPLN_ABSTR,
        TLS224_APPLN_CPC,
    )

    extract = importlib.import_module("01_extract")
    family = TLS201_APPLN.docdb_family_id
    has_text = extract.keyword_condition(
        TLS202_APPLN_TITLE.appln_title,
        TLS203_APPLN_ABSTR.appln_abstract,
        cfg["keywords"] + cfg["context_keywords"],
    )
    return [
        db.query(
            literal(code).label("code"),
            func.count(func.distinct(family)).label("families"),
            func.count(func.distinct(case((has_text, family)))).label("with_text"),
        )
        .join(TLS224_APPLN_CPC, TLS201_APPLN.appln_id == TLS224_APPLN_CPC.appln_id)
        .outerjoin(TLS202_APPLN_TITLE, TLS201_APPLN.appln_id == TLS202_APPLN_TITLE.appln_id)
        .outerjoin(TLS203_APPLN_ABSTR, TLS201_APPLN.appln_id == TLS203_APPLN_ABSTR.appln_id)
        .filter(extract.symbol_prefix_condition(TLS224_APPLN_CPC.cpc_class_symbol, [code]))
        for code in cfg["cpc_core"]
    ]


def term_queries(db, terms):
    """One query per term: the families whose title or abstract contains it."""
    from sqlalchemy import literal
    from epo.tipdata.patstat.database.models import TLS201_APPLN, TLS202_APPLN_TITLE, TLS203_APPLN_ABSTR

    extract = importlib.import_module("01_extract")
    return [
        db.query(TLS201_APPLN.docdb_family_id, literal(term).label("term"))
        .outerjoin(TLS202_APPLN_TITLE, TLS201_APPLN.appln_id == TLS202_APPLN_TITLE.appln_id)
        .outerjoin(TLS203_APPLN_ABSTR, TLS201_APPLN.appln_id == TLS203_APPLN_ABSTR.appln_id)
        .filter(extract.keyword_condition(TLS202_APPLN_TITLE.appln_title, TLS203_APPLN_ABSTR.appln_abstract, [term]))
        .distinct()
        for term in terms
    ]


def code_support(cfg):
    with patstat_session(cfg) as (patstat, db):
        first, *rest = code_support_queries(db, cfg)
        table = patstat.df(first.union_all(*rest))
    table["share"] = table["with_text"] / table["families"]
    table = table.sort_values("share")
    print(table.to_string(index=False, float_format="{:.0%}".format))
    table.to_csv(VALIDATION_DIR / "code_support.csv", index=False)


def term_gain(cfg, per_term=8):
    terms = cfg["validation"]["candidate_keywords"]
    sector = load_sector_rows(cfg)["docdb_family_id"]
    with patstat_session(cfg) as (patstat, db):
        first, *rest = term_queries(db, terms)
        found = patstat.df(first.union_all(*rest)).drop_duplicates()
        found["new"] = ~found["docdb_family_id"].isin(sector)
        examples = (
            found[found["new"]]
            .sample(frac=1, random_state=cfg["validation"]["seed"])
            .groupby("term")
            .head(per_term)
        )
        examples = examples.merge(family_texts(patstat, db, examples["docdb_family_id"].unique()), how="left")

    gain = found.groupby("term").agg(families=("docdb_family_id", "nunique"), new=("new", "sum"))
    print(gain.reindex(terms).to_string())
    print(f"All candidates together: {found.loc[found['new'], 'docdb_family_id'].nunique():,} new families\n")
    for term, group in examples.groupby("term", sort=False):
        print(f"--- {term}")
        for _, row in group.iterrows():
            print(f"  {row['docdb_family_id']} | {str(row['appln_title'])[:100]}")
    out = VALIDATION_DIR / "candidate_terms.csv"
    examples.to_csv(out, index=False)
    print(f"Examples with abstracts -> {out}")


def label_column(name):
    return "label_" + re.sub(r"[^a-z]", "", name.lower())


def labelling_sheet(sample, labellers, calibration_per_route=3, cross=4):
    """Who labels which family, with one empty label column per labeller.

    Everyone labels a few calibration families per route. Every other family goes to one owner in
    turn, and the first `cross` families of each owner also to the next labeller, so agreement can be
    measured. Route and segment are left out: labellers judge the text, blind to how it came in.
    """
    calibration = (sample.groupby("route").cumcount() < calibration_per_route).to_numpy()
    assigned, n = [], 0
    for is_calibration in calibration:
        if is_calibration:
            assigned.append("all")
            continue
        owner = n % len(labellers)
        names = [labellers[owner]]
        if n // len(labellers) < cross:
            names.append(labellers[(owner + 1) % len(labellers)])
        assigned.append(" + ".join(names))
        n += 1
    sheet = sample[["docdb_family_id", "appln_title", "appln_abstract"]].copy()
    sheet.insert(0, "labellers", assigned)
    for name in labellers:
        sheet[label_column(name)] = ""
    sheet["note"] = ""
    return sheet


def label_pairs(sheet):
    """Every pair of labels given to the same family by two labellers, pooled over all pairs."""
    columns = [c for c in sheet if c.startswith("label_")]
    pairs = [
        (row[a], row[b])
        for _, row in sheet.iterrows()
        for a, b in combinations(columns, 2)
        if pd.notna(row[a]) and pd.notna(row[b])
    ]
    return pd.DataFrame(pairs, columns=["a", "b"])


def consensus(sheet):
    """The label all labellers of a family agree on; NaN where they disagree or nobody labelled it."""
    labels = sheet[[c for c in sheet if c.startswith("label_")]]
    return labels.max(axis=1).where(labels.nunique(axis=1) == 1)


def keep_resolved(sheet, previous):
    """Labels for the families the labellers disagree on, taken from a previous sample_labelled.csv.

    A family the team decided ("team" in `decision`, or "resolved" in the note of older files) keeps that
    decision and its note, so a rerun of `agree` does not undo the discussion. A family with only an
    older label keeps it as "provisional": usable by `evaluate`, but still to be discussed.
    """
    previous = previous.set_index("docdb_family_id")
    if "decision" not in previous:
        previous["decision"] = ""
    team = previous["decision"].fillna("").eq("team") | previous["note"].fillna("").str.contains("resolved")
    ids = sheet["docdb_family_id"]
    disputed = sheet["is_bioplastic"].isna() & ids.map(previous["is_bioplastic"]).notna()
    decided = disputed & ids.map(team).fillna(False).astype(bool)
    sheet = sheet.copy()
    sheet.loc[disputed, "is_bioplastic"] = ids[disputed].map(previous["is_bioplastic"])
    sheet.loc[decided, "note"] = ids[decided].map(previous["note"])
    sheet.loc[disputed, "decision"] = "provisional"
    sheet.loc[decided, "decision"] = "team"
    return sheet


def pair_agreement(sheet):
    """Agreement and kappa for each pair of labellers who labelled the same families."""
    columns = [c for c in sheet if c.startswith("label_")]
    rows = []
    for a, b in combinations(columns, 2):
        both = sheet[[a, b]].dropna()
        if len(both):
            rows.append({"pair": f"{a[6:]} - {b[6:]}", "n": len(both),
                         "agreement": (both[a] == both[b]).mean(), "kappa": cohen_kappa(both[a], both[b])})
    return pd.DataFrame(rows)


def make_sheet(cfg):
    sample = pd.read_csv(VALIDATION_DIR / "sample_to_label.csv")
    sheet = labelling_sheet(sample, cfg["validation"]["labellers"])
    out = VALIDATION_DIR / "labelling_sheet.csv"
    sheet.to_csv(out, index=False)
    print(sheet["labellers"].value_counts().to_string())
    print(f"Fill your label_ column with 1/0 on the rows that name you or say 'all' -> {out}")


def check_agreement(cfg):
    sheet = pd.read_csv(VALIDATION_DIR / "labelling_sheet.csv")
    labellers = cfg["validation"]["labellers"]
    for name in labellers:
        mine = sheet["labellers"].eq("all") | sheet["labellers"].str.contains(name, regex=False)
        missing = mine & sheet[label_column(name)].isna()
        if missing.any():
            print(f"{name}: {missing.sum()} families still to label")

    pairs = label_pairs(sheet)
    if len(pairs):
        try:
            kappa = f"{cohen_kappa(pairs['a'], pairs['b']):.2f}"
        except NotImplementedError:
            kappa = "n/a (implement indicators.cohen_kappa)"
        print(f"{len(pairs)} pairs of labels: agreement {(pairs['a'] == pairs['b']).mean():.0%}, Cohen's kappa {kappa}")
        print(pair_agreement(sheet).round(2).to_string(index=False))

    out = VALIDATION_DIR / "sample_labelled.csv"
    sheet["is_bioplastic"] = consensus(sheet)
    sheet["decision"] = sheet["is_bioplastic"].notna().map({True: "agreed", False: ""})
    if out.exists():
        sheet = keep_resolved(sheet, pd.read_csv(out))
    open_rows = sheet[sheet["is_bioplastic"].isna() | sheet["decision"].eq("provisional")]
    if len(open_rows):
        print(f"\n{len(open_rows)} families the labellers disagree on and the team has not decided:")
        print("decide them, then set is_bioplastic and decision = team in sample_labelled.csv (reason in note).")
        print("A provisional label (from before) is kept meanwhile.")
        print(open_rows[["docdb_family_id", "appln_title", "is_bioplastic"]].to_string(index=False, max_colwidth=70))
    sample = pd.read_csv(VALIDATION_DIR / "sample_to_label.csv")[["docdb_family_id", "route", "segment"]]
    sample.merge(sheet, on="docdb_family_id").to_csv(out, index=False)
    print(f"-> {out}")


def current_routes(labelled, families):
    """The labelled families still in the sector, with their route in the current query.

    Labels belong to families, not to a query version: after a change of the query, the families that
    stay keep their label and may change route, so precision can be re-estimated without relabelling.
    """
    return labelled.drop(columns=["route", "segment"], errors="ignore").merge(families, on="docdb_family_id")


def load_labels(directory=None):
    """The stratified sample plus the extra route samples; a family labelled twice keeps its first label."""
    directory = directory or VALIDATION_DIR
    files = ["sample_labelled.csv"] + [f for f in EXTRA_LABELS if (directory / f).exists()]
    labels = pd.concat([pd.read_csv(directory / f) for f in files], ignore_index=True)
    return labels.drop_duplicates("docdb_family_id")


def evaluate(cfg):
    labelled = load_labels()
    if labelled["is_bioplastic"].isna().any():
        sys.exit(f"{labelled['is_bioplastic'].isna().sum()} families have no is_bioplastic yet: fill them first")
    families = family_routes(load_sector_rows(cfg))
    current = current_routes(labelled, families)
    gone = labelled[~labelled["docdb_family_id"].isin(current["docdb_family_id"])]
    if len(gone):
        print(f"{len(gone)} labelled families are no longer in the sector, "
              f"{int(gone['is_bioplastic'].sum())} of them bioplastics")
    print(f"Sector as extracted ({len(families):,} families)")
    print(route_precision(current, families["route"].value_counts()).to_string())
    unlabelled = families.loc[~families["route"].isin(current["route"]), "route"].value_counts()
    for route, n in unlabelled.items():
        print(f"  no labelled family in route {route} ({n:,} families, {n / len(families):.1%}): "
              "the 'all' row leaves it out")

    # the analysis keeps patents of invention with a priority year in the window: weigh the routes as
    # they are there, and use only the labelled families that are there
    raw = pd.read_parquet(DATA_DIR / "raw" / f"families_{cfg['env'].lower()}.parquet")
    analysed = in_window(families, raw, cfg["years"])
    used = current[current["docdb_family_id"].isin(analysed["docdb_family_id"])]
    print(f"\nFamilies the analysis uses ({len(analysed):,}; {len(current) - len(used)} labelled families "
          f"fall outside: before {cfg['years']['min']} or utility models only)")
    print(route_precision(used, analysed["route"].value_counts()).to_string())


def main():
    cfg = load_config()
    ensure_dirs()
    VALIDATION_DIR.mkdir(exist_ok=True)
    commands = {
        "sample": make_sample,
        "recall": check_recall,
        "evaluate": evaluate,
        "codes": code_support,
        "terms": term_gain,
        "split": make_sheet,
        "agree": check_agreement,
        "names": candidate_names,
        "plasticizers": plasticizers,
        "spot": spot,
        "ipc": ipc_check,
    }
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command not in commands:
        sys.exit(__doc__)
    commands[command](cfg)


if __name__ == "__main__":
    main()
