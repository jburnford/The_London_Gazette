import csv
import gzip
import json
from pathlib import Path

import pytest

from reading import business_site as B

FIX = Path(__file__).parent / "fixtures" / "ocr_11"
SITE = "the_london_gazette_firms"


def tsv(path, cols, rows):
    with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


@pytest.fixture
def tables(tmp_path):
    fd, cd = tmp_path / "firms", tmp_path / "companies"
    fd.mkdir()
    cd.mkdir()
    tsv(fd / "firms.tsv.gz", ["firm_id", "n_notices", "n_printings", "first_year", "last_year", "town", "london",
                              "styles", "partners", "trades", "streets", "notices"],
        [["firm_lg22215_10", "2", "0", "1859", "1860", "", "yes", "Smith and Co (1859–1860)",
          "John Smith (1859–1860) | Ann Jones (1859)", "Drapers (1859)", "Cheapside (1859)", ""],
         ["firm_lg22342_99", "1", "0", "1860", "1860", "leeds", "no", "", "Tom Hall (1860)", "", "", ""]])
    tsv(fd / "firm_notices.tsv.gz", ["notice_id", "firm_id", "printing_of", "joined_by", "year", "date", "style",
                                     "style_key", "partners", "trade", "address", "street_key", "town_key", "london",
                                     "retiring", "continuing", "source_url"],
        [["lg22215_10", "firm_lg22215_10", "", "", "1859", "4 January 1859", "Smith and Co", "smith and co",
          "John Smith; Ann Jones", "Drapers", "Cheapside", "", "", "yes", "Ann Jones", "", ""],
         ["lg22342_20", "firm_lg22215_10", "", "style", "1860", "3 January 1860", "Smith and Co", "smith and co",
          "John Smith; Peter Brown", "Drapers", "Cheapside", "", "", "yes", "", "", ""],
         ["lg22342_99", "firm_lg22342_99", "", "", "1860", "3 January 1860", "", "", "Tom Hall", "", "", "", "",
          "no", "", "", ""]])
    tsv(fd / "lg_partnership_records.tsv.gz", ["notice_id", "text"],
        [["lg22215_10", "NOTICE is hereby given, that the Partnership between John Smith and Ann Jones, Drapers, is dissolved."],
         ["lg22342_20", "NOTICE is hereby given, that the Partnership between John Smith and Peter Brown is dissolved."],
         ["lg22342_99", "Tom Hall."]])
    tsv(fd / "notice_trades.tsv.gz", ["notice_id", "year", "london", "trade_printed", "heading"],
        [["lg22215_10", "1859", "yes", "Drapers", "draper"]])
    tsv(cd / "companies.tsv.gz", ["company_id", "name", "key", "n_notices", "first_year", "last_year", "kinds", "names"],
        [["co22215-5", "Anfield Land Company Limited", "anfield land company", "2", "1859", "1925",
          "Petition 1; Final meeting 1", "Anfield Land Company Limited (1) | ANFIELD LAND COMPANY Limited (1)"],
         ["co22342-7", "One Notice Limited", "one notice", "1", "1860", "1860", "Notice 1", "One Notice Limited (1)"]])
    tsv(cd / "company_notices.tsv.gz", ["notice_id", "company_id", "issue", "date", "iso", "year", "site", "kind",
                                        "name", "how", "text"],
        [["22215-5", "co22215-5", "22215", "4 January 1859", "1859-01-04", "1859", "", "Petition",
          "Anfield Land Company Limited", "acts", "In the Matter of the Anfield Land Company Limited. A petition"],
         ["33008-9", "co22215-5", "33008", "2 January 1925", "1925-01-02", "1925", "", "Final meeting",
          "ANFIELD LAND COMPANY Limited", "before-head", "NOTICE is hereby given <script>x</script>"],
         ["22342-7", "co22342-7", "22342", "3 January 1860", "1860-01-03", "1860", "", "Notice",
          "One Notice Limited", "acts", "x"]])
    return fd, cd


@pytest.fixture
def built(tables, tmp_path):
    fd, cd = tables
    out = tmp_path / "out"
    assert B.main(["--firms", str(fd), "--companies", str(cd), "--ocr-root", str(FIX), "--out", str(out)]) == 0
    return out / SITE


def test_pages_only_for_two_or_more_notices(built):
    assert sorted(p.name for p in (built / "firm").iterdir()) == ["firm_lg22215_10.html"]
    assert sorted(p.name for p in (built / "company").iterdir()) == ["co22215-5.html"]
    for f in ["index.html", "404.html", ".nojekyll", "firms.html", "companies.html", "firms.json", "companies.json"]:
        assert (built / f).is_file(), f


def test_firm_page_links_each_notice_to_its_issue_at_the_partner(built):
    page = (built / "firm" / "firm_lg22215_10.html").read_text()
    assert "<h1>Smith and Co</h1>" in page
    assert 'href="/the_london_gazette_1840_1859/issues/22215.html#:~:text=John%20Smith"' in page
    assert 'href="/the_london_gazette_1860_1869/issues/22342.html#:~:text=John%20Smith"' in page
    assert "https://jimclifford.ca/the_economist/firm/firm_lg22215_10.html" in page
    assert 'class="on" aria-current="page" aria-label="Firms"' in page
    assert "Drapers" in page and "retiring: Ann Jones" in page


def test_company_page_escapes_the_text_and_marks_a_name_from_the_heading(built):
    page = (built / "company" / "co22215-5.html").read_text()
    assert "<h1>Anfield Land Company Limited</h1>" in page
    assert "&lt;script&gt;" in page and "<script>x" not in page
    assert "name from the heading above it" in page
    assert "#:~:text=Anfield%20Land%20Company%20Limited" in page
    assert 'href="/the_london_gazette_1910_1925/issues/33008.html#:~:text=ANFIELD%20LAND%20COMPANY%20Limited"' in page
    assert "Printed as</h2>" in page


def test_ranked_lists_and_their_data(built):
    d = json.loads((built / "firms.json").read_text())
    assert d["base"] == "/the_london_gazette_firms/firm/"
    assert d["rows"] == [["firm_lg22215_10", "Smith and Co", 2, 1859, 1860, "London"]]
    c = json.loads((built / "companies.json").read_text())
    assert c["rows"][0][:5] == ["co22215-5", "Anfield Land Company Limited", 2, 1859, 1925]
    page = (built / "companies.html").read_text()
    assert '<a href="/the_london_gazette_firms/company/co22215-5.html">Anfield Land Company Limited</a>' in page
    assert '<option value="1920">1920s</option>' in page and "/The_London_Gazette/assets/rank.js" in page


def test_fragment_encodes_what_text_fragments_reserve():
    assert B.fragment("Smith-Jones, & Co") == "#:~:text=Smith%2DJones%2C%20%26%20Co"
    assert B.fragment("ab") == ""


def test_rebuild_keeps_the_repository(tables, tmp_path):
    fd, cd = tables
    out = tmp_path / "out"
    args = ["--firms", str(fd), "--companies", str(cd), "--ocr-root", str(FIX), "--out", str(out)]
    assert B.main(args) == 0
    (out / SITE / ".git").mkdir()
    assert B.main(args) == 0
    assert (out / SITE / ".git").is_dir()
