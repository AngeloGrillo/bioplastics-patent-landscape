"""The sector query, run on a tiny SQLite copy of the four PATSTAT tables it uses.

epo.tipdata.patstat only exists on TIP, so a stand-in models module is registered first.
"""

import importlib
import sys
import types

import pytest
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base

from config import load_config

Base = declarative_base()


class TLS201_APPLN(Base):
    __tablename__ = "tls201_appln"
    appln_id = Column(Integer, primary_key=True)
    docdb_family_id = Column(Integer)
    earliest_filing_year = Column(Integer)


class TLS202_APPLN_TITLE(Base):
    __tablename__ = "tls202_appln_title"
    appln_id = Column(Integer, primary_key=True)
    appln_title = Column(String)
    appln_title_lg = Column(String)


class TLS203_APPLN_ABSTR(Base):
    __tablename__ = "tls203_appln_abstr"
    appln_id = Column(Integer, primary_key=True)
    appln_abstract = Column(String)


class TLS224_APPLN_CPC(Base):
    __tablename__ = "tls224_appln_cpc"
    appln_id = Column(Integer, primary_key=True)
    cpc_class_symbol = Column(String, primary_key=True)


# family id -> (CPC symbol as PATSTAT writes it, with blanks; title; abstract)
CASES = {
    1: ("C08L  67/04", "Lactone polyester composition", ""),                    # core
    2: ("C08L   1/12", "Cellulose acetate film for displays", "Optical film"),   # broad, no bio word: out
    3: ("C08L   3/02", "Starch composition", "A compostable starch blend"),    # broad + context: in
    4: ("H01M  10/05", "Polylactide battery separator", ""),                     # standalone keyword: in
    5: ("C08L  67/02", "PET bottle resin", "Polyethylene terephthalate"),        # broad, no bio word: out
    6: ("B65D  65/463", "Edible cup", ""),                                       # edible, not degradable: out
    7: ("B65D  65/466", "Compost bag", ""),                                      # core
    8: ("A61K   9/28", "Tablet coating with plate-like particles", ""),          # "pla" inside a word: out
}
EXPECTED = {1: "core", 3: "broad", 4: "keyword", 7: "core"}


@pytest.fixture
def extract(monkeypatch):
    models = types.ModuleType("epo.tipdata.patstat.database.models")
    for table in (TLS201_APPLN, TLS202_APPLN_TITLE, TLS203_APPLN_ABSTR, TLS224_APPLN_CPC):
        setattr(models, table.__name__, table)
    for name in ("epo", "epo.tipdata", "epo.tipdata.patstat", "epo.tipdata.patstat.database"):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    monkeypatch.setitem(sys.modules, models.__name__, models)
    return importlib.import_module("01_extract")


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for fam, (cpc, title, abstract) in CASES.items():
            appln = fam * 10
            session.add_all([
                TLS201_APPLN(appln_id=appln, docdb_family_id=fam, earliest_filing_year=2015),
                TLS202_APPLN_TITLE(appln_id=appln, appln_title=title, appln_title_lg="en"),
                TLS203_APPLN_ABSTR(appln_id=appln, appln_abstract=abstract),
                TLS224_APPLN_CPC(appln_id=appln, cpc_class_symbol=cpc),
            ])
        session.commit()
        yield session


def test_sector_query_routes(extract, db):
    first, *rest = extract.sector_queries(db, load_config())
    rows = first.union_all(*rest).all()
    found = {fam: route for fam, _segment, route in rows}
    assert found == EXPECTED


def test_sql_is_saved(extract, db, tmp_path, monkeypatch):
    monkeypatch.setattr(extract, "QUERIES_DIR", tmp_path)
    first, *rest = extract.sector_queries(db, load_config())
    extract.save_sql(first.union_all(*rest), "sector")
    sql = (tmp_path / "sector.sql").read_text()
    assert "C08L67/04%" in sql and "UNION ALL" in sql


def test_diagnostic_queries_run(extract, db):
    validate = importlib.import_module("01b_validate_query")
    first, *rest = validate.code_support_queries(db, load_config())
    support = {code: (families, with_text) for code, families, with_text in first.union_all(*rest).all()}
    assert support["C08L67/04"] == (1, 0)      # "Lactone polyester composition": no keyword in the text
    assert support["B65D65/466"] == (1, 0)
    assert support["A61L17/12"] == (0, 0)
    first, *rest = validate.term_queries(db, ["lactide", "furandicarboxyl"])
    assert set(first.union_all(*rest).all()) == {(4, "lactide")}
