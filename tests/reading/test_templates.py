import gzip
from html.parser import HTMLParser
from pathlib import Path

from reading import templates as T
from reading.sites import load_manifest, neighbours, period_rows

FIXTURE = Path(__file__).parent / "fixtures" / "ocr_11"


def make_row(**kw):
    row = {"volume_id": "gazette_022342", "issue": 22342, "title": "The London Gazette, no. 22342",
           "date": "3 January 1860", "date_note": "", "year": 1860, "scan_pages": 4, "last_printed_page": 4,
           "source_url": "https://www.thegazette.co.uk/London/issue/22342",
           "text_path": "text/1860s/gazette_022342/gazette_022342.md.gz",
           "site": "the_london_gazette_1860_1869",
           "url": "/the_london_gazette_1860_1869/issues/22342.html"}
    row.update(kw)
    return row


PREV = make_row(issue=22341, title="The London Gazette, no. 22341", url="/the_london_gazette_1850_1859/issues/22341.html")
NEXT = make_row(issue=22343, title="The London Gazette, no. 22343", url="/the_london_gazette_1860_1869/issues/22343.html")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
        self.attrs = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        self.attrs.append((tag, d))
        for k in ("href", "src"):
            if k in d:
                self.urls.append(d[k])


def parsed(s):
    p = Links()
    p.feed(s)
    return p


def assert_links_ok(s):
    urls = parsed(s).urls
    assert urls
    for u in urls:
        assert (u.startswith("/") and not u.startswith("//")) or u.startswith("https://") or u.startswith("#"), u
        assert not u.startswith("http://")


def test_escaping_of_manifest_fields():
    row = make_row(title="No. <b>1</b>", date_note='"&<', source_url='https://x/?a=1&b="2"<',
                   text_path='text/<i>/x.md.gz')
    out = T.issue_page(row, "<p>fine</p>", None, None)
    assert "<b>1</b>" not in out and "No. &lt;b&gt;1&lt;/b&gt;" in out
    assert "&quot;&amp;&lt;" in out
    assert 'b="2"<' not in out and "&amp;b=&quot;2&quot;&lt;" in out
    assert "text/<i>" not in out and "text/&lt;i&gt;" in out
    assert "<p>fine</p>" in out  # body is inserted as is


def test_links_root_relative_or_https():
    for out in (T.issue_page(make_row(), "<p>x</p>", PREV, NEXT),
                T.period_index("the_london_gazette_1860_1869", [make_row()]),
                T.not_found(), T.search_site_note("the_london_gazette_1860_1869_search")):
        assert_links_ok(out)
    assert "http://" not in T.CSS and "//cdn" not in T.CSS


def test_hub_links_use_hub_prefix():
    out = T.page("T", "<main></main>")
    for t in ("archive.html", "search.html", "index.html", "about.html"):
        assert f'href="/The_London_Gazette/{t}"' in out
    assert 'href="/The_London_Gazette/assets/site.css"' in out
    assert 'src="/The_London_Gazette/assets/mode.js"' in out
    assert "The London Gazette: a reading edition" in out


def test_pager_omits_missing_side():
    both = T.issue_page(make_row(), "x", PREV, NEXT)
    assert PREV["url"] in both and NEXT["url"] in both
    no_prev = T.issue_page(make_row(), "x", None, NEXT)
    assert PREV["url"] not in no_prev and NEXT["url"] in no_prev and "Previous" not in no_prev
    no_next = T.issue_page(make_row(), "x", PREV, None)
    assert NEXT["url"] not in no_next and PREV["url"] in no_next and "Next issue" not in no_next


def test_pagefind_attributes():
    out = T.issue_page(make_row(), "<p>x</p>", None, None)
    attrs = parsed(out).attrs
    names = {k: v for _, d in attrs for k, v in d.items()}
    assert "data-pagefind-body" in names and "data-pagefind-ignore" in names
    assert names["data-pagefind-meta"] == "date:3 January 1860"
    assert names["data-pagefind-filter"] == "decade:1860s"
    assert names["data-pagefind-sort"] == "date:1860-01-03"
    # the details block (title, citation, warning) is outside the indexed body
    ignore_pos, body_pos = out.index("data-pagefind-ignore"), out.index("data-pagefind-body")
    assert ignore_pos < out.index("Recorded in The Gazette") < body_pos


def test_details_content():
    out = T.issue_page(make_row(date_note="as printed"), "x", None, None)
    assert "as printed" in out
    assert "https://www.thegazette.co.uk/London/issue/22342" in out
    assert "https://github.com/jburnford/ocr_11/blob/main/text/1860s/gazette_022342/gazette_022342.md.gz" in out
    assert "Recorded in The Gazette (London Gazette), issue 22342, 3 January 1860" in out
    assert "machine OCR" in out


def test_tables_wrapped():
    out = T.issue_page(make_row(), "<p>a</p><table><tr><td>1</td></tr></table><table colspan><tr></tr></table>",
                       None, None)
    assert out.count('<div class="table-wrap"><table') == 2
    assert out.count("</table></div>") == 2


def test_period_index_lists_every_issue_grouped_by_year():
    site = "the_london_gazette_1860_1869"
    rows = [make_row(issue=1 + i, date=d, year=int(d[-4:]), title=f"G {i}",
                     url=f"/{site}/issues/{1 + i}.html")
            for i, d in enumerate(["3 January 1860", "6 January 1860", "2 March 1861", "2 March 1861"])]
    out = T.period_index(site, rows)
    for r in rows:
        assert f'href="{r["url"]}"' in out
    assert out.index('id="y1860"') < out.index("/issues/1.html") < out.index('id="y1861"') < out.index("/issues/3.html")
    assert 'href="#y1860"' in out and 'href="#y1861"' in out
    assert "1860–1869" in out
    assert "/the_london_gazette_1840_1859/" in out and "/the_london_gazette_1870_1879/" in out


def test_not_found_and_search_note():
    assert "/The_London_Gazette/search.html" in T.not_found()
    note = T.search_site_note("the_london_gazette_1860_1869_search")
    assert "/The_London_Gazette/search.html" in note and "the_london_gazette_1860_1869_search" in note


def test_fixture_end_to_end():
    from reading.render import markdown_to_html
    rows = load_manifest(FIXTURE)
    nb = neighbours(rows)
    r = next(r for r in rows if r["issue"] == 22342)
    md = gzip.open(FIXTURE / r["text_path"], "rt", encoding="utf-8").read()
    out = T.issue_page(r, markdown_to_html(md), *nb[22342])
    assert 'class="table-wrap"' in out and r["url"] not in out.split("<nav class=\"pager\"")[1]
    assert_links_ok(out)
    for site, rs in period_rows(rows).items():
        assert_links_ok(T.period_index(site, rs))


def test_rail_marks_the_current_stop():
    from reading.templates import page
    out = page("x", "<main></main>", current="search")
    assert '<ol class="stops-nav">' in out
    assert out.count('aria-current="page"') == 1
    assert 'href="/The_London_Gazette/search.html" class="on" aria-current="page"' in out
    assert page("x", "<main></main>").count('aria-current') == 0
