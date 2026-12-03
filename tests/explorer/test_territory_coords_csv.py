import csv

import fetch_coords as fc

with open(fc.OUT, newline="", encoding="utf-8") as f:
    ROWS = list(csv.DictReader(f))


def test_row_count():
    assert len(ROWS) == 134


def test_labels_unique():
    labels = [r["label"] for r in ROWS]
    assert len(labels) == len(set(labels))


def test_coordinates_are_valid_floats():
    for r in ROWS:
        assert -90 <= float(r["lat"]) <= 90, r["label"]
        assert -180 <= float(r["lon"]) <= 180, r["label"]


def test_no_missing_rows():
    assert [r["label"] for r in ROWS if r["source"] == "missing"] == []


def test_sources_are_known():
    assert {r["source"] for r in ROWS} <= {"wikidata", "manual"}


def test_manual_rows_have_notes():
    assert [r["label"] for r in ROWS if r["source"] == "manual" and not r["note"].strip()] == []
