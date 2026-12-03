import pytest

import fetch_coords as fc


def r(label, qid=None, ee=None, subtype="imperial"):
    return {"subtype": subtype, "territory_norm": label, "territory_qid": qid,
            "territory_period": {"ee_qid": ee} if ee else None}


def test_collect_prefers_own_qid():
    assert fc.collect_territories([r("Jamaica", "Q766", "Q9")]) == {"Jamaica": "Q766"}


def test_collect_falls_back_to_most_common_ee_qid():
    recs = [r("Virginia", ee="Q2"), r("Virginia", ee="Q1"), r("Virginia", ee="Q1")]
    assert fc.collect_territories(recs) == {"Virginia": "Q1"}


def test_collect_keeps_territories_with_no_qid():
    assert fc.collect_territories([r("Minorca")]) == {"Minorca": None}


def test_collect_ignores_other_subtypes_and_blank_territories():
    assert fc.collect_territories([r("Malta", "Q233", subtype="honour_order"), r(None, "Q1")]) == {}


def test_parse_point():
    assert fc.parse_point("Point(-77.5 18.25)") == (18.25, -77.5)
    assert fc.parse_point("not a point") is None


def test_parse_sparql_first_sorted_point_wins():
    res = {"results": {"bindings": [
        {"item": {"value": "http://www.wikidata.org/entity/Q766"}, "coord": {"value": "Point(-76.8 18.0)"}},
        {"item": {"value": "http://www.wikidata.org/entity/Q766"}, "coord": {"value": "Point(-77.3 17.9)"}},
    ]}}
    assert fc.parse_sparql(res) == {"Q766": (17.9, -77.3)}


def test_sparql_query_lists_values_sorted():
    assert "VALUES ?item { wd:Q1 wd:Q2 }" in fc.sparql_query(["Q2", "Q1"])


def test_sparql_query_rejects_bad_qids():
    with pytest.raises(ValueError):
        fc.sparql_query(["Q1", "Q1 } DROP"])


def test_merge_keeps_manual_rows_and_marks_missing():
    manual = {"label": "Minorca", "qid": "", "lat": "39.8885", "lon": "4.2658", "source": "manual",
              "note": "capital: Mahón"}
    rows = fc.merge({"Minorca": manual}, {"Jamaica": "Q766", "Minorca": None, "Virginia": "Q5"},
                    {"Q766": (18.0, -77.0)})
    assert rows == [
        {"label": "Jamaica", "qid": "Q766", "lat": "18.0000", "lon": "-77.0000", "source": "wikidata", "note": ""},
        manual,
        {"label": "Virginia", "qid": "Q5", "lat": "", "lon": "", "source": "missing",
         "note": "no coordinate location (P625) on this QID"},
    ]


def test_merge_no_qid_note():
    assert fc.merge({}, {"Minorca": None}, {})[0]["note"] == "no QID"


def test_csv_round_trip(tmp_path):
    path = tmp_path / "coords.csv"
    rows = fc.merge({}, {"Jamaica": "Q766"}, {"Q766": (18.0, -77.0)})
    fc.write_csv(path, rows)
    assert fc.read_csv(path) == {"Jamaica": rows[0]}
    assert fc.read_csv(tmp_path / "absent.csv") == {}


def test_fallback_labels():
    recs = [r("Jamaica", "Q766", "Q9"), r("Virginia", ee="Q1"), r("Minorca")]
    assert fc.fallback_labels(recs) == {"Virginia", "Minorca"}


def test_merge_notes_fallback_qid():
    rows = fc.merge({}, {"Jamaica": "Q766", "Virginia": "Q1"}, {"Q766": (1.0, 2.0), "Q1": (3.0, 4.0)},
                    fallback={"Virginia"})
    assert {x["label"]: x["note"] for x in rows} == {"Jamaica": "", "Virginia": "via territorial-evolution QID Q1"}


def test_merge_warns_about_dropped_rows(capsys):
    manual = {"label": "Gone", "qid": "", "lat": "1.0000", "lon": "2.0000", "source": "manual", "note": "capital: X"}
    old = {"label": "Old", "qid": "Q1", "lat": "1.0000", "lon": "2.0000", "source": "wikidata", "note": ""}
    rows = fc.merge({"Gone": manual, "Old": old}, {"Jamaica": "Q766"}, {"Q766": (1.0, 2.0)})
    err = capsys.readouterr().err
    assert "'Gone'" in err and "'Old'" in err
    assert [x["label"] for x in rows] == ["Jamaica"]
