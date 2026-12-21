"""Page templates, CSS and JS for the reading edition.

Every link is root-relative. The hub lives at /The_London_Gazette/; assets load from its assets/ directory.
Manifest fields are escaped with html.escape; the issue text arrives already sanitized.
"""
import datetime
import html
import re
from collections import OrderedDict

from .sites import HUB, PERIODS, period_site

SITE_TITLE = "The London Gazette: a reading edition"
CSS_FILENAME = "site.css"      # written by the builder to <hub>/assets/site.css
MODE_FILENAME = "mode.js"      # written to <hub>/assets/mode.js
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
OCR_REPO_BLOB = "https://github.com/jburnford/ocr_11/blob/main/"

CSS = r'''
@font-face{font-family:"Atkinson Next";src:url("fonts/AtkinsonHyperlegibleNext-Regular.woff") format("woff");font-weight:400;font-display:swap}
@font-face{font-family:"Atkinson Next";src:url("fonts/AtkinsonHyperlegibleNext-Bold.woff") format("woff");font-weight:700;font-display:swap}
/* the design language of jimclifford.ca: its palette, type, dark mode, and lines with stations */
:root{--paper:#FDFCF9;--raised:#F6F4EE;--title:#22272B;--ink:#404040;--muted:#5C6166;--rule:#D9D5CB;--accent:#1F5F96;
--line:#2F8F4A;--line-t:#22753A;--station:#FDFCF9;--ring:#22272B;--mark:#F3E7C4;--field:#FFFFFF;
--sans:"Atkinson Next","Atkinson Hyperlegible",Arial,sans-serif;--serif:var(--sans)}
html.dark{--paper:#1C1B19;--raised:#24231F;--title:#E8DFCB;--ink:#C4C3C0;--muted:#9A9790;--rule:#3A3935;--accent:#6699D3;
--line:#6DBF7B;--line-t:#6DBF7B;--station:#1C1B19;--ring:#E8DFCB;--mark:#4A4230;--field:#24231F}
*{box-sizing:border-box}html,body{margin:0;background:var(--paper);color:var(--ink)}
body{font:18px/1.55 var(--sans)}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline;text-underline-offset:3px}
b,strong{color:var(--title);font-weight:700}
header.site{padding:.8rem 1.6rem .7rem;display:flex;gap:.6rem 1.6rem;align-items:center;flex-wrap:wrap;font-size:.9rem;
background:var(--paper);position:sticky;top:0;z-index:5;border-bottom:5px solid var(--line)}
header.site .brand{display:flex;align-items:center;gap:.7rem;font-size:1.15rem;font-weight:700;color:var(--title);margin-right:auto}
header.site .brand:hover{text-decoration:none}
header.site .brand i{width:19px;height:19px;flex:none;border-radius:50%;background:var(--station);border:3px solid var(--ring)}
header.site .brand small{display:block;font-size:.72rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
header.site nav{display:flex;flex-wrap:wrap;gap:.2rem 1.2rem;align-items:center}
header.site nav a{color:var(--muted);font-weight:700}
header.site nav a:hover{color:var(--title);text-decoration:none}
.mode{font:700 .72rem var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);background:none;
border:2px solid var(--rule);border-radius:20px;padding:.3rem .8rem;cursor:pointer}
.mode:hover{color:var(--title);border-color:var(--title)}
main.page{max-width:62rem;margin:0 auto;padding:2rem 1.6rem 5rem}
h1{font-size:2.4rem;line-height:1.12;margin:.3rem 0 .8rem;font-weight:700;color:var(--title);letter-spacing:-.01em}
h2{font-size:1.5rem;line-height:1.2;margin:2.4rem 0 .8rem;font-weight:700;color:var(--title)}
h3{font-size:1.05rem;margin:1.4rem 0 .4rem;font-weight:700;color:var(--title)}
.meta,.small{font-size:.85rem;color:var(--muted)}
.lede{font-size:1.15rem;color:var(--ink);margin-top:0;max-width:64ch}
ul.plain{list-style:none;padding:0;margin:0}ul.ranked .rank{display:inline-block;min-width:3.2em;color:var(--muted,#666);font-variant-numeric:tabular-nums}ul.plain li{padding:.3rem 0;border-bottom:1px solid var(--rule)}
/* calendar: each year a line, each issue a stop on it */
.years{display:grid;grid-template-columns:repeat(auto-fill,minmax(16rem,1fr));gap:1.6rem 2rem;align-items:start}
.year{position:relative;padding-left:1.9rem}
.year::before{content:"";position:absolute;left:7px;top:.7rem;bottom:.2rem;width:5px;border-radius:3px;background:var(--line)}
.year h3{margin:0 0 .3rem;font-size:1.3rem;position:relative}
.year h3::before{content:"";position:absolute;left:calc(-1.9rem);top:.2rem;width:19px;height:19px;border-radius:50%;
background:var(--station);border:3px solid var(--ring);box-sizing:border-box}
.year .mo{display:flex;flex-wrap:wrap;gap:0 .1rem;align-items:baseline}
.year .mo .small{width:2.6rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;font-size:.72rem}
.year a{display:inline-block;margin:0 .45rem .2rem 0;font-size:.88rem;font-weight:700}
.details{margin:1.8rem 0;padding:1.1rem 1.3rem;background:var(--raised);border-radius:4px;font-size:.85rem;line-height:1.5}
.details dt{color:var(--muted);float:left;width:7.5rem;clear:left;font-weight:700;font-size:.72rem;letter-spacing:.1em;
text-transform:uppercase;padding-top:.15rem}.details dd{margin:0 0 .35rem 7.8rem}
.cite{font-size:.9rem;background:var(--paper);border:1px dashed var(--rule);padding:.5rem .7rem;margin-top:.4rem;user-select:all}
.pager{display:flex;justify-content:space-between;gap:1rem;font-size:.88rem;font-weight:700;margin-top:2.2rem;
border-top:1px solid var(--rule);padding-top:.9rem}
.search-box{display:flex;gap:.6rem;flex-wrap:wrap;margin:1.2rem 0}
.search-box input,.search-box select{font:inherit;font-size:1rem;padding:.5rem .9rem;border:2px solid var(--rule);
border-radius:22px;background:var(--field);color:var(--title)}
.search-box input:focus{outline:none;border-color:var(--accent)}
.search-box button{font:700 .85rem var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--paper);
background:var(--accent);border:0;border-radius:22px;padding:.5rem 1.1rem;cursor:pointer}
.search-box input[type=search]{flex:1;min-width:16rem}
.result{padding:.55rem 0;border-bottom:1px solid var(--rule)}.result .small{display:block}
#search{--pagefind-ui-primary:var(--accent);--pagefind-ui-text:var(--ink);--pagefind-ui-background:var(--field);
--pagefind-ui-border:var(--rule);--pagefind-ui-tag:var(--raised);--pagefind-ui-font:var(--sans);--pagefind-ui-border-radius:22px;margin-top:1rem}
#search mark{background:var(--mark);color:inherit}
.warn{font-size:.85rem;background:var(--raised);border-left:5px solid #C99700;padding:.55rem .9rem;border-radius:3px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;animation:none!important}}
/* issue text */
.text{max-width:46rem}
.text p{margin:0 0 1rem}
.text .table-wrap{overflow-x:auto;margin:1rem 0;-webkit-overflow-scrolling:touch}
.text table{border-collapse:collapse;font-size:.85rem;line-height:1.35}
.text th,.text td{border:1px solid var(--rule);padding:.25rem .55rem;vertical-align:top;text-align:left}
.text th{background:var(--raised);color:var(--title)}
.text img{max-width:100%;height:auto}
.pager a{max-width:48%}.pager .next{margin-left:auto;text-align:right}
.jump{display:flex;flex-wrap:wrap;gap:.2rem .8rem;margin:1rem 0 1.6rem;font-size:.9rem;font-weight:700}
.periods{margin-top:2rem;font-size:.9rem;font-weight:700;display:flex;gap:1rem;justify-content:space-between;flex-wrap:wrap}
@media (max-width:900px){header.site{position:static}main.page{padding:1.2rem}}
'''

# dark mode: the same stored choice (and "d" key) as jimclifford.ca, which is the same origin
MODE_HEAD_JS = ("(function(){var s=null;try{s=localStorage.getItem('tube-mode')}catch(e){}"
                "if(s==='dark'||(!s&&matchMedia('(prefers-color-scheme: dark)').matches))"
                "document.documentElement.classList.add('dark')})();")
MODE_JS = r'''
(function(){
  const root=document.documentElement, btn=document.getElementById('mode'); if(!btn) return;
  function sync(){const d=root.classList.contains('dark'); btn.textContent=d?'Light mode':'Dark mode'; btn.setAttribute('aria-pressed',d?'true':'false');}
  function set(d){root.classList.toggle('dark',d); try{localStorage.setItem('tube-mode',d?'dark':'light')}catch(e){} sync();}
  sync(); btn.onclick=()=>set(!root.classList.contains('dark'));
  addEventListener('keydown',e=>{if(e.key==='d'&&!e.metaKey&&!e.ctrlKey&&!e.altKey&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) set(!root.classList.contains('dark'));});
})();
'''

# Task 4's search.html: Pagefind UI over the period search sites, newest first, merged.
SEARCH_JS = r'''
(function(){
  const el=document.getElementById('search'); if(!el || !window.PagefindUI) return;
  const b=JSON.parse(el.dataset.bundles);           // period sites with an index, latest first
  const ui=new PagefindUI({element:'#search', bundlePath:'/'+b[0]+'_search/pagefind/', baseUrl:'/'+b[0]+'/',
    mergeIndex:b.slice(1).map(s=>({bundlePath:'/'+s+'_search/pagefind/', baseUrl:'/'+s+'/'})),
    showImages:false, showSubResults:true, excerptLength:40, pageSize:10, resetStyles:false,
    translations:{placeholder:'Search the text of every issue to 1925'}});
  const q=new URLSearchParams(location.search).get('q'); if(q) ui.triggerSearch(q);
})();
'''


def esc(s):
    return html.escape("" if s is None else str(s), quote=True)


def h(path=""):
    """Root-relative address of a hub page or asset."""
    return f"/{HUB}/{path}"


def asset(name):
    return h("assets/" + name)


def page(title, body, *, extra_head="", scripts=""):
    nav = (f'<a href="{h("archive.html")}">Issues</a><a href="{h("search.html")}">Search</a>'
           f'<a href="{h("index.html")}">Colonial appointments</a><a href="{h("about.html")}">About</a>'
           '<button class="mode" id="mode" type="button" aria-pressed="false">Dark mode</button>')
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · {esc(SITE_TITLE)}</title>
<link rel="preload" href="{asset('fonts/AtkinsonHyperlegibleNext-Regular.woff')}" as="font" type="font/woff" crossorigin>
<link rel="stylesheet" href="{asset(CSS_FILENAME)}">{extra_head}
<script>{MODE_HEAD_JS}</script>
</head><body>
<header class="site"><a class="brand" href="{h('archive.html')}"><i aria-hidden="true"></i><span>{esc(SITE_TITLE)}</span></a>
<nav aria-label="Site">{nav}</nav></header>
{body}
<script src="{asset(MODE_FILENAME)}"></script>
{scripts}
</body></html>
'''


def parse_date(row):
    """(year, month, day) from the manifest's 'D Month YYYY'; None if it does not parse."""
    m = re.fullmatch(r"\s*(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\s*", row.get("date") or "")
    if m and m.group(2).capitalize() in MONTHS:
        try:
            d = datetime.date(int(m.group(3)), MONTHS.index(m.group(2).capitalize()) + 1, int(m.group(1)))
            return d.year, d.month, d.day
        except ValueError:
            pass
    return None


def iso_date(row):
    p = parse_date(row)
    return f"{p[0]:04d}-{p[1]:02d}-{p[2]:02d}" if p else ""


_TABLE_OPEN = re.compile(r"<table\b[^>]*>")


def wrap_tables(body_html):
    body_html = _TABLE_OPEN.sub(lambda m: '<div class="table-wrap">' + m.group(0), body_html)
    return body_html.replace("</table>", "</table></div>")


def _pager_link(row, cls, label):
    if row is None:
        return ""
    return (f'<a class="{cls}" href="{esc(row["url"])}" rel="{"prev" if cls == "prev" else "next"}">{label}'
            f'<br><span class="small">{esc(row["title"])}</span></a>')


def issue_page(row, body_html, prev_row, next_row):
    title, date = row["title"], row["date"]
    note = (f'<dt>Date note</dt><dd>{esc(row["date_note"])}</dd>' if row.get("date_note") else "")
    src, tp = row["source_url"], row["text_path"]
    text_url = OCR_REPO_BLOB + tp
    cite = f"Recorded in The Gazette (London Gazette), issue {row['issue']}, {date}"
    iso = iso_date(row)
    sort = f'<span data-pagefind-sort="date:{esc(iso)}" hidden></span>' if iso else ""
    details = f'''<section class="details" data-pagefind-ignore aria-label="Issue details">
<dl><dt>Issue</dt><dd>{esc(title)}</dd><dt>Date</dt><dd>{esc(date)}</dd>{note}
<dt>Pages</dt><dd>{esc(row["scan_pages"])} scan pages; last printed page {esc(row["last_printed_page"])}</dd>
<dt>Sources</dt><dd><a href="{esc(src)}">PDF of the issue at thegazette.co.uk</a> ·
<a href="{esc(text_url)}">OCR text file in ocr_11 on GitHub</a></dd>
<dt>Cite</dt><dd><div class="cite">{esc(cite)}</div></dd></dl>
<p class="warn">This text is machine OCR, uncorrected. Tables in particular may slip, so check anything that matters against the PDF.</p>
</section>'''
    meta = (f'<span data-pagefind-meta="date:{esc(date)}" hidden></span>'
            f'<span data-pagefind-filter="year:{esc(row["year"])}" hidden></span>{sort}')
    pager = (f'<nav class="pager" aria-label="Neighbouring issues">{_pager_link(prev_row, "prev", "← Previous issue")}'
             f'{_pager_link(next_row, "next", "Next issue →")}</nav>')
    body = f'''<main class="page">
<p class="meta"><a href="/{esc(row["site"])}/">All issues of this period</a></p>
<h1>{esc(title)}</h1>
<p class="lede">{esc(date)}</p>
{details}
<article class="text" data-pagefind-body>
{meta}
{wrap_tables(body_html)}
</article>
{pager}
</main>'''
    return page(title, body)


def calendar(rows):
    """Year / month grid of issues, each a link to its page."""
    years = OrderedDict()
    for r in sorted(rows, key=lambda r: (iso_date(r) or f"{r['year']:04d}-00-00", r["issue"])):
        p = parse_date(r)
        y, m = (p[0], p[1]) if p else (r["year"], 0)
        years.setdefault(y, OrderedDict()).setdefault(m, []).append(r)

    def stop(r):
        p = parse_date(r)
        label = str(p[2]) if p else f"no. {r['issue']}"
        return f'<a href="{esc(r["url"])}" title="{esc(r["title"])}, {esc(r["date"])}">{esc(label)}</a>'

    return '<div class="years">' + "".join(
        f'<div class="year" id="y{y}"><h3>{y}</h3>' + "".join(
            f'<div class="mo"><span class="small">{MONTHS[m - 1][:3] if m else "—"}</span>'
            + "".join(stop(r) for r in rs) + "</div>" for m, rs in months.items())
        + "</div>" for y, months in years.items()) + "</div>"


def period_index(site, rows):
    sites = [period_site(s) for s, _ in PERIODS]
    i = sites.index(site)
    start, end = PERIODS[i]
    years = sorted({(parse_date(r) or (r["year"],))[0] for r in rows})
    jump = '<nav class="jump" aria-label="Jump to year">' + "".join(
        f'<a href="#y{y}">{y}</a>' for y in years) + "</nav>"

    def other(j, label):
        if not 0 <= j < len(sites):
            return ""
        s, e = PERIODS[j]
        return f'<a href="/{sites[j]}/">{label} {s}–{e}</a>'
    periods = (f'<nav class="periods" aria-label="Other periods">{other(i - 1, "← Earlier:")}'
               f'<a href="{h("archive.html")}">All issues</a>{other(i + 1, "Later:")}</nav>')
    body = f'''<main class="page">
<h1>The London Gazette, {start}–{end}</h1>
<p class="lede">{len(rows)} issues. Choose a date to read the issue.</p>
{jump}
{calendar(rows)}
{periods}
</main>'''
    return page(f"{start}–{end}", body)


def not_found():
    body = f'''<main class="page"><h1>Page not found</h1>
<p class="lede">There is no such page. Try the <a href="{h('archive.html')}">list of issues</a> or
<a href="{h('search.html')}">search the text</a>.</p></main>'''
    return page("Page not found", body)


def search_site_note(site):
    body = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Search index for {esc(site)}</title></head><body>
<p>This repository holds the search index for <code>{esc(site)}</code> and nothing to read. To search the text of
every issue, use <a href="{h('search.html')}">the search page of The London Gazette: a reading edition</a>.</p>
</body></html>
'''
    return body
