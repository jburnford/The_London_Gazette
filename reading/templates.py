"""Page templates, CSS and JS for the reading edition.

Every link is root-relative. The hub lives at /The_London_Gazette/; assets load from its assets/ directory.
Manifest fields are escaped with html.escape; the issue text arrives already sanitized.
"""
import datetime
import html
import re
from collections import OrderedDict

from .sites import HUB, LAST_YEAR, PERIODS, SITE_PREFIX, period_site

SITE_TITLE = "The London Gazette: a reading edition"
CSS_FILENAME = "site.css"      # written by the builder to <hub>/assets/site.css
MODE_FILENAME = "mode.js"      # written to <hub>/assets/mode.js
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
OCR_REPO_BLOB = "https://github.com/jburnford/ocr_11/blob/main/"

CSS = r'''
@font-face{font-family:"Atkinson Next";src:url("fonts/AtkinsonHyperlegibleNext-Regular.woff") format("woff");font-weight:400;font-display:swap}
@font-face{font-family:"Atkinson Next";src:url("fonts/AtkinsonHyperlegibleNext-Bold.woff") format("woff");font-weight:700;font-display:swap}
/* the design language of jimclifford.ca: its palette, type, dark mode, and the site drawn as a line with stations.
   The Gazette rides the rust "London" line of the home page's research map. */
:root{--paper:#FDFCF9;--raised:#F6F4EE;--title:#22272B;--ink:#404040;--muted:#5C6166;--rule:#D9D5CB;--accent:#1F5F96;
--line:#A8462A;--station:#FDFCF9;--ring:#22272B;--mark:#F3E7C4;--field:#FFFFFF;
--sans:"Atkinson Next","Atkinson Hyperlegible",Arial,sans-serif;--serif:var(--sans)}
html.dark{--paper:#1C1B19;--raised:#24231F;--title:#E8DFCB;--ink:#C4C3C0;--muted:#9A9790;--rule:#3A3935;--accent:#6699D3;
--line:#DC7559;--station:#1C1B19;--ring:#E8DFCB;--mark:#4A4230;--field:#24231F}
*{box-sizing:border-box}html,body{margin:0;background:var(--paper);color:var(--ink)}
body{font:18px/1.55 var(--sans)}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline;text-underline-offset:3px}
b,strong{color:var(--title);font-weight:700}
.skip{position:absolute;left:-9999px}.skip:focus{position:static;display:inline-block;margin:8px;font-weight:700}
/* the frame: a rail down the left, as on jimclifford.ca */
.frame{display:grid;grid-template-columns:250px minmax(0,1fr);overflow-x:clip;max-width:1440px;margin:0 auto}
.rail{position:sticky;top:0;height:100vh;padding:48px 28px 28px 40px;display:flex;flex-direction:column}
.rail .me{font-size:22px;font-weight:700;color:var(--title);margin:0;line-height:1.2}
.rail .me a{color:inherit}.rail .me a:hover{text-decoration:none}
.rail .role{font-size:14px;color:var(--muted);margin:4px 0 34px;line-height:1.35}
.stops-nav{list-style:none;margin:0;padding:0;position:relative}
.stops-nav::before{content:"";position:absolute;left:7px;top:10px;bottom:10px;width:5px;border-radius:3px;background:var(--line)}
.stops-nav li{position:relative}
.stops-nav a{display:flex;align-items:center;gap:16px;padding:7px 0;color:var(--muted);font-size:16px;font-weight:700}
.stops-nav a:hover{color:var(--title);text-decoration:none}
.stops-nav i{width:19px;height:19px;flex:none;border-radius:50%;background:var(--station);border:3px solid var(--ring);position:relative;transition:transform .15s}
.stops-nav a.on{color:var(--title)}
.stops-nav a.on i{background:var(--ring);box-shadow:0 0 0 3px var(--station) inset;transform:scale(1.25)}
.rail .foot{margin-top:auto;font-size:14px;color:var(--muted);line-height:1.5}
.mode{margin-top:14px;font:700 13px var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);
background:none;border:2px solid var(--rule);border-radius:20px;padding:6px 14px;cursor:pointer}
.mode:hover{color:var(--title);border-color:var(--title)}
.label{margin:0 0 6px;font-size:15px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
main.page{padding:56px 56px 120px 40px;min-width:0;max-width:66rem}
h1{font-size:52px;line-height:1.05;margin:4px 0 18px;font-weight:700;color:var(--title);letter-spacing:-.015em}
h2{font-size:32px;line-height:1.15;margin:56px 0 20px;font-weight:700;color:var(--title)}
h3{font-size:1.05rem;margin:1.4rem 0 .4rem;font-weight:700;color:var(--title)}
.meta,.small{font-size:.85rem;color:var(--muted)}
.lede{font-size:24px;line-height:1.3;color:var(--ink);margin-top:0;max-width:64ch}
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
.passage{margin:.4rem 0 0;padding:.1rem 0 .1rem .9rem;border-left:4px solid var(--rule);font-size:.88rem;line-height:1.5;max-width:46rem}
ol.notices{list-style:none;padding:0;margin:0}ol.notices>li{padding:.9rem 0;border-bottom:1px solid var(--rule)}
ol.notices p{margin:0}
.controls{display:flex;gap:.6rem 1rem;flex-wrap:wrap;align-items:center;margin:1rem 0;font-size:.9rem}
.controls select{font:inherit;padding:.3rem .6rem;border:2px solid var(--rule);border-radius:16px;background:var(--field);color:var(--title)}
.more{font:700 .85rem var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--accent);background:none;
border:2px solid var(--rule);border-radius:22px;padding:.5rem 1.1rem;margin-top:1rem;cursor:pointer}
.warn{font-size:.85rem;background:var(--raised);border-left:5px solid #C99700;padding:.55rem .9rem;border-radius:3px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;animation:none!important}}
/* issue text */
.nw{white-space:nowrap}
.text{max-width:46rem}
.text h1{font-size:30px;margin:28px 0 12px}.text h2{font-size:24px;margin:28px 0 10px}.text h3,.text h4,.text h5,.text h6{font-size:19px;margin:22px 0 8px}
.text p{margin:0 0 1rem}
.text .table-wrap{overflow-x:auto;margin:1rem 0;-webkit-overflow-scrolling:touch}
.text table{border-collapse:collapse;font-size:.85rem;line-height:1.35}
.text th,.text td{border:1px solid var(--rule);padding:.25rem .55rem;vertical-align:top;text-align:left}
.text th{background:var(--raised);color:var(--title)}
.text img{max-width:100%;height:auto}
.pager a{max-width:48%}.pager .next{margin-left:auto;text-align:right}
.jump{display:flex;flex-wrap:wrap;gap:.2rem .8rem;margin:1rem 0 1.6rem;font-size:.9rem;font-weight:700}
.periods{margin-top:2rem;font-size:.9rem;font-weight:700;display:flex;gap:1rem;justify-content:space-between;flex-wrap:wrap}
@media (max-width:1100px){.frame{grid-template-columns:200px minmax(0,1fr)}.rail{padding:36px 16px 24px 24px}
.rail .role{display:none}.rail .me{margin-bottom:26px;font-size:19px}main.page{padding:40px 28px 100px 16px}h1{font-size:44px}}
@media (max-width:700px){.frame{grid-template-columns:50px minmax(0,1fr)}.rail{padding:22px 0 18px 14px;align-items:flex-start}
.rail .me{display:none}.stops-nav a{padding:12px 14px 12px 0;min-width:44px}
.stops-nav a span{position:absolute;left:34px;white-space:nowrap;background:var(--title);color:var(--paper);font-size:13px;
padding:3px 9px;border-radius:12px;opacity:0;pointer-events:none;transition:opacity .15s;z-index:3}
.stops-nav a:hover span,.stops-nav a:focus span{opacity:1}
.rail .foot{font-size:0}.rail .foot a,.rail .foot br{display:none}
.mode{font-size:0;width:32px;height:32px;padding:0;margin:0;border-radius:50%;border:3px solid var(--ring);
background:linear-gradient(90deg,var(--ring) 50%,transparent 50%)}
main.page{padding:28px 16px 80px 12px}h1{font-size:34px}.lede{font-size:20px}ul.ranked .rank{min-width:2.2em}
.details dt{float:none;width:auto}.details dd{margin:0 0 .5rem}.years{grid-template-columns:1fr}}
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


# the ranked lists of firms and companies: every row comes from a JSON file, sorted, filtered and shown 200 at a time;
# the page itself holds the first 200 for readers without JavaScript
RANK_JS = r'''
(function(){
  const box=document.getElementById('ranked'); if(!box) return;
  const q=document.getElementById('filter'), by=document.getElementById('rank-by'), dec=document.getElementById('decade'),
        more=document.getElementById('more'), count=document.getElementById('count'), ul=box.querySelector('ul');
  const unit=box.dataset.unit||'notice';
  fetch(box.dataset.src).then(r=>r.json()).then(d=>{
    const rows=d.rows, base=d.base;           // row: [id, name, notices, first year, last year, place]
    const span=r=>r[4]-r[3], name=(a,b)=>a[1].localeCompare(b[1]);
    const sorters={n:(a,b)=>b[2]-a[2]||span(b)-span(a)||name(a,b), span:(a,b)=>span(b)-span(a)||b[2]-a[2]||name(a,b),
      first:(a,b)=>a[3]-b[3]||b[2]-a[2]||name(a,b), name:name};
    let view=rows, shown=200;
    function li(r,k){
      const el=document.createElement('li'), rank=document.createElement('span'), a=document.createElement('a'), s=document.createElement('span');
      rank.className='rank'; rank.textContent=(k+1)+'.'; a.href=base+r[0]+'.html'; a.textContent=r[1]; s.className='small';
      const yrs=r[3]===r[4]?String(r[3]):r[3]+'–'+r[4];
      s.textContent=' '+r[2]+' '+unit+(r[2]===1?'':'s')+(r[5]?' · '+r[5]:'')+' · '+yrs;
      el.append(rank,' ',a,s); return el;
    }
    function render(){
      ul.replaceChildren(...view.slice(0,shown).map(li));
      more.hidden=view.length<=shown;
      count.textContent=view.length===rows.length?rows.length.toLocaleString()+' in all':
        view.length.toLocaleString()+' of '+rows.length.toLocaleString();
    }
    function apply(){
      const t=q.value.trim().toLowerCase(), d0=dec.value===''?null:+dec.value;
      view=rows.filter(r=>(!t||r[1].toLowerCase().includes(t)||(r[5]||'').toLowerCase().includes(t))&&
                          (d0===null||(r[3]<=d0+9&&r[4]>=d0)));
      view.sort(sorters[by.value]); shown=200; render();
    }
    q.addEventListener('input',apply); by.addEventListener('change',apply); dec.addEventListener('change',apply);
    more.addEventListener('click',()=>{shown+=500; render();});
    box.querySelector('.controls').hidden=false; apply();
  }).catch(()=>{});
})();
'''


def esc(s):
    return html.escape("" if s is None else str(s), quote=True)


def h(path=""):
    """Root-relative address of a hub page or asset."""
    return f"/{HUB}/{path}"


def asset(name):
    return h("assets/" + name)


BUSINESS_SITE = f"{SITE_PREFIX}_firms"     # the firms and companies, a Pages site of its own


def biz(path=""):
    """Root-relative address of a page on the firms and companies site."""
    return f"/{BUSINESS_SITE}/{path}"


STOPS = [("issues", h("archive.html"), "Issues"), ("search", h("search.html"), "Search"),
         ("firms", biz("firms.html"), "Firms"), ("companies", biz("companies.html"), "Companies"),
         ("appointments", h("index.html"), "Colonial appointments"), ("about", h("about.html"), "About")]


def rail(current=None):
    """The site as a line with stations, down the left, as on jimclifford.ca."""
    on = ' class="on" aria-current="page"'
    stops = "".join(
        f'<li><a href="{href}"{on if key == current else ""} aria-label="{label}">'
        f'<i></i><span>{label}</span></a></li>' for key, href, label in STOPS)
    return f'''<aside class="rail">
<p class="me"><a href="{h('archive.html')}">The London Gazette</a></p>
<p class="role">A reading edition, <span class="nw">1665–{LAST_YEAR}</span></p>
<nav aria-label="Site"><ol class="stops-nav">{stops}</ol></nav>
<div class="foot"><a href="https://jimclifford.ca/">jimclifford.ca</a><br>
<button class="mode" id="mode" type="button" aria-pressed="false">Dark mode</button></div>
</aside>'''


def page(title, body, *, extra_head="", scripts="", current=None):
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · {esc(SITE_TITLE)}</title>
<link rel="preload" href="{asset('fonts/AtkinsonHyperlegibleNext-Regular.woff')}" as="font" type="font/woff" crossorigin>
<link rel="stylesheet" href="{asset(CSS_FILENAME)}">{extra_head}
<script>{MODE_HEAD_JS}</script>
</head><body>
<a class="skip" href="#main">Skip to the text</a>
<div class="frame">
{rail(current)}
{body}
</div>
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


def period_label(site):
    s, e = site.rsplit("_", 2)[-2:]
    return f"{s}–{e}"


def issue_page(row, body_html, prev_row, next_row):
    title, date = row["title"], row["date"]
    note = (f'<dt>Date note</dt><dd>{esc(row["date_note"])}</dd>' if row.get("date_note") else "")
    src, tp = row["source_url"], row["text_path"]
    text_url = OCR_REPO_BLOB + tp
    cite = f"Recorded in The Gazette (London Gazette), issue {row['issue']}, {date}"
    iso = iso_date(row)
    sort = f'<span data-pagefind-sort="date:{esc(iso)}" hidden></span>' if iso else ""
    details = f'''<section class="details" data-pagefind-ignore aria-label="Issue details">
<dl>{note}
<dt>Pages</dt><dd>{esc(row["scan_pages"])} scan pages; last printed page {esc(row["last_printed_page"])}</dd>
<dt>Sources</dt><dd><a href="{esc(src)}">PDF of the issue at thegazette.co.uk</a> ·
<a href="{esc(text_url)}">OCR text file in ocr_11 on GitHub</a></dd>
<dt>Cite</dt><dd><div class="cite">{esc(cite)}</div></dd></dl>
<p class="warn">This text is machine OCR, uncorrected. Tables in particular may slip, so check anything that matters against the PDF.</p>
</section>'''
    meta = (f'<span data-pagefind-meta="date:{esc(date)}" hidden></span>'
            f'<span data-pagefind-filter="decade:{row["year"] // 10 * 10}s" hidden></span>{sort}')
    pager = (f'<nav class="pager" aria-label="Neighbouring issues">{_pager_link(prev_row, "prev", "← Previous issue")}'
             f'{_pager_link(next_row, "next", "Next issue →")}</nav>')
    body = f'''<main class="page" id="main">
<p class="label"><a href="/{esc(row["site"])}/">{esc(period_label(row["site"]))}</a> · Issue {esc(row["issue"])}</p>
<h1>{esc(date)}</h1>
<p class="lede">{esc(title)}</p>
{details}
<article class="text" data-pagefind-body>
{meta}
{wrap_tables(body_html)}
</article>
{pager}
</main>'''
    return page(f"{title}, {date}", body, current="issues")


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
    body = f'''<main class="page" id="main">
<p class="label">The London Gazette</p>
<h1>{start}–{end}</h1>
<p class="lede">{len(rows)} issues. Choose a date to read the issue.</p>
{jump}
{calendar(rows)}
{periods}
</main>'''
    return page(f"{start}–{end}", body, current="issues")


def not_found():
    body = f'''<main class="page" id="main"><h1>Page not found</h1>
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
