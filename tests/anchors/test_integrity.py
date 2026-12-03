import gzip
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ANCHORS = Path(__file__).resolve().parents[2] / "kg" / "anchors"
sys.path.insert(0, str(ANCHORS))
from parse_colonial import parse_notice
import resolve_territory
from run_colonial import run


def test_list_evidence_uses_printed_heading_and_name():
    notices = json.loads((ANCHORS / "eval/dev_notices.json").read_text())
    notice = next(n for n in notices if n["id"] == "21510-21212")
    record = next(r for r in parse_notice(notice) if r["record_id"] == "21510-21212#5")
    assert record["evidence"] == notice["text"][record["evidence_start"]:record["evidence_end"]]
    assert "gentlemen to be Members" in record["evidence"]
    assert "Hugh Culling Eardley Childers" in record["evidence"]


def test_territory_does_not_match_a_word_inside_another_place(monkeypatch):
    row = {"id": "south_georgia", "names": {"south georgia"}, "qid": None,
           "y0": 1775, "y1": None, "type": "Dependency", "label": "South Georgia"}
    monkeypatch.setattr(resolve_territory, "ROWS", [row])
    assert resolve_territory.resolve("Georgia", "Georgia (colony)", None, "1824-02-10") is None
    assert resolve_territory.resolve("South Georgia", None, None, "1824-02-10")["colony_id"] == row["id"]


def test_rebuild_preserves_existing_output_on_input_failure(tmp_path):
    source = tmp_path / "notices"
    source.mkdir()
    out = tmp_path / "anchors"
    out.mkdir()
    target = out / "colonial_appointments.jsonl"
    target.write_bytes(b"existing release\n")
    with pytest.raises(SystemExit, match="No notice shards"):
        run(source, out)
    assert target.read_bytes() == b"existing release\n"
    with gzip.open(source / "notices_1850.jsonl.gz", "wt") as f:
        f.write("incomplete JSON")
    with pytest.raises(SystemExit, match="missing shards"):
        run(source, out)
    for year in range(1660, 1961, 10):
        if year != 1850:
            with gzip.open(source / f"notices_{year}.jsonl.gz", "wt") as f:
                f.write('{"kind": "table"}\n')
    with pytest.raises(json.JSONDecodeError):
        run(source, out)
    assert list(out.iterdir()) == [target]
    assert target.read_bytes() == b"existing release\n"


def test_merge_checks_each_duplicate_person_and_its_link_version(tmp_path):
    # Only this link table is needed to decide whether a specific KG event is attested.
    for corpus in ["kg", "iol"]:
        graph = tmp_path / corpus / "graph_stage3"
        graph.mkdir(parents=True)
        for name in ["persons", "career_facts"]:
            (graph / (name + ".jsonl")).touch()
    record = {"record_id": "1-0#0", "notice_id": "1-0", "issue": 1, "pub_date": "1 May 1898",
              "subtype": "imperial", "office": "Governor", "appointee": {"name": "John Smith"},
              "parser_version": "colonial-1.0", "territory_norm": None}
    (tmp_path / "colonial_appointments.jsonl").write_text(json.dumps(record) + "\n")
    first = {"person_id": "a", "corpus": "co", "evidence": [], "same_post_year": 1898,
             "same_post_seq": 8, "same_post_event": "Governor"}
    second = dict(first, person_id="b", same_post_year=None, same_post_seq=None)
    link = {"record_id": record["record_id"], "status": "strong-kgdup", "links": [first, second]}
    link_file = tmp_path / "ickg_links.jsonl"
    link_file.write_text(json.dumps(link) + "\n")
    (tmp_path / "review_kg_duplicates.csv").touch()
    out = tmp_path / "merged"
    env = dict(os.environ, GAZ_KG_DIR=str(tmp_path), GAZ_ANCHOR_DIR=str(tmp_path), GAZ_MERGE_DIR=str(out))
    cmd = [sys.executable, str(ANCHORS / "merge_into_ickg.py")]
    assert subprocess.run(cmd, env=env, capture_output=True).returncode != 0
    assert not out.exists()
    subprocess.run([*cmd, "--legacy-linker-version", "v2.2"], env=env, check=True)
    attest = json.loads((out / "gazette_attestations.jsonl").read_text())
    assert (attest["person_id"], attest["seq"]) == ("a", 8)
    assert json.loads((out / "gazette_career_facts.jsonl").read_text())["person_id"] == "b"
    assert {r["linker"] for r in map(json.loads, (out / "gazette_person_links.jsonl").read_text().splitlines())} == {"link_ickg v2.2"}
    link["linker_version"] = "v2.3"
    link_file.write_text(json.dumps(link) + "\n")
    subprocess.run(cmd, env=env, check=True)
    assert {r["linker"] for r in map(json.loads, (out / "gazette_person_links.jsonl").read_text().splitlines())} == {"link_ickg v2.3"}
