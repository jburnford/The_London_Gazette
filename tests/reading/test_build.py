import json
import shutil
from pathlib import Path

import pytest

from reading import build_reading_site as b
from reading.sites import PERIODS

FIX = Path(__file__).parent / "fixtures" / "ocr_11"
S1860 = "the_london_gazette_1860_1869"


def run(tmp_path, *extra):
    out, hub = tmp_path / "out", tmp_path / "hub"
    rc = b.main(["--ocr-root", str(FIX), "--out", str(out), "--hub-docs", str(hub), *extra])
    return rc, out, hub


@pytest.fixture
def built(tmp_path):
    rc, out, hub = run(tmp_path)
    assert rc == 0
    return out, hub


def test_full_build_files(built):
    out, hub = built
    for s in b.sites():
        assert (out / s / "index.html").is_file() and (out / s / "404.html").is_file()
        assert (out / s / ".nojekyll").read_bytes() == b""
        assert (out / (s + "_search") / "index.html").is_file()
        assert (out / (s + "_search") / ".nojekyll").is_file()
    assert (out / S1860 / "issues" / "22342.html").is_file()
    assert (out / "the_london_gazette_1665_1799" / "issues" / "15095.html").is_file()
    assert not any(list((out / s / "issues").glob("33120.html")) for s in b.sites())   # 1926 excluded
    for f in ["search.html", "about.html", "assets/site.css", "assets/mode.js", "assets/search.js",
              "assets/fonts/AtkinsonHyperlegibleNext-Regular.woff", "data/reading.json"]:
        assert (hub / f).is_file(), f


def test_pager_crosses_periods(built):
    out, _ = built
    t = (out / S1860 / "issues" / "22342.html").read_text()
    assert "/the_london_gazette_1840_1859/issues/22215.html" in t


def test_reading_json(built):
    _, hub = built
    assert json.loads((hub / "data" / "reading.json").read_text()) == {
        "last_year": 1925, "periods": [list(p) for p in PERIODS], "hub": "The_London_Gazette",
        "site_prefix": "the_london_gazette"}


def test_search_html(built):
    _, hub = built
    t = (hub / "search.html").read_text()
    sites = b.sites()
    assert t.index(sites[-1]) < t.index(sites[0])            # newest first
    for s in sites:
        assert s in t
    assert f"/{sites[-1]}_search/pagefind/pagefind-ui.js" in t
    assert "Search the text of every issue to 1925" in (hub / "assets" / "search.js").read_text()
    js = (hub / "assets" / "search.js").read_text()
    assert "bundlePath:'/'+s+'_search/pagefind/'" in js and "baseUrl:'/'+s+'/'" in js
    assert "disable" not in js.lower()


def test_about(built):
    _, hub = built
    t = (hub / "about.html").read_text()
    for s in ["Chandra 2", "Open Government Licence", "Recorded in The Gazette (London Gazette)",
              "https://github.com/jburnford/ocr_11", "https://github.com/jburnford/The_London_Gazette",
              "https://jimclifford.ca/ocr/", "1925"]:
        assert s in t


def test_rebuild_replaces_and_keeps_pagefind(tmp_path):
    rc, out, hub = run(tmp_path)
    pf = out / (S1860 + "_search") / "pagefind"
    pf.mkdir()
    (pf / "x.js").write_text("x")
    (out / S1860 / "issues" / "stale.txt").write_text("stale")
    rc2, _, _ = run(tmp_path)
    assert rc2 == 0
    assert (pf / "x.js").exists()
    assert not (out / S1860 / "issues" / "stale.txt").exists()
    assert not [p for p in out.iterdir() if p.name.startswith(".")]


def test_only(tmp_path):
    rc, out, hub = run(tmp_path, "--only", S1860)
    assert rc == 0
    assert (out / S1860 / "index.html").exists()
    assert not (out / "the_london_gazette_1800_1839").exists()
    # the pager still points into the unbuilt period; that is skipped, not an error
    assert "/the_london_gazette_1840_1859/issues/22215.html" in (out / S1860 / "issues" / "22342.html").read_text()


def test_only_leaves_others_untouched(tmp_path):
    rc, out, hub = run(tmp_path)
    other = out / "the_london_gazette_1800_1839" / "index.html"
    before = other.stat().st_mtime_ns
    (out / S1860 / "issues" / "22342.html").write_text("changed")
    assert run(tmp_path, "--only", S1860)[0] == 0
    assert other.stat().st_mtime_ns == before
    assert "changed" not in (out / S1860 / "issues" / "22342.html").read_text()


def test_unknown_only(tmp_path):
    assert run(tmp_path, "--only", "nope")[0] == 1


def rechecked(tmp_path, out):
    rows = b.load_manifest(FIX)
    return b.run_checks(out, b.period_rows(rows), b.sites())


def test_check_missing_page(built, tmp_path):
    out, _ = built
    (out / S1860 / "issues" / "22342.html").unlink()
    rows = b.period_rows(b.load_manifest(FIX))[S1860]
    with pytest.raises(b.BuildError, match="page count"):
        b.check_site(out, S1860, rows, set(b.sites()))


def test_check_stray_file(built, tmp_path):
    out, _ = built
    (out / S1860 / "extra.txt").write_text("x")
    with pytest.raises(b.BuildError, match="stray"):
        rechecked(tmp_path, out)
    (out / S1860 / "extra.txt").unlink()
    (out / S1860 / "issues" / "notes.html").write_text("x")
    with pytest.raises(b.BuildError, match="stray"):
        rechecked(tmp_path, out)


def test_check_dangling_link(built, tmp_path):
    out, _ = built
    p = out / S1860 / "404.html"
    p.write_text(p.read_text() + '<a href="/the_london_gazette_1860_1869/issues/1.html">x</a>')
    with pytest.raises(b.BuildError, match="does not resolve"):
        rechecked(tmp_path, out)


def test_check_size(built, tmp_path, monkeypatch):
    out, _ = built
    monkeypatch.setattr(b, "SIZE_LIMIT", 10)
    with pytest.raises(b.BuildError, match="limit"):
        rechecked(tmp_path, out)


def test_check_search_site_size(built, tmp_path, monkeypatch):
    out, _ = built
    (out / (S1860 + "_search") / "pagefind").mkdir()
    (out / (S1860 + "_search") / "pagefind" / "big").write_bytes(b"x" * 3_000_000)
    monkeypatch.setattr(b, "SIZE_LIMIT", 2_000_000)
    with pytest.raises(b.BuildError, match=S1860 + "_search"):
        b.check_sizes(out)


def test_check_allowlist(built, tmp_path):
    out, _ = built
    p = out / S1860 / "issues" / "22342.html"
    t = p.read_text()
    assert '<article class="text"' in t
    p.write_text(t.replace('<article class="text" data-pagefind-body>',
                           '<article class="text" data-pagefind-body><script>alert(1)</script>'))
    with pytest.raises(b.BuildError, match="allowlist"):
        rechecked(tmp_path, out)


def test_main_exits_one_on_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "SIZE_LIMIT", 10)
    assert run(tmp_path)[0] == 1


def test_pagefind_output_replaces_the_old_index(tmp_path):
    import stat
    from reading import build_reading_site as B
    fake = tmp_path / "fake-pagefind"
    fake.write_text('#!/bin/sh\n# args: --site S --output-path O\nmkdir -p "$4" && echo new > "$4/index_new.pf"\n')
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    out = tmp_path / "out"
    (out / "s").mkdir(parents=True)
    old = out / "s_search" / "pagefind"
    old.mkdir(parents=True)
    (old / "index_old.pf").write_text("stale")
    B.run_pagefind(fake, "s", out)
    assert sorted(p.name for p in (out / "s_search").iterdir()) == ["pagefind"]
    assert sorted(p.name for p in old.iterdir()) == ["index_new.pf"]


def test_swap_in_keeps_the_published_repository(tmp_path):
    from reading.build_reading_site import swap_in
    final = tmp_path / "site"
    (final / ".git").mkdir(parents=True)
    (final / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    (final / "old.html").write_text("old")
    new = tmp_path / "new"
    new.mkdir()
    (new / "index.html").write_text("new")
    swap_in(new, final)
    assert (final / ".git" / "HEAD").read_text() == "ref: refs/heads/main\n"
    assert (final / "index.html").is_file() and not (final / "old.html").exists()


def test_checks_accept_a_published_sites_repository(tmp_path):
    rc, out, hub = run(tmp_path)
    assert rc == 0
    (out / S1860 / ".git").mkdir()
    rc, out, hub = run(tmp_path)
    assert rc == 0 and (out / S1860 / ".git").is_dir()
