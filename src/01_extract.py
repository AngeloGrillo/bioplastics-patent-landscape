"""Step 0 · Extract the sector from PATSTAT (run on TIP).

A family enters the sector by one of three routes (same logic as EPO, 2021, Annex 2):
  core     a CPC code specific to bioplastics
  broad    a non-specific CPC code AND a context keyword in the title or abstract
  keyword  a standalone keyword in the title or abstract
Then the tables the next steps need are extracted for those families only, aggregated in the
database so that only small tables are downloaded. Output in data/raw/ (git-ignored), the SQL in
queries/ (committed). The query is validated by src/01b_validate_query.py.

    python src/01_extract.py          # sector, then tables
    python src/01_extract.py sector   # the sector query only (about 5 minutes on PROD)
    python src/01_extract.py tables   # the tables, for the families already in data/raw
    python src/01_extract.py tables citing_applicants   # only the tables named (here: Step 3 check)
    python src/01_extract.py text     # English titles and abstracts, for NLP (Steps 2 and 4)
"""

import sys

import pandas as pd
from sqlalchemy import case, func, literal, or_

from config import DATA_DIR, QUERIES_DIR, ensure_dirs, load_config, patstat_session

CHUNK = 10_000                 # family ids per query: keeps each SQL text small
FIRST_DUMMY_APPLN = 900_000_000   # appln_id from here on = dummy applications (tutorial 10)
MISSING_YEAR = 9999            # PATSTAT placeholder for an unknown year


def symbol_prefix_condition(symbol_column, codes):
    """OR-condition: the blank-stripped classification symbol starts with one of the codes."""
    symbol = func.replace(symbol_column, " ", "")
    return or_(*(symbol.like(code.replace(" ", "") + "%") for code in codes))


def keyword_condition(title_column, abstract_column, terms):
    """OR-condition: any term appears in the title or abstract (case-insensitive)."""
    title, abstract = func.lower(title_column), func.lower(abstract_column)
    return or_(*(col.like(f"%{t.lower()}%") for t in terms for col in (title, abstract)))


def sector_queries(db, cfg):
    """One query per (segment, route), each returning docdb_family_id, segment, route."""
    from epo.tipdata.patstat.database.models import (
        TLS201_APPLN,
        TLS202_APPLN_TITLE,
        TLS203_APPLN_ABSTR,
        TLS224_APPLN_CPC,
    )

    def select(segment, route):
        return db.query(
            TLS201_APPLN.docdb_family_id.label("docdb_family_id"),
            literal(segment).label("segment"),
            literal(route).label("route"),
        )

    def with_text(q):
        return (
            q.outerjoin(TLS202_APPLN_TITLE, TLS201_APPLN.appln_id == TLS202_APPLN_TITLE.appln_id)
            .outerjoin(TLS203_APPLN_ABSTR, TLS201_APPLN.appln_id == TLS203_APPLN_ABSTR.appln_id)
        )

    def text_matches(terms):
        return keyword_condition(TLS202_APPLN_TITLE.appln_title, TLS203_APPLN_ABSTR.appln_abstract, terms)

    queries = []
    for segment, codes in cfg["segments"].items():
        for route in ("core", "broad"):
            if not codes.get(route):
                continue
            q = (
                select(segment, route)
                .join(TLS224_APPLN_CPC, TLS201_APPLN.appln_id == TLS224_APPLN_CPC.appln_id)
                .filter(symbol_prefix_condition(TLS224_APPLN_CPC.cpc_class_symbol, codes[route]))
            )
            if route == "broad":
                context = cfg["context_keywords"] + codes.get("broad_context", [])
                q = with_text(q).filter(text_matches(context))
            queries.append(q.distinct())
    if cfg.get("ipc_route"):
        # same codes in IPC, with a word in the text; families that have any CPC code are dropped
        # afterwards (families_with_cpc), so the CPC rules alone decide them
        from epo.tipdata.patstat.database.models import TLS209_APPLN_IPC

        for segment, codes in cfg["segments"].items():
            all_codes = codes.get("core", []) + codes.get("broad", [])
            if not all_codes:
                continue
            words = cfg["keywords"] + cfg["context_keywords"] + codes.get("broad_context", [])
            queries.append(
                with_text(
                    select(segment, "ipc")
                    .join(TLS209_APPLN_IPC, TLS201_APPLN.appln_id == TLS209_APPLN_IPC.appln_id)
                    .filter(symbol_prefix_condition(TLS209_APPLN_IPC.ipc_class_symbol, all_codes))
                )
                .filter(text_matches(words))
                .distinct()
            )
    by_segment = {}
    for term, segment in cfg["keyword_segment"].items():
        by_segment.setdefault(segment, []).append(term)
    for segment, terms in by_segment.items():
        queries.append(with_text(select(segment, "keyword")).filter(text_matches(terms)).distinct())
    return queries


def families_with_cpc(patstat, db, ids, chunk=5000):
    """The families among ids that have at least one CPC code, on any of their applications."""
    from epo.tipdata.patstat.database.models import TLS201_APPLN as A, TLS224_APPLN_CPC as C

    ids = sorted(int(i) for i in ids)
    parts = [
        patstat.df(db.query(A.docdb_family_id).join(C, A.appln_id == C.appln_id)
                   .filter(A.docdb_family_id.in_(ids[i:i + chunk])).distinct())
        for i in range(0, len(ids), chunk)
    ]
    return set(pd.concat(parts)["docdb_family_id"]) if parts else set()


# ---------------------------------------------------------------- tables, for a list of family ids

def family_query(db, ids, cfg):
    """One row per family, from its applications: priority year, grant, offices, size, citations."""
    from epo.tipdata.patstat.database.models import TLS201_APPLN as A

    return (
        db.query(
            A.docdb_family_id,
            func.min(A.earliest_filing_year).label("year"),
            func.max(case((A.granted == "Y", 1), else_=0)).label("is_granted"),
            # filing offices where protection is sought: WO (a PCT filing) is not a jurisdiction
            func.count(func.distinct(case((A.appln_auth != "WO", A.appln_auth)))).label("n_offices"),
            func.count(A.appln_id).label("n_applications"),
            func.max(A.docdb_family_size).label("family_size"),
            func.max(A.nb_citing_docdb_fam).label("fwd_cites"),
        )
        .filter(
            A.docdb_family_id.in_(ids),
            A.ipr_type == cfg["ipr_type"],
            A.appln_id < FIRST_DUMMY_APPLN,
            A.earliest_filing_year < MISSING_YEAR,
        )
        .group_by(A.docdb_family_id)
    )


def cpc_query(db, ids, cfg):
    """One row per (family, CPC symbol), blanks removed."""
    from epo.tipdata.patstat.database.models import TLS201_APPLN as A, TLS224_APPLN_CPC as C

    return (
        db.query(A.docdb_family_id, func.replace(C.cpc_class_symbol, " ", "").label("cpc"))
        .join(C, A.appln_id == C.appln_id)
        .filter(A.docdb_family_id.in_(ids))
        .distinct()
    )


def ipc_query(db, ids, cfg):
    """One row per (family, IPC symbol), blanks removed: the classes of the families with no CPC code
    (the ipc route, national filings), used in their place by 02_clean.py."""
    from epo.tipdata.patstat.database.models import TLS201_APPLN as A, TLS209_APPLN_IPC as I

    return (
        db.query(A.docdb_family_id, func.replace(I.ipc_class_symbol, " ", "").label("ipc"))
        .join(I, A.appln_id == I.appln_id)
        .filter(A.docdb_family_id.in_(ids))
        .distinct()
    )


def office_query(db, ids, cfg):
    """One row per (family, filing office): the first filing date there. The office of a family's
    first filing stands in for the applicant's country when PATSTAT gives none (02_clean.py)."""
    from epo.tipdata.patstat.database.models import TLS201_APPLN as A

    return (
        db.query(A.docdb_family_id, A.appln_auth, func.min(A.appln_filing_date).label("first_filing"))
        .filter(A.docdb_family_id.in_(ids), A.ipr_type == cfg["ipr_type"], A.appln_id < FIRST_DUMMY_APPLN)
        .group_by(A.docdb_family_id, A.appln_auth)
    )


def applicant_query(db, ids, cfg):
    """One row per (family, applicant person): PATSTAT standardised name, sector and country."""
    from epo.tipdata.patstat.database.models import (
        TLS201_APPLN as A,
        TLS206_PERSON as P,
        TLS207_PERS_APPLN as PA,
    )

    return (
        db.query(
            A.docdb_family_id,
            P.psn_id,
            P.psn_name,
            P.psn_sector,
            func.trim(P.person_ctry_code).label("ctry"),
        )
        .join(PA, PA.appln_id == A.appln_id)
        .join(P, P.person_id == PA.person_id)
        .filter(A.docdb_family_id.in_(ids), PA.applt_seq_nr > 0)   # applicants only, not inventors
        .distinct()
    )


def forward_citation_query(db, ids, cfg):
    """Families citing ours, with the citing family's priority year (for citations within 5 years)."""
    from epo.tipdata.patstat.database.models import TLS201_APPLN as A, TLS228_DOCDB_FAM_CITN as F

    citing_year = (
        db.query(A.docdb_family_id.label("family"), func.min(A.earliest_filing_year).label("year"))
        .filter(A.earliest_filing_year < MISSING_YEAR)
        .group_by(A.docdb_family_id)
        .subquery()
    )
    return (
        db.query(
            F.cited_docdb_family_id.label("docdb_family_id"),
            F.docdb_family_id.label("citing_family_id"),
            citing_year.c.year.label("citing_year"),
        )
        .join(citing_year, citing_year.c.family == F.docdb_family_id)
        .filter(F.cited_docdb_family_id.in_(ids))
    )


def backward_citation_query(db, ids, cfg):
    """Families ours cite (prior art): the base of originality in Step 4."""
    from epo.tipdata.patstat.database.models import TLS228_DOCDB_FAM_CITN as F

    return db.query(F.docdb_family_id, F.cited_docdb_family_id).filter(F.docdb_family_id.in_(ids))


def cited_cpc_query(db, ids, cfg):
    """CPC subclasses of the families ours cite: the classes originality is computed over (Step 4)."""
    from epo.tipdata.patstat.database.models import (
        TLS201_APPLN as A,
        TLS224_APPLN_CPC as C,
        TLS228_DOCDB_FAM_CITN as F,
    )

    return (
        db.query(F.docdb_family_id, F.cited_docdb_family_id, subclass(C.cpc_class_symbol))
        .join(A, A.docdb_family_id == F.cited_docdb_family_id)
        .join(C, C.appln_id == A.appln_id)
        .filter(F.docdb_family_id.in_(ids))
        .distinct()
    )


def citing_cpc_query(db, ids, cfg):
    """CPC subclasses of the families citing ours: the classes generality is computed over (Step 4)."""
    from epo.tipdata.patstat.database.models import (
        TLS201_APPLN as A,
        TLS224_APPLN_CPC as C,
        TLS228_DOCDB_FAM_CITN as F,
    )

    return (
        db.query(
            F.cited_docdb_family_id.label("docdb_family_id"),
            F.docdb_family_id.label("citing_family_id"),
            subclass(C.cpc_class_symbol),
        )
        .join(A, A.docdb_family_id == F.docdb_family_id)
        .join(C, C.appln_id == A.appln_id)
        .filter(F.cited_docdb_family_id.in_(ids))
        .distinct()
    )


def citing_applicant_query(db, ids, cfg):
    """Applicants of the families citing ours: tells self-citations (same owner on both sides) from the
    others (Step 3 check; the lecture on patent valuation warns that self-citations say more about the
    firm than about the field). Names are harmonised in 02_clean.py with the same rules as ours."""
    from epo.tipdata.patstat.database.models import (
        TLS201_APPLN as A,
        TLS206_PERSON as P,
        TLS207_PERS_APPLN as PA,
        TLS228_DOCDB_FAM_CITN as F,
    )

    return (
        db.query(F.docdb_family_id.label("citing_family_id"), P.psn_id, P.psn_name, P.psn_sector)
        .join(A, A.docdb_family_id == F.docdb_family_id)
        .join(PA, PA.appln_id == A.appln_id)
        .join(P, P.person_id == PA.person_id)
        .filter(F.cited_docdb_family_id.in_(ids), PA.applt_seq_nr > 0)
        .distinct()
    )


def subclass(symbol_column):
    """First 4 characters of the symbol: the CPC subclass, e.g. C08L."""
    return func.substr(symbol_column, 1, 4).label("subclass")


def first_patent_query(db, psn_ids, cfg):
    """Year of each applicant's first patent in any field: tells new entrants from incumbents (Step 2)."""
    from epo.tipdata.patstat.database.models import (
        TLS201_APPLN as A,
        TLS206_PERSON as P,
        TLS207_PERS_APPLN as PA,
    )

    return (
        db.query(P.psn_id, func.min(A.earliest_filing_year).label("first_patent_year"))
        .join(PA, PA.person_id == P.person_id)
        .join(A, A.appln_id == PA.appln_id)
        .filter(P.psn_id.in_(psn_ids), PA.applt_seq_nr > 0, A.earliest_filing_year < MISSING_YEAR)
        .group_by(P.psn_id)
    )


def text_query(db, ids, cfg):
    """English titles and abstracts of the families' applications."""
    from epo.tipdata.patstat.database.models import (
        TLS201_APPLN as A,
        TLS202_APPLN_TITLE as T,
        TLS203_APPLN_ABSTR as B,
    )

    return (
        db.query(A.docdb_family_id, T.appln_title, B.appln_abstract)
        .join(B, B.appln_id == A.appln_id)
        .outerjoin(T, T.appln_id == A.appln_id)
        .filter(A.docdb_family_id.in_(ids), B.appln_abstract_lg == "en")
    )


TABLES = {
    "families": family_query,
    "cpc": cpc_query,
    "ipc": ipc_query,
    "offices": office_query,
    "applicants": applicant_query,
    "forward_citations": forward_citation_query,
    "backward_citations": backward_citation_query,
    "cited_cpc": cited_cpc_query,
    "citing_cpc": citing_cpc_query,
    "citing_applicants": citing_applicant_query,
}


# ---------------------------------------------------------------- running

def save_sql(query, name):
    """Write the SQL of an ORM query to queries/, so the extraction is reproducible without the data."""
    sql = str(query.statement.compile(compile_kwargs={"literal_binds": True}))
    (QUERIES_DIR / f"{name}.sql").write_text(sql + "\n")


def in_chunks(patstat, db, make_query, ids, cfg, name):
    """Run a table query CHUNK ids at a time, stack the results, and save the SQL of the first chunk."""
    ids = sorted(int(i) for i in ids)
    save_sql(make_query(db, ids[:3], cfg), name)       # the SQL shape, with 3 example ids
    parts = [patstat.df(make_query(db, ids[i:i + CHUNK], cfg)) for i in range(0, len(ids), CHUNK)]
    return pd.concat(parts, ignore_index=True)


def raw_path(name, cfg):
    return DATA_DIR / "raw" / f"{name}_{cfg['env'].lower()}.parquet"


def extract_sector(patstat, db, cfg):
    first, *rest = sector_queries(db, cfg)
    query = first.union_all(*rest)
    save_sql(query, "01_sector_families")
    rows = patstat.df(query).drop_duplicates()
    is_ipc = rows["route"].eq("ipc")
    if is_ipc.any():
        with_cpc = families_with_cpc(patstat, db, rows.loc[is_ipc, "docdb_family_id"].unique())
        drop = is_ipc & rows["docdb_family_id"].isin(with_cpc)
        print(f"ipc route: {rows.loc[is_ipc, 'docdb_family_id'].nunique():,} families by IPC and a word; "
              f"{rows.loc[drop, 'docdb_family_id'].nunique():,} have CPC codes and are left to the CPC rules")
        rows = rows[~drop]
    rows.to_parquet(raw_path("sector_rows", cfg))

    by_route = rows.groupby("route")["docdb_family_id"].nunique()
    print(f"{cfg['sector']} | env {cfg['env']} | {rows['docdb_family_id'].nunique():,} families")
    print(by_route.to_string())


def extract_tables(patstat, db, cfg, only=None):
    """All the tables, or only those named in `only` (e.g. ["citing_applicants"]), so a table added
    later can be extracted without running the others again."""
    unknown = set(only or ()) - set(TABLES)
    if unknown:
        sys.exit(f"unknown tables {sorted(unknown)}; choose among {sorted(TABLES)}")
    ids = pd.read_parquet(raw_path("sector_rows", cfg))["docdb_family_id"].unique()
    psn_ids = None
    for name, make_query in TABLES.items():
        if only and name not in only:
            continue
        table = in_chunks(patstat, db, make_query, ids, cfg, f"01_{name}")
        table.to_parquet(raw_path(name, cfg))
        print(f"{name:20} {len(table):>10,} rows")
        if name == "applicants":
            psn_ids = table["psn_id"].unique()
    if psn_ids is None:                 # first_patent follows the applicants table
        return
    first = in_chunks(patstat, db, first_patent_query, psn_ids, cfg, "01_first_patent")
    first.to_parquet(raw_path("first_patent", cfg))
    print(f"{'first_patent':20} {len(first):>10,} rows")


def extract_text(patstat, db, cfg):
    ids = pd.read_parquet(raw_path("sector_rows", cfg))["docdb_family_id"].unique()
    text = in_chunks(patstat, db, text_query, ids, cfg, "01_text")
    text = text.drop_duplicates("docdb_family_id")     # one English title and abstract per family
    text.to_parquet(raw_path("text", cfg))
    print(f"text: {len(text):,} families with an English abstract, of {len(ids):,}")


def main():
    cfg = load_config()
    ensure_dirs()
    command = sys.argv[1] if len(sys.argv) > 1 else "all"
    if command not in ("all", "sector", "tables", "text"):
        sys.exit(__doc__)
    with patstat_session(cfg) as (patstat, db):
        if command in ("all", "sector"):
            extract_sector(patstat, db, cfg)
        if command in ("all", "tables"):
            extract_tables(patstat, db, cfg, only=sys.argv[2:] or None)
        if command == "text":
            extract_text(patstat, db, cfg)


if __name__ == "__main__":
    main()
