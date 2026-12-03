import csv
import gzip
import json
from pathlib import Path

import pytest

import build_data as bd


def rec(rid, subtype="imperial", terr="Jamaica", dateline="1850-03-04", pub="9 March 1850", kind="appoint",
        period=None):
    return {"record_id": rid, "subtype": subtype, "territory_norm": terr, "territory": terr or "Liverpool",
            "dateline_date": dateline, "pub_date": pub, "appointment_kind": kind,
            "appointee": {"name": f"Name {rid}"}, "office": "Governor", "issue": 21000,
            "notice_id": rid.split("#")[0], "evidence": f"Evidence {rid}", "predecessor": None,
            "parser_version": "colonial-1.0", "territory_period": period,
            "territory_qid": "Q766" if terr == "Jamaica" else None}


COORDS = {
    "Jamaica": {"label": "Jamaica", "qid": "Q766", "lat": "18.0", "lon": "-77.0", "source": "wikidata", "note": ""},
    "Virginia": {"label": "Virginia", "qid": "", "lat": "", "lon": "", "source": "missing", "note": "no QID"},
}


@pytest.fixture(autouse=True)
def small_issue_index(tmp_path, monkeypatch):
    """main() reads issues.csv; give it a two-issue index that covers the sample records."""
    path = tmp_path / "issues.csv"
    path.write_text("issue,date,pages,file_size,filename\n"
                    "21000,9 March 1850,400,1,gazette_021000.pdf\n20999,5 March 1850,380,1,gazette_020999.pdf\n",
                    encoding="utf-8")
    monkeypatch.setattr(bd, "ISSUES", path)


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
    assert sorted(p.name for p in out.iterdir()) == ["evidence_1850.json", "evidence_1860.json", "issues.json",
                                                     "meta.json", "records.json", "territories.json"]
    assert json.loads((out / "meta.json").read_text(encoding="utf-8"))["linker_version"] == "v2.2"


def test_main_rejects_conflicting_linker_version(tmp_path, monkeypatch):
    src, coords, out = write_inputs(tmp_path, *sample())
    path = src / "ickg_links.jsonl.gz"
    rows = bd.read_jsonl(path)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(dict(row, linker_version="v2.3")) + "\n")
    monkeypatch.setattr(bd, "SRC", src)
    monkeypatch.setattr(bd, "COORDS", coords)
    assert bd.main(["--linker-version", "v2.2", "--out", str(out)]) == 1
    assert list(out.iterdir()) == []


def test_main_fails_without_writing(tmp_path, monkeypatch):
    src, coords, out = write_inputs(tmp_path, [rec("1-1#0", terr="Ceylon")], {"1-1#0": "strong"})
    monkeypatch.setattr(bd, "SRC", src)
    monkeypatch.setattr(bd, "COORDS", coords)
    assert bd.main(["--linker-version", "v2.2", "--out", str(out)]) == 1
    assert list(out.iterdir()) == []


# --- review fixes ---

def test_status_mapping():
    recs = [rec("1-1#0"), rec("1-2#0"), rec("1-3#0")]
    out = bd.build(recs, {"1-1#0": "strong", "1-2#0": "strong-ambiguous", "1-3#0": "unlinked"}, COORDS, "v", "x")
    assert out["records.json"]["link"] == [0, 1, 2]


def test_unknown_link_status_fails():
    with pytest.raises(bd.BuildError, match="1-1#0.*bogus"):
        bd.build([rec("1-1#0")], {"1-1#0": "bogus"}, COORDS, "v", "x")


@pytest.mark.parametrize("pub", ["garbage", "31 Foo 1850", "31 February 1850", None, ""])
def test_bad_pub_date_fails(pub):
    with pytest.raises(bd.BuildError, match="1-1#0"):
        bd.build([rec("1-1#0", dateline=None, pub=pub)], {"1-1#0": "strong"}, COORDS, "v", "x")


@pytest.mark.parametrize("dl", ["1850", "1850-13-01", "garbage", "1850-3-4"])
def test_bad_dateline_fails(dl):
    with pytest.raises(bd.BuildError, match="1-1#0"):
        bd.build([rec("1-1#0", dateline=dl)], {"1-1#0": "strong"}, COORDS, "v", "x")


def test_period_without_years():
    r = rec("1-1#0", period={"ee_name": "Colony of Jamaica"})
    out = bd.build([r], {"1-1#0": "strong"}, COORDS, "v", "x")
    assert out["evidence_1850.json"]["1-1#0"]["period"] == "Colony of Jamaica"


def test_open_ended_period_reads_from():
    r = rec("1-1#0", period={"ee_name": "Bermuda", "ee_years": "1609-None"})
    out = bd.build([r], {"1-1#0": "strong"}, COORDS, "v", "x")
    assert out["evidence_1850.json"]["1-1#0"]["period"] == "Bermuda (from 1609)"
    assert bd.period_text({"ee_name": "X", "ee_years": "None-1900"}, 1850) == ("X (to 1900)", False)


def test_period_not_covering_the_year_is_dropped_and_counted():
    from collections import Counter
    r = rec("1-1#0", period={"ee_name": "Singapore", "ee_years": "1965-None"})
    ok = rec("1-2#0", period={"ee_name": "Colony of Jamaica", "ee_years": "1655-1962"})
    dropped = Counter()
    out = bd.build([r, ok], {"1-1#0": "strong", "1-2#0": "strong"}, COORDS, "v", "x", dropped)
    assert out["evidence_1850.json"]["1-1#0"]["period"] is None
    assert out["evidence_1850.json"]["1-2#0"]["period"] == "Colony of Jamaica (1655-1962)"
    assert dropped == {"Singapore": 1}


def test_null_territory_and_null_norm():
    recs = [rec("1-1#0", terr=None, subtype="foreign_consular"), rec("1-2#0")]
    recs[1]["territory_norm"] = None
    out = bd.build(recs, {"1-2#0": "strong"}, COORDS, "v", "x")
    rj = out["records.json"]
    recs[0]["territory"] = None
    out = bd.build(recs, {"1-2#0": "strong"}, COORDS, "v", "x")
    assert out["records.json"]["terr_printed"][0] is None
    assert rj["terr"] == [-1, -1]
    assert rj["terr_printed"][1] == "Jamaica"


def test_territory_qid_comes_from_records():
    recs = [rec("1-1#0"), rec("1-2#0"), rec("1-3#0"), rec("1-4#0")]
    for r, q in zip(recs, ["Q9", "Q3", "Q3", "Q9"]):  # tie: sorted first wins
        r["territory_qid"] = q
    recs.append(rec("1-5#0", terr="Virginia"))  # no territory_qid on any record: null, not the CSV's value
    coords = {**COORDS, "Virginia": {**COORDS["Virginia"], "lat": "37", "lon": "-78", "qid": "Q1"}}
    links = {r["record_id"]: "strong" for r in recs}
    out = bd.build(recs, links, coords, "v", "x")
    by = {t["label"]: t["qid"] for t in out["territories.json"]}
    assert by == {"Jamaica": "Q3", "Virginia": None}


@pytest.mark.parametrize("field", ["name", "office"])
def test_non_string_name_or_office_fails(field):
    r = rec("1-1#0")
    if field == "name":
        r["appointee"]["name"] = None
    else:
        r["office"] = None
    with pytest.raises(bd.BuildError, match="1-1#0"):
        bd.build([r], {"1-1#0": "strong"}, COORDS, "v", "x")


def test_build_is_deterministic():
    records, links = sample()
    a = bd.build(records, links, COORDS, "v", "x")
    b = bd.build(list(reversed(records)), links, COORDS, "v", "x")
    assert json.dumps(a) == json.dumps(b)


def _corrupt_terr(o): o["records.json"]["terr"][0] = 5
def _corrupt_kind(o): o["records.json"]["kind"][0] = 9
def _corrupt_basis(o): o["records.json"]["basis"][0] = 9
def _corrupt_subtype(o): o["records.json"]["subtype"][0] = 9
def _corrupt_link_range(o): o["records.json"]["link"][0] = 7
def _corrupt_link_consular(o): o["records.json"]["link"][1] = 0
def _corrupt_link_imperial(o): o["records.json"]["link"][0] = -1
def _corrupt_year(o): o["records.json"]["year"][0] = 1999
def _corrupt_order(o): o["records.json"]["date"][0] = "1999-01-01"
def _corrupt_evidence(o): del o["evidence_1850.json"]["1-1#0"]


@pytest.mark.parametrize("corrupt", [_corrupt_terr, _corrupt_kind, _corrupt_basis, _corrupt_subtype,
                                     _corrupt_link_range, _corrupt_link_consular, _corrupt_link_imperial,
                                     _corrupt_year, _corrupt_order, _corrupt_evidence])
def test_check_catches_corruption(corrupt):
    records, links = sample()
    out = bd.build(records, links, COORDS, "v", "x")
    corrupt(out)
    with pytest.raises(bd.BuildError):
        bd.check(out, records)


def test_main_check_failure_writes_nothing(tmp_path, monkeypatch):
    src, coords, out = write_inputs(tmp_path, *sample())
    monkeypatch.setattr(bd, "SRC", src)
    monkeypatch.setattr(bd, "COORDS", coords)

    def bad(outputs, records):
        raise bd.BuildError("boom")
    monkeypatch.setattr(bd, "check", bad)
    assert bd.main(["--linker-version", "v", "--out", str(out)]) == 1
    assert list(out.iterdir()) == []


def test_main_is_atomic_when_a_write_fails(tmp_path, monkeypatch):
    src, coords, out = write_inputs(tmp_path, *sample())
    (out / "meta.json").write_text("old")
    (out / "evidence_1700.json").write_text("old")
    monkeypatch.setattr(bd, "SRC", src)
    monkeypatch.setattr(bd, "COORDS", coords)
    real = Path.write_text
    calls = []

    def flaky(self, *a, **k):
        calls.append(self.name)
        if len(calls) == 3:
            raise OSError("disk full")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "write_text", flaky)
    with pytest.raises(OSError):
        bd.main(["--linker-version", "v", "--out", str(out)])
    monkeypatch.setattr(Path, "write_text", real)
    assert sorted(p.name for p in out.iterdir()) == ["evidence_1700.json", "meta.json"]
    assert (out / "meta.json").read_text() == "old"
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".build_data_")] == []


def test_date_warnings(tmp_path, monkeypatch, capsys):
    recs = [rec("1-1#0", dateline="1850-03-04", pub="9 March 1853"), rec("1-2#0")]
    assert bd.date_warnings(recs) == ["1-1#0"]


# --- issue archive ---

def issue_row(issue, date, pages="10"):
    return {"issue": str(issue), "date": date, "pages": pages, "file_size": "1", "filename": "x.pdf"}


def test_build_issues_columns_sorted_with_record_counts():
    rows = [issue_row(21001, "12 March 1850"), issue_row(21000, "9 March 1850", "400")]
    recs = [rec("a#0"), rec("b#0"), rec("c#0", subtype="honours")]
    out = bd.build_issues(rows, recs)
    assert out == {"issue": [21000, 21001], "date": ["1850-03-09", "1850-03-12"], "pages": [400, 10], "n": [2, 0]}


def test_build_issues_applies_date_fix():
    out = bd.build_issues([issue_row(40511, "14 June 1995")], [])
    assert out["date"] == ["1955-06-14"]


@pytest.mark.parametrize("rows", [
    [issue_row(21000, "9 March 1850"), issue_row(21000, "9 March 1850")],
    [issue_row(21000, "31 February 1850")],
    [issue_row("x", "9 March 1850")],
])
def test_build_issues_rejects_bad_index(rows):
    with pytest.raises(bd.BuildError):
        bd.build_issues(rows, [])


def test_build_issues_rejects_record_issue_missing_from_index():
    with pytest.raises(bd.BuildError, match="not in issues.csv"):
        bd.build_issues([issue_row(1, "7 November 1665")], [rec("a#0")])


def test_real_issue_index_builds():
    with open(bd.ROOT / "data/issues/issues.csv", newline="", encoding="utf-8") as f:
        out = bd.build_issues(list(csv.DictReader(f)), [])
    assert len(out["issue"]) == 32279
    assert all("1665" <= d[:4] <= "1960" for d in out["date"])
