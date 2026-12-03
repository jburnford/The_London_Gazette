import csv
import gzip
import json

import pytest

import build_data as bd


def rec(rid, subtype="imperial", terr="Jamaica", dateline="1850-03-04", pub="9 March 1850", kind="appoint",
        period=None):
    return {"record_id": rid, "subtype": subtype, "territory_norm": terr, "territory": terr or "Liverpool",
            "dateline_date": dateline, "pub_date": pub, "appointment_kind": kind,
            "appointee": {"name": f"Name {rid}"}, "office": "Governor", "issue": 21000,
            "notice_id": rid.split("#")[0], "evidence": f"Evidence {rid}", "predecessor": None,
            "parser_version": "colonial-1.0", "territory_period": period}


COORDS = {
    "Jamaica": {"label": "Jamaica", "qid": "Q766", "lat": "18.0", "lon": "-77.0", "source": "wikidata", "note": ""},
    "Virginia": {"label": "Virginia", "qid": "", "lat": "", "lon": "", "source": "missing", "note": "no QID"},
}


def sample():
    records = [
        rec("2-5#0", dateline="1861-05-01",
            period={"ee_name": "Colony of Jamaica", "ee_years": "1655-1962", "ee_qid": "Q1"}),
        rec("1-1#0"),
        rec("3-9#0", subtype="foreign_consular", terr=None, dateline=None, pub="1 June 1850", kind="approve"),
        rec("4-2#0", subtype="honour_order"),
    ]
    return records, {"2-5#0": "strong-kgdup", "1-1#0": "possible"}


def test_pub_iso():
    assert bd.pub_iso("9 March 1850") == "1850-03-09"


def test_record_date_prefers_dateline():
    assert bd.record_date(rec("1-1#0")) == ("1850-03-04", 1850, "dateline")


def test_record_date_falls_back_to_issue_date():
    assert bd.record_date(rec("1-1#0", dateline=None, pub="2 January 1861")) == ("1861-01-02", 1861, "published")


def test_build_columns_and_codes():
    out = bd.build(*sample(), COORDS, "v2.2", "2026-12-03")
    rj = out["records.json"]
    assert rj["id"] == ["1-1#0", "3-9#0", "2-5#0"]          # date order; honours excluded
    assert rj["codes"] == {"subtype": ["imperial", "foreign_consular"], "kind": ["appoint", "approve"],
                           "basis": ["dateline", "published"], "link": ["linked", "possible", "unlinked"]}
    assert rj["subtype"] == [0, 1, 0]
    assert rj["kind"] == [0, 1, 0]
    assert rj["basis"] == [0, 1, 0]
    assert rj["terr"] == [0, -1, 0]
    assert rj["terr_printed"] == ["Jamaica", "Liverpool", "Jamaica"]
    assert rj["link"] == [1, -1, 0]                          # possible, consular, linked (kgdup)
    assert rj["year"] == [1850, 1850, 1861]
    assert rj["date"] == ["1850-03-04", "1850-06-01", "1861-05-01"]
    assert rj["name"][0] == "Name 1-1#0" and rj["office"][0] == "Governor"
    assert out["territories.json"] == [{"label": "Jamaica", "qid": "Q766", "lat": 18.0, "lon": -77.0}]


def test_build_splits_evidence_by_decade():
    out = bd.build(*sample(), COORDS, "v2.2", "2026-12-03")
    assert sorted(k for k in out if k.startswith("evidence_")) == ["evidence_1850.json", "evidence_1860.json"]
    assert out["evidence_1860.json"]["2-5#0"] == {"evidence": "Evidence 2-5#0", "predecessor": None,
                                                  "issue": 21000, "notice_id": "2-5",
                                                  "period": "Colony of Jamaica (1655-1962)"}
    assert out["evidence_1850.json"]["3-9#0"]["period"] is None


def test_build_meta():
    meta = bd.build(*sample(), COORDS, "v2.2", "2026-12-03")["meta.json"]
    assert meta == {"built": "2026-12-03", "parser_versions": ["colonial-1.0"], "linker_version": "v2.2",
                    "counts": {"imperial": 2, "foreign_consular": 1}, "years": [1850, 1861],
                    "decades": [1850, 1860]}


def test_null_coordinates_are_allowed():
    out = bd.build([rec("1-1#0", terr="Virginia")], {"1-1#0": "unlinked"}, COORDS, "v2.2", "x")
    assert out["territories.json"] == [{"label": "Virginia", "qid": None, "lat": None, "lon": None}]
    assert out["records.json"]["link"] == [2]


def test_territory_missing_from_coords_fails():
    with pytest.raises(bd.BuildError, match="Ceylon"):
        bd.build([rec("1-1#0", terr="Ceylon")], {"1-1#0": "strong"}, COORDS, "v2.2", "x")


def test_imperial_record_without_link_fails():
    with pytest.raises(bd.BuildError, match="1-1#0"):
        bd.build([rec("1-1#0")], {}, COORDS, "v2.2", "x")


def test_check_passes_on_good_build():
    records, links = sample()
    bd.check(bd.build(records, links, COORDS, "v2.2", "x"), records)


def test_check_catches_count_mismatch():
    records, links = sample()
    out = bd.build(records, links, COORDS, "v2.2", "x")
    with pytest.raises(bd.BuildError, match="counts"):
        bd.check(out, records + [rec("9-9#0")])


def test_check_catches_duplicate_ids():
    records, links = sample()
    out = bd.build(records, links, COORDS, "v2.2", "x")
    out["records.json"]["id"][1] = out["records.json"]["id"][0]
    with pytest.raises(bd.BuildError, match="duplicate"):
        bd.check(out, records)


def write_inputs(tmp_path, records, links):
    src = tmp_path / "src"
    src.mkdir()
    with gzip.open(src / "colonial_appointments.jsonl.gz", "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in records)
    with gzip.open(src / "ickg_links.jsonl.gz", "wt", encoding="utf-8") as f:
        f.writelines(json.dumps({"record_id": k, "status": v, "links": []}) + "\n" for k, v in links.items())
    coords = tmp_path / "coords.csv"
    with open(coords, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["label", "qid", "lat", "lon", "source", "note"])
        w.writeheader()
        w.writerows(COORDS.values())
    out = tmp_path / "out"
    out.mkdir()
    return src, coords, out


def test_main_writes_files_and_removes_stale_evidence(tmp_path, monkeypatch):
    src, coords, out = write_inputs(tmp_path, *sample())
    (out / "evidence_1700.json").write_text("{}")
    monkeypatch.setattr(bd, "SRC", src)
    monkeypatch.setattr(bd, "COORDS", coords)
    assert bd.main(["--linker-version", "v2.2", "--out", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["evidence_1850.json", "evidence_1860.json", "meta.json",
                                                     "records.json", "territories.json"]
    assert json.loads((out / "meta.json").read_text(encoding="utf-8"))["linker_version"] == "v2.2"


def test_main_fails_without_writing(tmp_path, monkeypatch):
    src, coords, out = write_inputs(tmp_path, [rec("1-1#0", terr="Ceylon")], {"1-1#0": "strong"})
    monkeypatch.setattr(bd, "SRC", src)
    monkeypatch.setattr(bd, "COORDS", coords)
    assert bd.main(["--linker-version", "v2.2", "--out", str(out)]) == 1
    assert list(out.iterdir()) == []
