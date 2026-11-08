"""Step 0 · Validate the sector query (run on TIP after 01_extract.py).

Precision: a random sample of families, stratified by route, labelled by hand.
Recall:    the share of the families of known pure players that the query catches.
Codes:     how often the text of a core code's families backs the code up.
Terms:     how many new families each candidate keyword would add, with examples.
Labelling: a shared sheet that says who labels what, then agreement between labellers.

    python src/01b_validate_query.py sample     # writes validation/sample_to_label.csv
    python src/01b_validate_query.py recall     # writes validation/known_players_missed.csv
    python src/01b_validate_query.py evaluate   # reads validation/sample_labelled.csv
    python src/01b_validate_query.py codes      # writes validation/code_support.csv
    python src/01b_validate_query.py terms      # writes validation/candidate_terms.csv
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


def load_sector_rows(cfg):
    return pd.read_parquet(DATA_DIR / "raw" / f"sector_rows_{cfg['env'].lower()}.parquet")


def family_routes(rows):
    """One row per family; a family caught by several routes is assigned to the most reliable one."""
    order = {"core": 0, "broad": 1, "keyword": 2}
    rows = rows.assign(rank=rows["route"].map(order)).sort_values("rank")
    return rows.drop_duplicates("docdb_family_id")[["docdb_family_id", "route", "segment"]]


def stratified_sample(families, n, seed):
    """Equal share of the sample per route, so the risky routes (broad, keyword) are measured too."""
    per_route = max(1, n // families["route"].nunique())
    shuffled = families.sample(frac=1, random_state=seed)
    return shuffled.groupby("route").head(per_route).reset_index(drop=True)


def family_texts(patstat, db, family_ids):
    """One title and abstract per family, preferring English ones."""
    from epo.tipdata.patstat.database.models import TLS201_APPLN, TLS202_APPLN_TITLE, TLS203_APPLN_ABSTR

    q = (
        db.query(
            TLS201_APPLN.docdb_family_id,
            TLS202_APPLN_TITLE.appln_title,
            TLS202_APPLN_TITLE.appln_title_lg,
            TLS203_APPLN_ABSTR.appln_abstract,
        )
        .outerjoin(TLS202_APPLN_TITLE, TLS201_APPLN.appln_id == TLS202_APPLN_TITLE.appln_id)
        .outerjoin(TLS203_APPLN_ABSTR, TLS201_APPLN.appln_id == TLS203_APPLN_ABSTR.appln_id)
        .filter(TLS201_APPLN.docdb_family_id.in_([int(f) for f in family_ids]))
    )
    texts = patstat.df(q)
    texts = texts.assign(is_en=texts["appln_title_lg"].eq("en")).sort_values("is_en", ascending=False)
    return texts.drop_duplicates("docdb_family_id")[["docdb_family_id", "appln_title", "appln_abstract"]]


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
    """Families decided by hand in a previous sample_labelled.csv keep that decision (and its note)
    while the labellers still disagree on them, so a rerun of `agree` does not undo the discussion."""
    previous = previous.set_index("docdb_family_id")
    ids = sheet["docdb_family_id"]
    decided = sheet["is_bioplastic"].isna() & ids.map(previous["is_bioplastic"]).notna()
    sheet = sheet.copy()
    sheet.loc[decided, "is_bioplastic"] = ids[decided].map(previous["is_bioplastic"])
    sheet.loc[decided, "note"] = ids[decided].map(previous["note"])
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
    if out.exists():
        sheet = keep_resolved(sheet, pd.read_csv(out))
    open_rows = sheet[sheet["is_bioplastic"].isna()]
    if len(open_rows):
        print(f"\n{len(open_rows)} families without a shared label and not decided yet: decide them, then fill")
        print("is_bioplastic in sample_labelled.csv by hand (write the reason in note).")
        print(open_rows[["docdb_family_id", "appln_title"]].to_string(index=False, max_colwidth=80))
    sample = pd.read_csv(VALIDATION_DIR / "sample_to_label.csv")[["docdb_family_id", "route", "segment"]]
    sample.merge(sheet, on="docdb_family_id").to_csv(out, index=False)
    print(f"-> {out}")


def current_routes(labelled, families):
    """The labelled families still in the sector, with their route in the current query.

    Labels belong to families, not to a query version: after a change of the query, the families that
    stay keep their label and may change route, so precision can be re-estimated without relabelling.
    """
    return labelled.drop(columns=["route", "segment"], errors="ignore").merge(families, on="docdb_family_id")


def evaluate(cfg):
    labelled = pd.read_csv(VALIDATION_DIR / "sample_labelled.csv")
    if labelled["is_bioplastic"].isna().any():
        sys.exit(f"{labelled['is_bioplastic'].isna().sum()} families have no is_bioplastic yet: fill them first")
    families = family_routes(load_sector_rows(cfg))
    current = current_routes(labelled, families)
    gone = labelled[~labelled["docdb_family_id"].isin(current["docdb_family_id"])]
    if len(gone):
        print(f"{len(gone)} labelled families are no longer in the sector, "
              f"{int(gone['is_bioplastic'].sum())} of them bioplastics")
    print(route_precision(current, families["route"].value_counts()).to_string())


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
    }
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command not in commands:
        sys.exit(__doc__)
    commands[command](cfg)


if __name__ == "__main__":
    main()
