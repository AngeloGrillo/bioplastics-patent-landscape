"""The extraction queries, run on a tiny SQLite copy of the PATSTAT tables they use.

epo.tipdata.patstat only exists on TIP, so a stand-in models module is registered first.
"""

import importlib
import sys
import types

import pytest
from datetime import date

from sqlalchemy import Column, Date, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base

from config import load_config

Base = declarative_base()


class TLS201_APPLN(Base):
    __tablename__ = "tls201_appln"
    appln_id = Column(Integer, primary_key=True)
    docdb_family_id = Column(Integer)
    earliest_filing_year = Column(Integer)
    appln_auth = Column(String, default="EP")
    appln_filing_date = Column(Date, default=date(2015, 1, 1))
    granted = Column(String, default="N")
    ipr_type = Column(String, default="PI")
    docdb_family_size = Column(Integer, default=1)
    nb_citing_docdb_fam = Column(Integer, default=0)


class TLS202_APPLN_TITLE(Base):
    __tablename__ = "tls202_appln_title"
    appln_id = Column(Integer, primary_key=True)
    appln_title = Column(String)
    appln_title_lg = Column(String)


class TLS203_APPLN_ABSTR(Base):
    __tablename__ = "tls203_appln_abstr"
    appln_id = Column(Integer, primary_key=True)
    appln_abstract = Column(String)
    appln_abstract_lg = Column(String, default="en")


class TLS224_APPLN_CPC(Base):
    __tablename__ = "tls224_appln_cpc"
    appln_id = Column(Integer, primary_key=True)
    cpc_class_symbol = Column(String, primary_key=True)


class TLS209_APPLN_IPC(Base):
    __tablename__ = "tls209_appln_ipc"
    appln_id = Column(Integer, primary_key=True)
    ipc_class_symbol = Column(String, primary_key=True)


class TLS206_PERSON(Base):
    __tablename__ = "tls206_person"
    person_id = Column(Integer, primary_key=True)
    psn_id = Column(Integer)
    psn_name = Column(String)
    psn_sector = Column(String)
    person_ctry_code = Column(String)


class TLS207_PERS_APPLN(Base):
    __tablename__ = "tls207_pers_appln"
    person_id = Column(Integer, primary_key=True)
    appln_id = Column(Integer, primary_key=True)
    applt_seq_nr = Column(Integer)


class TLS228_DOCDB_FAM_CITN(Base):
    __tablename__ = "tls228_docdb_fam_citn"
    docdb_family_id = Column(Integer, primary_key=True)
    cited_docdb_family_id = Column(Integer, primary_key=True)


MODELS = (TLS201_APPLN, TLS202_APPLN_TITLE, TLS203_APPLN_ABSTR, TLS224_APPLN_CPC, TLS209_APPLN_IPC,
          TLS206_PERSON, TLS207_PERS_APPLN, TLS228_DOCDB_FAM_CITN)


# family id -> (CPC symbol as PATSTAT writes it, with blanks; title; abstract)
CASES = {
    1: ("C08G  63/08", "Lactone polyester composition", ""),                    # core
    2: ("C08L   1/12", "Cellulose acetate film for displays", "Optical film"),   # broad, no bio word: out
    3: ("C08L   3/02", "Starch composition", "A compostable starch blend"),    # broad + context: in
    4: ("H01M  10/05", "Polylactide battery separator", ""),                     # standalone keyword: in
    5: ("C08L  67/02", "PET bottle resin", "Polyethylene terephthalate"),        # broad, no bio word: out
    6: ("B65D  65/463", "Edible cup", ""),                                       # edible, not degradable: out
    7: ("B65D  65/466", "Compostable bag", ""),                                  # broad (v7) + context: in
    8: ("A61K   9/28", "Tablet coating with plate-like particles", ""),          # "pla" inside a word: out
}
EXPECTED = {1: "core", 3: "broad", 4: "keyword", 7: "broad"}


@pytest.fixture
def extract(monkeypatch):
    models = types.ModuleType("epo.tipdata.patstat.database.models")
    for table in MODELS:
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


def test_segment_context_words_apply_to_that_segment_only(extract, db):
    cfg = load_config()
    db.add_all([
        TLS201_APPLN(appln_id=200, docdb_family_id=20, earliest_filing_year=2015),
        TLS202_APPLN_TITLE(appln_id=200, appln_title="Implant of absorbable material", appln_title_lg="en"),
        TLS203_APPLN_ABSTR(appln_id=200, appln_abstract=""),
        TLS224_APPLN_CPC(appln_id=200, cpc_class_symbol="A61L  27/58"),
        TLS201_APPLN(appln_id=210, docdb_family_id=21, earliest_filing_year=2015),
        TLS202_APPLN_TITLE(appln_id=210, appln_title="Absorbable cellulose powder", appln_title_lg="en"),
        TLS203_APPLN_ABSTR(appln_id=210, appln_abstract=""),
        TLS224_APPLN_CPC(appln_id=210, cpc_class_symbol="C08L   1/02"),
        TLS201_APPLN(appln_id=220, docdb_family_id=22, earliest_filing_year=2015),
        TLS202_APPLN_TITLE(appln_id=220, appln_title="Calcium granules for bone", appln_title_lg="en"),
        TLS203_APPLN_ABSTR(appln_id=220, appln_abstract=""),
        TLS224_APPLN_CPC(appln_id=220, cpc_class_symbol="A61L  27/58"),
    ])
    db.commit()
    first, *rest = extract.sector_queries(db, cfg)
    found = {fam: route for fam, _segment, route in first.union_all(*rest).all()}
    assert found.get(20) == "broad"          # A61L27/58 with "absorbable": in, by the medical context word
    assert 21 not in found                   # "absorbable" does not open the cellulose class
    assert 22 not in found                   # A61L27/58 without any context word: out


def test_ipc_route_needs_a_word_and_no_cpc(extract, db):
    import pandas as pd

    db.add_all([
        # IPC only, with a context word: in by ipc
        TLS201_APPLN(appln_id=300, docdb_family_id=30, earliest_filing_year=2015, appln_auth="JP"),
        TLS202_APPLN_TITLE(appln_id=300, appln_title="Biodegradable resin composition", appln_title_lg="en"),
        TLS203_APPLN_ABSTR(appln_id=300, appln_abstract=""),
        TLS209_APPLN_IPC(appln_id=300, ipc_class_symbol="C08L  67/04"),
        # IPC only, no word: out
        TLS201_APPLN(appln_id=310, docdb_family_id=31, earliest_filing_year=2015, appln_auth="CN"),
        TLS202_APPLN_TITLE(appln_id=310, appln_title="Resin composition", appln_title_lg="en"),
        TLS203_APPLN_ABSTR(appln_id=310, appln_abstract=""),
        TLS209_APPLN_IPC(appln_id=310, ipc_class_symbol="C08L  67/04"),
        # IPC with a word, but another application of the family has a CPC code: left to the CPC rules
        TLS201_APPLN(appln_id=320, docdb_family_id=32, earliest_filing_year=2015, appln_auth="CN"),
        TLS202_APPLN_TITLE(appln_id=320, appln_title="Compostable film", appln_title_lg="en"),
        TLS203_APPLN_ABSTR(appln_id=320, appln_abstract=""),
        TLS209_APPLN_IPC(appln_id=320, ipc_class_symbol="C08L   3/02"),
        TLS201_APPLN(appln_id=321, docdb_family_id=32, earliest_filing_year=2015, appln_auth="US"),
        TLS224_APPLN_CPC(appln_id=321, cpc_class_symbol="B32B  27/08"),
    ])
    db.commit()
    first, *rest = extract.sector_queries(db, load_config())
    ipc = {fam for fam, _segment, route in first.union_all(*rest).all() if route == "ipc"}
    assert ipc == {30, 32}

    class Patstat:
        def df(self, query):
            return pd.DataFrame(query.all(), columns=["docdb_family_id"])

    assert extract.families_with_cpc(Patstat(), db, [30, 32]) == {32}


def test_keyword_families_get_the_segment_of_their_keyword(extract, db):
    first, *rest = extract.sector_queries(db, load_config())
    rows = first.union_all(*rest).all()
    assert {(fam, seg) for fam, seg, route in rows if route == "keyword"} == {(4, "pla_polyhydroxy_acids")}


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
    assert support["C08G63/08"] == (1, 0)      # "Lactone polyester composition": no keyword in the text
    assert "B65D65/466" not in support          # broad since v7: only core codes are checked
    assert support["A61L17/12"] == (0, 0)
    first, *rest = validate.term_queries(db, ["lactide", "furandicarboxyl"])
    assert set(first.union_all(*rest).all()) == {(4, "lactide")}


@pytest.fixture
def full_db(db):
    """The sector cases plus what the table queries must handle: several offices, a grant, a PCT
    filing, a dummy application, a utility model, an inventor, citations in and out."""
    db.add_all([
        TLS201_APPLN(appln_id=11, docdb_family_id=1, earliest_filing_year=2014, appln_auth="US", granted="Y",
                     appln_filing_date=date(2014, 3, 1)),
        TLS201_APPLN(appln_id=12, docdb_family_id=1, earliest_filing_year=2014, appln_auth="WO",
                     appln_filing_date=date(2015, 2, 1)),
        TLS201_APPLN(appln_id=13, docdb_family_id=1, earliest_filing_year=2014, appln_auth="US",
                     appln_filing_date=date(2016, 5, 1)),                                   # a US continuation
        TLS201_APPLN(appln_id=950_000_000, docdb_family_id=1, earliest_filing_year=2000),   # dummy
        TLS201_APPLN(appln_id=90, docdb_family_id=9, earliest_filing_year=2019),           # outside the sector
        TLS224_APPLN_CPC(appln_id=11, cpc_class_symbol="C08G  63/08"),
        TLS209_APPLN_IPC(appln_id=11, ipc_class_symbol="C08G  63/08"),
        TLS206_PERSON(person_id=1, psn_id=100, psn_name="ETHICON INC", psn_sector="COMPANY", person_ctry_code="US "),
        TLS206_PERSON(person_id=2, psn_id=200, psn_name="SMITH JOHN", psn_sector="INDIVIDUAL", person_ctry_code="US"),
        TLS207_PERS_APPLN(person_id=1, appln_id=10, applt_seq_nr=1),
        TLS207_PERS_APPLN(person_id=1, appln_id=11, applt_seq_nr=1),
        TLS207_PERS_APPLN(person_id=2, appln_id=10, applt_seq_nr=0),                       # inventor only
        TLS228_DOCDB_FAM_CITN(docdb_family_id=3, cited_docdb_family_id=1),
        TLS228_DOCDB_FAM_CITN(docdb_family_id=9, cited_docdb_family_id=1),
        TLS228_DOCDB_FAM_CITN(docdb_family_id=1, cited_docdb_family_id=5),
    ])
    db.query(TLS201_APPLN).filter(TLS201_APPLN.docdb_family_id == 4).update({"ipr_type": "UM"})
    db.commit()
    return db


def test_family_table(extract, full_db):
    rows = extract.family_query(full_db, [1, 3, 4], load_config()).all()
    by_family = {r.docdb_family_id: r for r in rows}
    assert set(by_family) == {1, 3}                     # family 4 is a utility model only
    one = by_family[1]
    assert one.year == 2014                             # earliest priority, the dummy application ignored
    assert (one.is_granted, one.n_offices, one.n_applications) == (1, 2, 4)   # EP + US; WO is not an office
    assert (by_family[3].year, by_family[3].is_granted) == (2015, 0)


def test_cpc_applicants_citations(extract, full_db):
    cfg = load_config()
    assert set(extract.cpc_query(full_db, [1], cfg).all()) == {(1, "C08G63/08")}   # both applications carry it
    assert extract.applicant_query(full_db, [1], cfg).all() == [(1, 100, "ETHICON INC", "COMPANY", "US")]
    assert set(extract.forward_citation_query(full_db, [1], cfg).all()) == {(1, 3, 2015), (1, 9, 2019)}
    assert extract.backward_citation_query(full_db, [1], cfg).all() == [(1, 5)]
    assert extract.first_patent_query(full_db, [100], cfg).all() == [(100, 2014)]
    assert {r[0] for r in extract.text_query(full_db, [1, 3], cfg).all()} == {1, 3}


def test_cpc_of_cited_and_citing_families(extract, full_db):
    cfg = load_config()
    assert extract.cited_cpc_query(full_db, [1], cfg).all() == [(1, 5, "C08L")]         # family 1 cites 5
    assert set(extract.citing_cpc_query(full_db, [1], cfg).all()) == {(1, 3, "C08L")}  # 3 cites 1; 9 has no CPC


def test_ipc_and_offices_tables(extract, full_db):
    cfg = load_config()
    assert extract.ipc_query(full_db, [1], cfg).all() == [(1, "C08G63/08")]
    offices = {(auth, first) for _fam, auth, first in extract.office_query(full_db, [1], cfg).all()}
    # the first date per office; the dummy application (EP, 2015 by default) is left out
    assert offices == {("EP", date(2015, 1, 1)), ("US", date(2014, 3, 1)), ("WO", date(2015, 2, 1))}


def test_applicants_of_citing_families(extract, full_db):
    full_db.add_all([
        TLS206_PERSON(person_id=3, psn_id=300, psn_name="ETHICON LLC", psn_sector="COMPANY", person_ctry_code="US"),
        TLS207_PERS_APPLN(person_id=3, appln_id=30, applt_seq_nr=1),       # family 3 cites family 1
        TLS207_PERS_APPLN(person_id=2, appln_id=90, applt_seq_nr=0),       # family 9: an inventor only
    ])
    full_db.commit()
    rows = extract.citing_applicant_query(full_db, [1], load_config()).all()
    assert rows == [(3, 300, "ETHICON LLC", "COMPANY")]
    assert "citing_applicants" in extract.TABLES
