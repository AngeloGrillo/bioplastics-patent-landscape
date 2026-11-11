import pytest

from config import keyword_segment, load_config


def test_every_keyword_has_a_segment():
    cfg = load_config()
    assert set(cfg["keyword_segment"]) == set(cfg["keywords"])
    assert cfg["keyword_segment"]["lactide"] == "pla_polyhydroxy_acids"
    assert cfg["keyword_segment"]["bioplastic"] == "unspecified"
    known = set(cfg["segments"]) | {"unspecified"}
    assert set(cfg["keyword_segment"].values()) <= known       # no segment the landscape does not know


def test_a_mapped_term_must_be_a_keyword():
    cfg = {"keywords": ["lactide"], "keyword_segments": {"pla_polyhydroxy_acids": ["lactid"]}}
    with pytest.raises(ValueError):
        keyword_segment(cfg)
