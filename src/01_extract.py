"""Step 0 · Extract the sector from PATSTAT (run on TIP).

A family enters the sector by one of three routes (same logic as EPO, 2021, Annex 2):
  core     a CPC code specific to bioplastics
  broad    a non-specific CPC code AND a context keyword in the title or abstract
  keyword  a standalone keyword in the title or abstract
Output: one row per (family, segment, route) in data/raw/ (git-ignored) and the SQL in
queries/ (committed). The query is validated by src/01b_validate_query.py.
"""

from sqlalchemy import func, literal, or_

from config import DATA_DIR, QUERIES_DIR, ensure_dirs, load_config, patstat_session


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
                q = with_text(q).filter(text_matches(cfg["context_keywords"]))
            queries.append(q.distinct())
    if cfg["keywords"]:
        queries.append(with_text(select("unassigned", "keyword")).filter(text_matches(cfg["keywords"])).distinct())
    return queries


def save_sql(query, name):
    """Write the SQL of an ORM query to queries/, so the extraction is reproducible without the data."""
    sql = str(query.statement.compile(compile_kwargs={"literal_binds": True}))
    (QUERIES_DIR / f"{name}.sql").write_text(sql + "\n")


def main():
    cfg = load_config()
    ensure_dirs()
    with patstat_session(cfg) as (patstat, db):
        first, *rest = sector_queries(db, cfg)
        query = first.union_all(*rest)
        save_sql(query, "01_sector_families")
        rows = patstat.df(query).drop_duplicates()
    rows.to_parquet(DATA_DIR / "raw" / f"sector_rows_{cfg['env'].lower()}.parquet")

    by_route = rows.groupby("route")["docdb_family_id"].nunique()
    print(f"{cfg['sector']} | env {cfg['env']} | {rows['docdb_family_id'].nunique():,} families")
    print(by_route.to_string())

    # TODO: extract the tables the next steps need, restricted to these families
    # (tls201 dates and grant flag, tls224 CPC, tls206/207 applicants, tls212 citations,
    # tls202/203 titles and abstracts). Aggregate in the database: download small tables.


if __name__ == "__main__":
    main()
