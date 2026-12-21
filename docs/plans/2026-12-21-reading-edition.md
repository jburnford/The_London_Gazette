# London Gazette reading edition: implementation plan

> **For agentic workers:** Use usask-foundation:subagent-driven-development to carry out this plan task by task.
> Each task: implementer, then a spec review, then a quality review.

**Design:** [docs/specs/2026-12-21-reading-edition-design.md](../specs/2026-12-21-reading-edition-design.md).

**Goal:** a static reading edition of the ocr_11 issues to 1925, built as:
- the hub (this repository's `docs/`);
- 9 period sites;
- 9 search sites;

all served from jimclifford.ca.

**Reference implementation:** the Economist builder, `/home/jic823/oe-worktrees/economist-parse/scripts/build_economist_site.py`.
Read it for:
- the CSS, page template, dark mode and calendar;
- the search JavaScript;
- how Pagefind is run.

Copy and adapt; do not import from it.

## Global constraints

- **Branch:** work on branch `reading-edition` in the worktree `/home/jic823/The_London_Gazette-reading`. Never
  touch `/home/jic823/The_London_Gazette`, which another session uses on its own branch.
- **Commits:** commit with explicit paths. End each message with a blank line and
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Dependencies:** Python standard library plus `markdown` (python-markdown 3.x). No other packages, and no
  pip installs.
- **ocr_11 input:**
  - Local tests use small fixtures. The sparse clone at `/home/jic823/ocr_11` holds `manifest/` and `text/1860s/`.
  - Full builds run on spark (`ssh spark`) in `~/gazette_reading/`, against a full ocr_11 clone there.
  - Never run Pagefind in WSL: it needs about 12 GB per period and crashed WSL once.
- **No innerHTML from data in JavaScript:**
  - Python templates escape every manifest field with `html.escape`.
  - OCR HTML goes only through the sanitizer.
- **Root-relative links everywhere**, e.g. `/the_london_gazette_1860_1869/issues/21500.html` and
  `/The_London_Gazette/search.html`.
- **Scratch files:** `/tmp/claude-1000/-home-jic823-The-London-Gazette/c7216bff-34c2-485a-9e0d-a6087a5faf34/scratchpad`.

## File structure

```
reading/
  __init__.py
  render.py              Markdown -> safe HTML (sanitizer, images, math)
  sites.py               manifest loading, periods, addresses, pager
  templates.py           CSS, JS, page(), issue page, period index, 404, search-site note, hub pages
  build_reading_site.py  CLI: build, checks, optional Pagefind
  publish.sh             create repos, copy sites, push, enable Pages
  fonts/                 Atkinson Hyperlegible Next .woff (Regular, Bold) and OFL.txt, copied from the Economist builder
tests/reading/
  test_render.py  test_sites.py  test_templates.py  test_build.py
  fixtures/ocr_11/manifest/issues.tsv + text/<decade>/<stem>/<stem>.md.gz   (6-8 tiny issues across boundaries)
docs/  (hub)
  search.html  about.html  assets/site.css  assets/mode.js  assets/search.js  assets/fonts/*   (written by the builder)
  data/reading.json      {"last_year": 1925, "periods": [[1665,1799], ...], "hub": "The_London_Gazette"}
  archive.html, js/archive.js, js/archive-data.js   (modified: reading links)
  js/table.js            (modified: "Read the issue" link for records to 1925)
```

### Key interfaces

- `render.markdown_to_html(text: str) -> str`: safe HTML for one issue's Markdown.
- `render.sanitize(html: str) -> str`: the tag allowlist. Only `colspan` and `rowspan` survive as attributes;
  any other tag is escaped.
- `sites.PERIODS`: the list `[(1665,1799),(1800,1839),(1840,1859),(1860,1869),(1870,1879),(1880,1889),(1890,1899),(1900,1909),(1910,1925)]`.
- `sites.LAST_YEAR`: 1925.
- `sites.period_site(year) -> "the_london_gazette_<s>_<e>"`: raises ValueError outside the periods.
- `sites.issue_url(issue, year) -> "/<site>/issues/<issue>.html"`.
- `sites.load_manifest(ocr_root) -> list[dict]`: rows with `year` at most 1925, sorted by issue, with the fields
  typed.
- `templates.page(title, body, *, extra_head="", scripts="") -> str`.
- `templates.issue_page(row, html_text, prev_row, next_row) -> str`.
- `templates.period_index(site, rows, neighbours) -> str`.
- `build_reading_site.main(argv) -> int`, with these options:
  - `--ocr-root`;
  - `--out`;
  - `--hub-docs` (default `docs/`);
  - `--pagefind PATH-TO-BINARY` (optional);
  - `--only SITE` (optional, repeatable, for trial builds).

## Tasks

### Task 1: Renderer (`reading/render.py`, `tests/reading/test_render.py`)

1. Write the tests first. They cover:
   - Allowed tags survive.
   - `<td colspan="2" style="x" onclick="y">` becomes `<td colspan="2">`.
   - `<script>`, `<img>`, `<a href>` and `<iframe>` are escaped as text.
   - Unbalanced tags don't break the page. Use `html.parser.HTMLParser`, and close the open allowed tags at the end.
   - `![alt](x.webp)` becomes `<em>[Image: alt]</em>`, and an empty alt gives `[Image]`.
   - `<math>x^2</math>` becomes its text, escaped.
   - Markdown headings, emphasis and paragraphs render.
   - An HTML table inside the Markdown keeps its rows.
   - Entities are kept (`&amp;`).
2. Implement:
   - python-markdown with the `tables` extension, then `sanitize()` on the output. Python-markdown passes raw
     HTML blocks through, so sanitizing after rendering covers both.
   - The image substitution runs before Markdown.
3. Run the renderer on 20 real 1860s issues from `/home/jic823/ocr_11` and print the count of escaped tags by
   name, to catch any common tag missing from the allowlist. Report it.
4. Commit.

### Task 2: Sites model (`reading/sites.py`, `tests/reading/test_sites.py`, fixtures)

1. Build a fixture ocr_11 tree of 8 tiny issues. Include:
   - years 1665, 1799, 1800, 1859, 1860, 1925 and 1926 (1926 is excluded);
   - one issue with a `date_note`;
   - one *Oxford Gazette* title.
2. Tests:
   - `period_site` at every boundary;
   - a ValueError for 1664 and 1926;
   - `load_manifest` drops 1926 and sorts by issue;
   - `issue_url`;
   - prev/next across a period boundary.
3. Implement, then commit.

### Task 3: Templates and assets (`reading/templates.py`, `reading/fonts/`, `tests/reading/test_templates.py`)

1. Adapt the Economist CSS. Keep the palette, dark mode, header and calendar. Drop the scan and reader-grid rules.
   Add rules for the issue text:
   - long tables scroll horizontally inside a wrapper (`.text table` gets a wrapping `div.table-wrap`, added in
     render or the template);
   - readable table cells;
   - `max-width` around 46rem for prose.
2. Write `page()`. Its header brand is "The London Gazette: a reading edition". The nav links are:
   - Issues → `/The_London_Gazette/archive.html`;
   - Search → `search.html`;
   - Colonial appointments → `index.html`;
   - About → `about.html`;
   - the dark-mode button.
   Assets load from `/The_London_Gazette/assets/`.
3. Dark mode uses `MODE_HEAD_JS` and `MODE_JS` copied from the Economist builder: the same `tube-mode` key and the
   same `d` key.
4. Write `issue_page()` as the spec's "Issue page" describes:
   - the details block with `data-pagefind-ignore`;
   - the text in `data-pagefind-body`;
   - hidden Pagefind `meta` for the date, a `filter` for the year, and `sort` by date;
   - the citation line;
   - the OCR warning;
   - the pager.
5. Write `period_index()` as a calendar by year and month. Adapt the Economist's `calendar()`, but drop the missing
   weeks: the Gazette appeared several times a week. Write `not_found()` and `search_site_note()`.
6. Copy the fonts and OFL.txt from `/home/jic823/oe-worktrees/economist-parse/scripts/economist_site_fonts/`.
7. Tests:
   - every manifest field is escaped (give it a title containing `<b>`);
   - links are root-relative;
   - the pager omits a missing side;
   - the Pagefind attributes are present.
8. Commit.

### Task 4: Builder CLI and checks (`reading/build_reading_site.py`, `tests/reading/test_build.py`)

1. `main()`:
   - load the manifest;
   - write each period site (index, issues, 404) and each search site's `index.html`;
   - write the hub's `search.html`, `about.html`, `assets/` and `data/reading.json` into `--hub-docs`;
   - with `--pagefind`, run the binary per period:
     `--site <out>/<site> --output-path <out>/<site>_search/pagefind`.
2. Write atomically: build into a temporary sibling, then swap, the same pattern as `explorer/build_data.py`.
3. Checks (each failure raises BuildError and exits 1):
   - the page count equals the manifest rows;
   - no stray files;
   - every `href` starting with `/the_london_gazette_` resolves within `<out>`;
   - no site is over 950 MB;
   - no tag outside the allowlist appears in the text.
   Print the sizes per site.
4. `search.html` follows the Economist's `SEARCH_JS`. The bundles are the 9 search sites, newest first, and the
   placeholder reads "Search the text of every issue to 1925". There is also a year filter.
5. `about.html`:
   - ocr_11 and its README facts (Chandra 2, uncorrected, no page breaks, tables slip, Old Style dates);
   - the OGL v3.0 credit line;
   - how to cite;
   - the 1925 cut-off and why (thegazette.co.uk covers the twentieth century);
   - links to ocr_11, this repository and jimclifford.ca/ocr.
6. Tests: a full build on the fixtures into `tmp_path`, with the checks passing. Each check must fail on a
   corrupted output, which can be monkeypatched.
7. Trial build in WSL without Pagefind, on the 1860s only (`--only the_london_gazette_1860_1869`), using the local
   sparse clone. Report sizes and time.
8. Commit.

### Task 5: Hub links (`docs/archive.html`, `docs/js/archive*.js`, `docs/js/table.js`, `explorer/build_data.py`)

1. `explorer/build_data.py`: replace `ISSUE_DATE_FIXES` with the eight corrections the ocr_11 manifest makes, as
   its `date_note` describes:
   - 1486 → 1679-02-12
   - 1539 → 1680-08-16
   - 1829 → 1683-05-28
   - 19748 → 1839-07-05
   - 20684 → 1846-12-18
   - 25639 → 1886-11-02
   - 27065 → 1899-03-24
   - 40511 → 1955-06-14
   Update its tests. Rebuild `docs/data/issues.json` with `--linker-version v2.2`. That must match the committed
   `meta.json` linker; check with `git show main:docs/data/meta.json`. Only `issues.json` should change. If
   `records.json` changes, stop and report: the source data may have changed under you.
2. The archive page loads `data/reading.json`. Issues whose year is at most `last_year` get a "Read" link to their
   reading page beside the PDF link. Pure helpers go in `archive-data.js` with node tests (`readingURL(issue,
   year, periods)`).
3. In the explorer's expanded record row, records dated to 1925 get "Read the issue" beside the PDF link. Use the
   same helper.
4. Add the shared site links (Issues, Search, Colonial appointments, About) to the explorer's and the archive's
   existing nav. Keep their current styles.
5. Run `npm test` and `python3 -m pytest tests -q`. Check in a browser that the archive links point to the right
   addresses. The reading sites aren't built locally yet, so a 404 is expected.
6. Commit.

### Task 6: Full build on spark (no publishing)

1. On spark:
   - clone ocr_11 in full into `~/gazette_reading/ocr_11`. Replace the pilot's partial copy, after looking at it;
   - copy the worktree's `reading/` to `~/gazette_reading/code/`, or clone the branch.
2. Run the full build with `--pagefind ~/gazette_reading/tools/pagefind` into `~/gazette_reading/out/`. Record:
   - the time;
   - the peak memory per Pagefind run;
   - every site's size;
   - every check's result.
3. Copy back to WSL only what is needed for a browser check: the hub files, the 1820s, 1840s and 1860s period and
   search sites, and the 1910s. Do not copy everything.
4. Serve `<out>` and `docs/` together under one root, so that `/The_London_Gazette/` and `/the_london_gazette_*` both
   resolve. Check:
   - an issue page in light, dark and 375 px layouts;
   - a table-heavy 1820s issue;
   - the pager across the 1859/1860 boundary;
   - search across two periods;
   - the archive's Read links.
5. Commit the generated hub files: `docs/search.html`, `docs/about.html`, `docs/assets/` and
   `docs/data/reading.json`.

### Task 7: Publish (needs the user's go-ahead first)

1. Show the user the size table and three screenshots. Ask before creating any repository: this creates 18 public
   repos.
2. After approval, `reading/publish.sh` runs on spark. For each of the 18 sites it:
   - runs `gh repo create jburnford/<site> --public`, unless the repo exists;
   - copies the site into a fresh clone;
   - adds a README in the Economist style;
   - adds `.nojekyll`;
   - commits and pushes;
   - enables Pages from `main` `/`.
3. Merge `reading-edition` into `main` and push. This publishes the hub changes.
4. Live check: five issues from different centuries, search, and the archive's Read links. Run it in headless
   chromium against https://jimclifford.ca.
