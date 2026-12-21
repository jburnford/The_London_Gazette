import csv
from pathlib import Path

import pytest

from reading import sites

FIXTURE = Path(__file__).parent / "fixtures" / "ocr_11"


def test_constants():
    assert sites.LAST_YEAR == 1925
    assert sites.HUB == "The_London_Gazette"
    assert sites.SITE_PREFIX == "the_london_gazette"
    assert sites.SEARCH_SUFFIX == "_search"
    assert sites.PERIODS[0] == (1665, 1799) and sites.PERIODS[-1] == (1910, 1925)
    assert len(sites.PERIODS) == 9


@pytest.mark.parametrize("year,site", [
    (1665, "the_london_gazette_1665_1799"), (1799, "the_london_gazette_1665_1799"),
    (1800, "the_london_gazette_1800_1839"), (1839, "the_london_gazette_1800_1839"),
    (1840, "the_london_gazette_1840_1859"), (1859, "the_london_gazette_1840_1859"),
    (1860, "the_london_gazette_1860_1869"), (1869, "the_london_gazette_1860_1869"),
    (1870, "the_london_gazette_1870_1879"), (1909, "the_london_gazette_1900_1909"),
    (1910, "the_london_gazette_1910_1925"), (1925, "the_london_gazette_1910_1925"),
])
def test_period_site_boundaries(year, site):
    assert sites.period_site(year) == site


@pytest.mark.parametrize("year", [1664, 1926])
def test_period_site_outside(year):
    with pytest.raises(ValueError):
        sites.period_site(year)


def test_issue_url():
    assert sites.issue_url(21059, 1850) == "/the_london_gazette_1840_1859/issues/21059.html"


def test_load_manifest_filters_sorts_types():
    rows = sites.load_manifest(FIXTURE)
    assert [r["issue"] for r in rows] == [1, 1486, 15095, 15219, 22215, 22342, 33008]
    assert all(r["year"] <= 1925 for r in rows)
    r = rows[0]
    assert isinstance(r["issue"], int) and isinstance(r["year"], int)
    for k in ("scan_pages", "last_printed_page", "md_bytes"):
        assert isinstance(r[k], int)
    assert r["title"] == "The Oxford Gazette, no. 1"
    assert isinstance(r["date_note"], str) and r["date_note"] == ""
    assert rows[1]["date_note"].startswith("date as printed")
    assert r["site"] == "the_london_gazette_1665_1799"
    assert r["url"] == "/the_london_gazette_1665_1799/issues/1.html"
    assert rows[-1]["site"] == "the_london_gazette_1910_1925"


def _copy_with(tmp_path, mutate):
    dst = tmp_path / "ocr_11"
    (dst / "manifest").mkdir(parents=True)
    with open(FIXTURE / "manifest/issues.tsv", newline="") as f:
        rd = csv.DictReader(f, delimiter="\t")
        names, rows = rd.fieldnames, list(rd)
    rows = mutate(rows)
    with open(dst / "manifest/issues.tsv", "w", newline="") as f:
        w = csv.DictWriter(f, names, delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    return dst


def test_load_manifest_year_outside_periods(tmp_path):
    def m(rows):
        rows[0]["year"] = "1600"
        return rows
    with pytest.raises(ValueError, match="1"):
        sites.load_manifest(_copy_with(tmp_path, m))


def test_load_manifest_duplicate_issue(tmp_path):
    def m(rows):
        rows[2]["issue"] = rows[1]["issue"]
        return rows
    with pytest.raises(ValueError, match="1486"):
        sites.load_manifest(_copy_with(tmp_path, m))


def test_neighbours_cross_period_boundary():
    rows = sites.load_manifest(FIXTURE)
    nb = sites.neighbours(rows)
    prev, nxt = nb[15095]
    assert prev["issue"] == 1486
    assert nxt["issue"] == 15219
    assert nb[15095][1]["site"] == "the_london_gazette_1800_1839"
    assert nb[1][0] is None
    assert nb[33008][1] is None


def test_period_rows_groups_by_site():
    rows = sites.load_manifest(FIXTURE)
    g = sites.period_rows(rows)
    assert list(g) == [sites.period_site(a) for a, _ in sites.PERIODS]
    assert [r["issue"] for r in g["the_london_gazette_1665_1799"]] == [1, 1486, 15095]
    assert g["the_london_gazette_1870_1879"] == []
