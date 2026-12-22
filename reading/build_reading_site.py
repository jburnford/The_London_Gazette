"""Build the reading edition: nine period sites, nine search sites and the hub's shared files.

usage: python3 -m reading.build_reading_site --ocr-root R --out O --hub-docs D [--pagefind BINARY] [--only SITE ...]

Each period site is built in a temporary sibling directory and swapped in. If a check fails the
error is printed and the exit status is 1.
"""
import argparse
import gzip
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import templates as T
from .render import ALLOWED, markdown_to_html
from .sites import HUB, LAST_YEAR, PERIODS, SEARCH_SUFFIX, SITE_PREFIX, load_manifest, neighbours, period_rows

FONTS = Path(__file__).resolve().parent / "fonts"
SIZE_LIMIT = 950 * 1024 * 1024        # GitHub Pages sites must stay under 1 GB
ARTICLE_TAGS = ALLOWED | {"div", "span", "article"}
_ARTICLE = re.compile(r'<article class="text"[^>]*>(.*?)</article>', re.S)
_TAG = re.compile(r"</?([A-Za-z][A-Za-z0-9]*)")
_HREF = re.compile(r'href="(/' + SITE_PREFIX + r'_[^"]*)"')


class BuildError(Exception):
    pass


def sites():
    return [f"{SITE_PREFIX}_{s}_{e}" for s, e in PERIODS]


# ---- writing -------------------------------------------------------------------------------------------

def write_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        os.chmod(tmp, 0o644)              # mkstemp makes files private; these are for publishing
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def swap_in(tmp_dir, final):
    """Replace directory `final` with `tmp_dir`, keeping the old one until the new one is in place, and its .git."""
    final = Path(final)
    old = None
    if (final / ".git").is_dir() and not (Path(tmp_dir) / ".git").exists():
        os.rename(final / ".git", Path(tmp_dir) / ".git")      # a published site keeps its repository
    if final.exists():
        old = Path(tempfile.mkdtemp(dir=final.parent, prefix=f".{final.name}.old."))
        os.rmdir(old)
        os.rename(final, old)
    os.rename(tmp_dir, final)
    if old is not None:
        shutil.rmtree(old)


def read_text(ocr_root, row):
    p = Path(ocr_root) / row["text_path"]
    try:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise BuildError(f"issue {row['issue']}: cannot read {p}: {e}") from None


def build_period_site(site, rows, all_nbrs, ocr_root, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=out, prefix=f".{site}.new."))
    os.chmod(tmp, 0o755)
    try:
        (tmp / "issues").mkdir()
        write_atomic(tmp / "index.html", T.period_index(site, rows))
        write_atomic(tmp / "404.html", T.not_found())
        write_atomic(tmp / ".nojekyll", "")
        for r in rows:
            prev_row, next_row = all_nbrs[r["issue"]]
            body = markdown_to_html(read_text(ocr_root, r))
            write_atomic(tmp / "issues" / f"{r['issue']}.html", T.issue_page(r, body, prev_row, next_row))
        swap_in(tmp, out / site)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def build_search_site(site, out):
    d = Path(out) / (site + SEARCH_SUFFIX)
    d.mkdir(parents=True, exist_ok=True)       # an existing pagefind/ is left alone
    write_atomic(d / "index.html", T.search_site_note(site))
    write_atomic(d / ".nojekyll", "")


def run_pagefind(binary, site, out):
    t = time.time()
    dest = Path(out) / (site + SEARCH_SUFFIX) / "pagefind"
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Pagefind adds to an existing output directory and never prunes it, so index into a fresh one and swap it in.
    tmp = Path(tempfile.mkdtemp(dir=dest.parent, prefix=".pagefind.new."))
    os.chmod(tmp, 0o755)
    try:
        subprocess.run([str(binary), "--site", str(Path(out) / site), "--output-path", str(tmp)], check=True)
        swap_in(tmp, dest)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    print(f"pagefind {site}: {time.time() - t:.1f}s, index {dir_size(dest) / 1e6:.1f} MB")


# ---- hub files -----------------------------------------------------------------------------------------

def search_page():
    newest_first = list(reversed(sites()))
    pf = f"/{newest_first[0]}{SEARCH_SUFFIX}/pagefind/"
    body = f'''<main class="page" id="main"><h1>Search</h1>
<p class="small">Searches the full text of every issue to {LAST_YEAR}, with a filter for decade. Words are matched as the
OCR read them: try other spellings, and check the PDF.</p>
<div id="search" data-bundles="{T.esc(json.dumps(newest_first))}"></div>
<noscript><p class="warn">Search needs JavaScript.</p></noscript></main>'''
    return T.page("Search", body, extra_head=f'\n<link rel="stylesheet" href="{pf}pagefind-ui.css">',
                  scripts=f'<script src="{pf}pagefind-ui.js"></script><script src="{T.asset("search.js")}"></script>',
                  current="search")


def about_page():
    body = f'''<main class="page" id="main"><h1>About this edition</h1>
<p class="lede">The text of every issue of the London Gazette from no. 1 (7 November 1665) to the end of {LAST_YEAR},
one page per issue, with full-text search.</p>
<h2>Where the text comes from</h2>
<p>The text is from <a href="https://github.com/jburnford/ocr_11">ocr_11</a>, a machine reading of The Gazette's page
images with Chandra 2 (<code>datalab-to/chandra-ocr-2</code>) in October and November 2026. It is raw OCR,
uncorrected, as the model produced it. Each issue is one continuous text: the reading did not mark where each page
begins, so cite by issue and use the PDF to find the page. Rows of large tables can slip, and some pages are blank
or nearly so. Always check anything that matters against the PDF, which every issue page links to.</p>
<p>Dates are as The Gazette lists them. Before 1752 most follow the Old Style year, which began on 25 March, so
no. 15 is dated 1 January 1665, after no. 14 of 28 December 1665. A few give the new year. Eight issues are listed
with the wrong year, and for those the date printed on the issue is used.</p>
<h2>Why it stops at {LAST_YEAR}</h2>
<p><a href="https://www.thegazette.co.uk/">thegazette.co.uk</a> already serves the twentieth century well, with
its own search. This edition covers the earlier years, where the Gazette's own text is thin. The OCR for the later
issues, to 1960, is in ocr_11.</p>
<h2>Firms and companies</h2>
<p><a href="{T.biz('firms.html')}">Firms</a> lists the partnerships whose dissolution notices the Gazette printed,
1789–1914, as read and linked for the <a href="https://jimclifford.ca/the_economist/firms.html">Economist site</a>.
<a href="{T.biz('companies.html')}">Companies</a> lists the companies whose winding-up it printed, to {LAST_YEAR}:
petitions, orders, liquidators, creditors' meetings and final meetings, each given the company it names. Both are read
by rule, not by hand. Each notice links to its issue here, at the notice.</p>
<h2>How to cite</h2>
<p>Cite the notice in the form The Gazette suggests: <span class="cite">Recorded in The Gazette (London Gazette), issue
N, D</span>, for example &ldquo;issue 42230, 27 December 1960&rdquo;. Every issue page shows its own line.</p>
<h2>Licence</h2>
<p>Contains public sector information from The Gazette (thegazette.co.uk), licensed under the
<a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence
v3.0</a>. The licence does not cover the re-use of personal data. Issues from the twentieth century name people who
may still be living.</p>
<h2>More</h2>
<ul class="plain">
<li><a href="https://github.com/jburnford/ocr_11">ocr_11</a>: the OCR text and manifest</li>
<li><a href="https://github.com/jburnford/The_London_Gazette">The_London_Gazette</a>: code and the colonial appointments</li>
<li><a href="https://jimclifford.ca/ocr/">jimclifford.ca/ocr</a>: all the OCR collections</li>
</ul>
<p class="small">Set in Atkinson Hyperlegible Next (Braille Institute,
<a href="{T.asset('fonts/OFL.txt')}">SIL Open Font License</a>). Press <b>d</b> for dark mode.</p></main>'''
    return T.page("About", body, current="about")


def write_hub(hub_docs):
    hub = Path(hub_docs)
    write_atomic(hub / "search.html", search_page())
    write_atomic(hub / "about.html", about_page())
    write_atomic(hub / "assets" / T.CSS_FILENAME, T.CSS)
    write_atomic(hub / "assets" / T.MODE_FILENAME, T.MODE_JS)
    write_atomic(hub / "assets" / "search.js", T.SEARCH_JS)
    write_atomic(hub / "assets" / "rank.js", T.RANK_JS)
    for f in sorted(FONTS.iterdir()):
        if f.is_file():
            write_atomic(hub / "assets" / "fonts" / f.name, f.read_bytes())
    data = {"last_year": LAST_YEAR, "periods": [list(p) for p in PERIODS], "hub": HUB, "site_prefix": SITE_PREFIX}
    write_atomic(hub / "data" / "reading.json", json.dumps(data))


# ---- checks --------------------------------------------------------------------------------------------

def dir_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def resolves(out, href):
    path = re.split(r"[?#]", href, 1)[0]
    p = Path(out) / path.lstrip("/")
    if path.endswith("/"):
        p = p / "index.html"
    return p.is_file() or (p.is_dir() and (p / "index.html").is_file())


def check_site(out, site, rows, built):
    """Page count, stray files, article allowlist and links for one built period site.
    Returns the set of skipped hrefs (into periods not built in this run)."""
    base = Path(out) / site
    expected = {str(r["issue"]) for r in rows}
    found, hrefs = set(), set()
    allowed_top = {"index.html", "404.html", ".nojekyll", "issues", ".git"}   # .git: a published site's repository
    for entry in sorted(os.listdir(base)):
        if entry not in allowed_top:
            raise BuildError(f"{site}: stray file {entry}")
    if not (base / "issues").is_dir():
        raise BuildError(f"{site}: no issues directory")
    for name in ("index.html", "404.html", ".nojekyll"):
        if not (base / name).is_file():
            raise BuildError(f"{site}: missing {name}")
    for name in sorted(os.listdir(base / "issues")):
        m = re.fullmatch(r"(\d+)\.html", name)
        if not m:
            raise BuildError(f"{site}: stray file issues/{name}")
        found.add(m.group(1))
    if found != expected:
        miss, extra = sorted(expected - found, key=int), sorted(found - expected, key=int)
        raise BuildError(f"{site}: page count {len(found)} but the manifest has {len(expected)} "
                         f"(missing {miss[:5]}, unexpected {extra[:5]})")
    files = [base / "index.html", base / "404.html"] + [base / "issues" / f"{i}.html" for i in expected]
    for f in files:
        text = f.read_text(encoding="utf-8")
        hrefs.update(_HREF.findall(text))
        if f.parent.name == "issues":
            for m in _ARTICLE.finditer(text):
                bad = {t.lower() for t in _TAG.findall(m.group(1))} - ARTICLE_TAGS
                if bad:
                    raise BuildError(f"{f.relative_to(out)}: tag outside the allowlist in the text: "
                                     + ", ".join(sorted(bad)))
    skipped = set()
    for href in sorted(hrefs):
        href = html.unescape(href)
        if resolves(out, href):
            continue
        target = href.lstrip("/").split("/", 1)[0]
        # the firms and companies site is built on its own (reading.business_site); checked there when present
        if (target in sites() and target not in built) or \
                (target == T.BUSINESS_SITE and not (Path(out) / T.BUSINESS_SITE).is_dir()):
            skipped.add(href)
            continue
        raise BuildError(f"{site}: link {href} does not resolve")
    return skipped


def check_sizes(out):
    out = Path(out)
    report = []
    for d in sorted(out.iterdir()):
        if d.is_dir() and d.name.startswith(SITE_PREFIX + "_"):
            report.append((d.name, dir_size(d)))
    for name, size in report:
        print(f"  {name}: {size / 1e6:.1f} MB")
    for name, size in report:
        if size > SIZE_LIMIT:
            raise BuildError(f"{name} is {size / 1e6:.1f} MB, over the {SIZE_LIMIT / 1e6:.0f} MB limit")
    return report


def run_checks(out, groups, built):
    skipped = 0
    for site in built:
        skipped += len(check_site(out, site, groups[site], set(built)))
    check_sizes(out)
    print(f"checks passed: {len(built)} site(s), {sum(len(groups[s]) for s in built)} pages, "
          f"{skipped} link(s) into unbuilt periods skipped")


# ---- main ----------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ocr-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hub-docs", required=True)
    ap.add_argument("--pagefind", help="path to the Pagefind binary")
    ap.add_argument("--only", nargs="+", metavar="SITE", help="build only these period sites")
    a = ap.parse_args(argv)
    try:
        t0 = time.time()
        rows = load_manifest(a.ocr_root)
        groups = period_rows(rows)
        built = [s for s in sites() if not a.only or s in a.only]
        unknown = set(a.only or []) - set(sites())
        if unknown:
            raise BuildError("unknown site(s): " + ", ".join(sorted(unknown)))
        nbrs = neighbours(rows)          # over every row, so the pager crosses periods
        Path(a.out).mkdir(parents=True, exist_ok=True)
        for site in built:
            t = time.time()
            build_period_site(site, groups[site], nbrs, a.ocr_root, a.out)
            build_search_site(site, a.out)
            print(f"built {site}: {len(groups[site])} issues in {time.time() - t:.1f}s")
        write_hub(a.hub_docs)
        if a.pagefind:
            for site in built:
                run_pagefind(a.pagefind, site, a.out)
        run_checks(a.out, groups, built)
        print(f"done in {time.time() - t0:.1f}s")
        return 0
    except BuildError as e:
        print(f"build failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
