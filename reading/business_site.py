"""The firms and companies of the reading edition: ranked lists and a page for each, on a Pages site of its own.

Firms come from the partnership-dissolution notices as read and linked for the Economist site (the firm tables of
economist-parse, build/firms: firms.tsv.gz, firm_notices.tsv.gz, notice_trades.tsv.gz,
lg_partnership_records.tsv.gz). Companies come from reading.companies. Each notice links to its issue in the
reading edition, at the passage where the browser can find it.

    python3 -m reading.business_site --firms build/firms_snapshot --companies build/companies \
        --ocr-root ocr_11_full --out out
"""
import argparse
import collections
import csv
import gzip
import html
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

from . import templates as T
from .build_reading_site import BuildError, dir_size, resolves, swap_in, write_atomic, SIZE_LIMIT
from .companies import GAP_YEARS
from .sites import load_manifest

SITE = T.BUSINESS_SITE
ECONOMIST_FIRM = "https://jimclifford.ca/the_economist/firm/{}.html"
PASSAGE = 700            # characters of a firm's notice shown on its page
TOP = 200                # rows of a ranked list written into the page itself
csv.field_size_limit(sys.maxsize)


def _tsv(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f, delimiter="\t")


def years(a, b):
    return str(a) if a == b else f"{a}–{b}"


def plural(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def fragment(term):
    """A text fragment (#:~:text=) that scrolls the issue page to `term` and marks it, where the browser can."""
    term = " ".join((term or "").split())
    if len(term) < 4:
        return ""
    return "#:~:text=" + quote(term, safe="").replace("-", "%2D")


def notice_link(issue_row, term):
    return issue_row["url"] + fragment(term)


# ---- firms -------------------------------------------------------------------------------------------------

def _case(x):
    return x.title().replace(" And ", " and ").replace(" Of ", " of ") if x.isupper() else x


def firm_name(notices):
    """The name the firm's notices print most often (the latest printing of it); else its partners' surnames.
    As the Economist site names its firms (economist-parse, scripts/economist_site_firms.py)."""
    keys = collections.Counter(n["style_key"] for n in notices if n["style_key"])
    if keys:
        top = keys.most_common(1)[0][1]
        best = [n for n in notices if n["style_key"] and keys[n["style_key"]] == top][-1]["style"]
        best = re.split(r"(?i),?\s+(?:of|at|in)\s+(?:no\.|\d|the\s)", best)[0]
        return _case(re.sub(r"(?i)^the\s+", "", best.strip(" ,.)(")))
    surnames = []
    for r in notices:
        for p in r["partners"].split("; "):
            if not p:
                continue
            words = p.split()
            s = words[-1].strip(".,")
            if s.lower() in ("younger", "elder", "junior", "senior", "jun", "sen") and len(words) > 2:
                s = words[-3]
            if s not in surnames:
                surnames.append(s)
    return " and ".join(surnames[:3]) + (" and others" if len(surnames) > 3 else "") if surnames else "Unnamed firm"


def load_firms(firm_dir, issues):
    d = Path(firm_dir)
    firms = {r["firm_id"]: r for r in _tsv(d / "firms.tsv.gz") if int(r["n_notices"]) >= 2}
    notices = collections.defaultdict(list)
    for r in _tsv(d / "firm_notices.tsv.gz"):
        if r["firm_id"] in firms:
            notices[r["firm_id"]].append(r)
    want = {n["notice_id"] for ns in notices.values() for n in ns}
    text = {r["notice_id"]: r["text"] for r in _tsv(d / "lg_partnership_records.tsv.gz") if r["notice_id"] in want}
    trades = collections.defaultdict(set)
    firm_of = {n["notice_id"]: f for f, ns in notices.items() for n in ns}
    for r in _tsv(d / "notice_trades.tsv.gz"):
        if r["notice_id"] in firm_of and r["trade_printed"]:
            trades[firm_of[r["notice_id"]]].add(r["trade_printed"])
    for f in notices:
        notices[f].sort(key=lambda r: (int(r["year"]), r["notice_id"]))
    names = {f: firm_name(notices[f]) for f in firms}
    return {"firms": firms, "notices": notices, "text": text, "trades": trades, "names": names, "issues": issues}


def _issue_of(notice_id):
    m = re.match(r"lg(\d+)_", notice_id)
    return int(m.group(1)) if m else None


def firm_place(r):
    return "London" if r["london"] == "yes" else (r["town"].title() if r["town"] else "")


def firm_term(n, text):
    """What to look for in the issue: the first partner as printed in the notice, else the firm's style."""
    for p in n["partners"].split("; ") + [n["style"]]:
        p = (p or "").strip()
        if len(p) > 5 and p in text:
            return p
    return ""


def firm_page(f, data):
    r, ns, esc = data["firms"][f], data["notices"][f], T.esc
    own = [n for n in ns if not n["printing_of"]]
    place = firm_place(r) or "place not read"

    def spans(s, people=False):
        xs = [x for x in s.split(" | ") if x and not (people and len(x.split()) > 8)] if s else []
        return "".join(f"<li>{esc(_case(x))}</li>" for x in xs)
    items = []
    for n in ns:
        raw = data["text"].get(n["notice_id"], "")
        txt = re.sub(r"\s+", " ", raw)
        if len(txt) > PASSAGE:
            txt = txt[:PASSAGE].rsplit(" ", 1)[0] + " …"
        issue = _issue_of(n["notice_id"])
        row = data["issues"].get(issue)
        where = (f'<a href="{esc(notice_link(row, firm_term(n, raw)))}">Read it in issue {issue}</a>' if row
                 else f"issue {issue}")
        facts = " · ".join(esc(x) for x in (n["style"], n["trade"], n["address"]) if x)
        again = ' <span class="small">(printed again)</span>' if n["printing_of"] else ""
        retiring = f" · retiring: {esc(n['retiring'])}" if n["retiring"] else ""
        items.append(f'''<li><p><b>{esc(row['date'] if row else n['date'])}</b>{again} · {where}</p>
<p class="small">{facts}</p><p class="small">Partners: {esc(n['partners'])}{retiring}</p>
<blockquote class="passage">{esc(txt)}</blockquote></li>''')
    trades = "".join(f"<li>{esc(t)}</li>" for t in sorted(data["trades"].get(f, ())))
    econ = (f'<p class="small">This firm on the <a href="{ECONOMIST_FIRM.format(esc(f))}">Economist site</a>, '
            f'with what The Economist printed about it.</p>' if r["london"] == "yes" else "")
    body = f'''<main class="page" id="main"><p class="label"><a href="{T.biz('firms.html')}">Firms</a> · {esc(place)}
· {years(r['first_year'], r['last_year'])}</p>
<h1>{esc(data['names'][f])}</h1>
<p class="lede">{plural(len(own), 'partnership notice')} in the Gazette.</p>
<p class="small">The firm is read by rule from the Gazette’s partnership notices: its notices are linked by name,
partner, street and trade, and about nine links in ten are right when checked. Read the notices before relying on
it.</p>{econ}
{('<h2>Names</h2><ul class="plain">' + spans(r['styles']) + '</ul>') if r['styles'] else ''}
<h2>Partners</h2><ul class="plain">{spans(r['partners'], True)}</ul>
{('<h2>Trades</h2><ul class="plain">' + trades + '</ul>') if trades else ''}
{('<h2>Streets</h2><ul class="plain">' + spans(r['streets']) + '</ul>') if r['streets'] else ''}
<h2>Notices</h2><ol class="notices">{''.join(items)}</ol>
<p class="small">Firm {esc(f)}. The text is the OCR of <a href="https://github.com/jburnford/ocr_11">ocr_11</a>;
“Read it” opens the issue in this edition at the notice, where the browser can find it.</p></main>'''
    return T.page(data["names"][f], body, current="firms")


# ---- companies ---------------------------------------------------------------------------------------------

def load_companies(company_dir, issues):
    d = Path(company_dir)
    companies = {r["company_id"]: r for r in _tsv(d / "companies.tsv.gz") if int(r["n_notices"]) >= 2}
    notices = collections.defaultdict(list)
    for r in _tsv(d / "company_notices.tsv.gz"):
        if r["company_id"] in companies:
            notices[r["company_id"]].append(r)
    for c in notices:
        notices[c].sort(key=lambda r: (r["iso"], r["notice_id"]))
    return {"companies": companies, "notices": notices, "issues": issues}


def company_page(c, data):
    r, ns, esc = data["companies"][c], data["notices"][c], T.esc
    items = []
    for n in ns:
        row = data["issues"].get(int(n["issue"]))
        term = n["name"]           # printed in the notice, or in the heading just above it
        where = (f'<a href="{esc(notice_link(row, term))}">Read it in issue {n["issue"]}</a>' if row
                 else f'issue {esc(n["issue"])}')
        how = " · name from the heading above it" if n["how"].startswith("before") else ""
        items.append(f'''<li><p><b>{esc(n['date'])}</b> · {esc(n['kind'])} · {where}</p>
<blockquote class="passage">{esc(n['text'])}{' …' if len(n['text']) >= 890 else ''}</blockquote>
<p class="small">Printed as {esc(n['name'])}{how}</p></li>''')
    printings = [p.rsplit(" (", 1)[0] for p in r["names"].split(" | ") if p]
    names = ("<h2>Printed as</h2><ul class=\"plain\">" + "".join(f"<li>{esc(p)}</li>" for p in printings) + "</ul>"
             if len(printings) > 1 else "")
    kinds = ", ".join(esc(k) for k in r["kinds"].split("; "))
    body = f'''<main class="page" id="main"><p class="label"><a href="{T.biz('companies.html')}">Companies</a>
· {years(r['first_year'], r['last_year'])}</p>
<h1>{esc(r['name'])}</h1>
<p class="lede">{plural(int(r['n_notices']), 'notice')} of its winding-up in the Gazette.</p>
<p class="small">What the notices are, by rule: {kinds}.</p>
<p class="small">The company is read by rule: each notice is given the company it names, or for a notice about “the
above named Company”, the heading printed above it; notices naming the same company within {GAP_YEARS} years of each other
are taken to be one company. Read the notices before relying on it.</p>
{names}
<h2>Notices</h2><ol class="notices">{''.join(items)}</ol>
<p class="small">Company {esc(c)}. The text is the OCR of <a href="https://github.com/jburnford/ocr_11">ocr_11</a>;
“Read it” opens the issue in this edition at the notice, where the browser can find it.</p></main>'''
    return T.page(r["name"], body, current="companies")


# ---- ranked lists ------------------------------------------------------------------------------------------

def ranked_page(*, title, current, lede, note, rows, json_name, unit, decades):
    """rows: [id, name, notices, first year, last year, place], already ranked."""
    esc = T.esc
    base = T.biz(("firm/" if current == "firms" else "company/"))
    static = "".join(
        f'<li><span class="rank">{k}.</span> <a href="{base}{esc(r[0])}.html">{esc(r[1])}</a><span class="small"> '
        f'{plural(r[2], unit)}{(" · " + esc(r[5])) if r[5] else ""} · {years(r[3], r[4])}</span></li>'
        for k, r in enumerate(rows[:TOP], 1))
    dec_opts = "".join(f'<option value="{d}">{d}s</option>' for d in decades)
    body = f'''<main class="page" id="main"><h1>{esc(title)}</h1>
<p class="lede">{lede}</p>
<p class="small">{note}</p>
<div id="ranked" data-src="{T.biz(json_name)}" data-unit="{esc(unit)}">
<div class="controls" hidden>
<div class="search-box" style="margin:0;flex:1"><input type="search" id="filter" placeholder="Filter by name{' or place' if current == 'firms' else ''}…" aria-label="Filter"></div>
<label>Rank by <select id="rank-by"><option value="n">most notices</option><option value="span">longest span of years</option>
<option value="first">earliest</option><option value="name">name, A–Z</option></select></label>
<label>Years <select id="decade"><option value="">all</option>{dec_opts}</select></label>
<span class="small" id="count" aria-live="polite"></span></div>
<ul class="plain ranked">{static}</ul>
<button class="more" id="more" type="button" hidden>Show more</button>
<noscript><p class="small">The first {TOP} are shown. Filtering and the full list need JavaScript.</p></noscript>
</div></main>'''
    return T.page(title, body, current=current, scripts=f'<script src="{T.asset("rank.js")}"></script>')


def firm_rows(data):
    firms, names = data["firms"], data["names"]

    def key(f):
        r = firms[f]
        return (-int(r["n_notices"]), -(int(r["last_year"]) - int(r["first_year"])), names[f].lower(), f)
    return [[f, names[f], int(firms[f]["n_notices"]), int(firms[f]["first_year"]), int(firms[f]["last_year"]),
             firm_place(firms[f])] for f in sorted(firms, key=key)]


def company_rows(data):
    cos = data["companies"]

    def key(c):
        r = cos[c]
        return (-int(r["n_notices"]), -(int(r["last_year"]) - int(r["first_year"])), r["name"].lower(), c)
    return [[c, cos[c]["name"], int(cos[c]["n_notices"]), int(cos[c]["first_year"]), int(cos[c]["last_year"]), ""]
            for c in sorted(cos, key=key)]


def span(rows):
    return years(min(r[3] for r in rows), max(r[4] for r in rows))


def decades_of(rows):
    return sorted({y // 10 * 10 for r in rows for y in range(r[3] // 10 * 10, r[4] + 1, 10)})


def index_page(fr, cr):
    body = f'''<main class="page" id="main"><h1>Firms and companies</h1>
<p class="lede">The businesses whose notices fill the Gazette: <a href="{T.biz('firms.html')}">{len(fr):,} firms</a>
from their partnership notices, {span(fr)}, and <a href="{T.biz('companies.html')}">{len(cr):,} companies</a> from
the notices of their winding-up, {span(cr)}.</p></main>'''
    return T.page("Firms and companies", body)


# ---- build -------------------------------------------------------------------------------------------------

def build(firm_dir, company_dir, ocr_root, out):
    t0 = time.time()
    issues = {r["issue"]: r for r in load_manifest(ocr_root)}
    firms = load_firms(firm_dir, issues)
    cos = load_companies(company_dir, issues)
    print(f"loaded {len(firms['firms']):,} firms, {len(cos['companies']):,} companies in {time.time() - t0:.0f}s")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=out, prefix=f".{SITE}.new."))
    os.chmod(tmp, 0o755)
    try:
        for f in firms["firms"]:
            write_atomic(tmp / "firm" / f"{f}.html", firm_page(f, firms))
        for c in cos["companies"]:
            write_atomic(tmp / "company" / f"{c}.html", company_page(c, cos))
        fr, cr = firm_rows(firms), company_rows(cos)
        write_atomic(tmp / "firms.json", json.dumps({"base": T.biz("firm/"), "rows": fr}, ensure_ascii=False,
                                                    separators=(",", ":")))
        write_atomic(tmp / "companies.json", json.dumps({"base": T.biz("company/"), "rows": cr}, ensure_ascii=False,
                                                        separators=(",", ":")))
        n_london = sum(1 for r in fr if r[5] == "London")
        write_atomic(tmp / "firms.html", ranked_page(
            title="Firms", current="firms", rows=fr, json_name="firms.json", unit="notice", decades=decades_of(fr),
            lede=f"{len(fr):,} firms with two or more partnership notices in the Gazette, {span(fr)}, "
                 f"{n_london:,} of them in London.",
            note="Ranked by the number of their notices. Each notice records a change of partners, so a high rank "
                 "means a long-lived firm that changed hands often, not a large one. The firms are found by rule, "
                 "not by hand: read the notices. The same firms, London’s with what The Economist printed about "
                 "them, are on the <a href=\"https://jimclifford.ca/the_economist/firms.html\">Economist site</a>."))
        write_atomic(tmp / "companies.html", ranked_page(
            title="Companies", current="companies", rows=cr, json_name="companies.json", unit="notice",
            decades=decades_of(cr),
            lede=f"{len(cr):,} companies with two or more notices of their winding-up in the Gazette, "
                 f"{span(cr)}.",
            note="Petitions, winding-up orders, resolutions to wind up, liquidators, creditors’ claims and meetings, "
                 "and the final meeting. Ranked by the number of these notices: a high rank means a long or contested "
                 "winding-up, not a large company. The companies are read by rule, not by hand: read the notices."))
        write_atomic(tmp / "index.html", index_page(fr, cr))
        write_atomic(tmp / "404.html", T.not_found())
        write_atomic(tmp / ".nojekyll", "")
        check(tmp, out, firms, cos)
        swap_in(tmp, out / SITE)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    size = dir_size(out / SITE)
    print(f"built {SITE}: {len(firms['firms']):,} firm pages, {len(cos['companies']):,} company pages, "
          f"{size / 1e6:.0f} MB in {time.time() - t0:.0f}s")


_HREF = re.compile(r'href="(/[^"]*)"')


def check(site_dir, out, firms, cos):
    """Every page is there, the site fits Pages, and every link into this site or a period site resolves."""
    n_f = len(os.listdir(site_dir / "firm"))
    n_c = len(os.listdir(site_dir / "company"))
    if n_f != len(firms["firms"]) or n_c != len(cos["companies"]):
        raise BuildError(f"{SITE}: {n_f} firm and {n_c} company pages for {len(firms['firms'])} and "
                         f"{len(cos['companies'])}")
    size = dir_size(site_dir)
    if size > SIZE_LIMIT:
        raise BuildError(f"{SITE}: {size / 1e6:.0f} MB is over the Pages limit")
    hrefs = set()
    for p in [site_dir / "firms.html", site_dir / "companies.html", site_dir / "index.html"] + \
            sorted((site_dir / "firm").iterdir()) + sorted((site_dir / "company").iterdir()):
        hrefs.update(_HREF.findall(p.read_text(encoding="utf-8")))
    bad = []
    for href in sorted(hrefs):
        href = html.unescape(href)
        path = href.split("#", 1)[0]
        top = path.lstrip("/").split("/", 1)[0]
        if top == SITE:
            local = site_dir / path.lstrip("/").split("/", 1)[1]
            ok = local.is_file()
        elif (out / top).is_dir():
            ok = resolves(out, path)
        else:
            continue                  # the hub, built elsewhere
        if not ok:
            bad.append(href)
    if bad:
        raise BuildError(f"{SITE}: {len(bad)} links do not resolve, e.g. {bad[:3]}")
    print(f"checks passed: {SITE}, {len(hrefs):,} distinct links")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--firms", required=True, help="directory with the firm tables")
    ap.add_argument("--companies", required=True, help="directory written by reading.companies")
    ap.add_argument("--ocr-root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        build(a.firms, a.companies, a.ocr_root, a.out)
        return 0
    except BuildError as e:
        print(f"build failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
