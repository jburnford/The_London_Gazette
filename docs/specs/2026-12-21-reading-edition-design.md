# London Gazette reading edition: design (2026-12-21)

A static reading edition of the London Gazette OCR text in [ocr_11](https://github.com/jburnford/ocr_11), for issues
up to the end of 1925. It is published with GitHub Pages at jimclifford.ca and follows the layout and design of the
Economist reading edition ([jburnford/the_economist](https://github.com/jburnford/the_economist)).

## Scope

**In:**
- Every ocr_11 issue whose manifest `year` is 1925 or earlier: 28,656 issues, 4.64 GB of Markdown.
- One page per issue, showing the text in full.
- Full-text search across all periods.
- Links from the hub's issue archive to the reading pages.

**Out (first version):**
- Notice-level pages or anchors. The 5.06 million segmented notices are not used.
- Issues after 1925. The Gazette's own site covers the twentieth century well; the archive keeps linking those
  issues to their PDFs.
- Page images. The text has no page breaks, so a scan cannot follow the text. Each issue links to its PDF on
  thegazette.co.uk.
- Corrected text, and tags such as the Economist's commodities and places.
- Restyling the appointments explorer (`docs/index.html`). It only gets the shared site links.

## Sites

The edition has the Economist's three kinds of site, all served from jimclifford.ca, so every link is
root-relative.

**Hub: the existing `The_London_Gazette` repository (`docs/`).**
- `archive.html`: the issue list, now the edition's front page.
  - Each issue to 1925 links to its reading page, and every issue still links to its PDF.
  - It takes its dates from the ocr_11 manifest, which corrects eight misdated issues, instead of from
    `data/issues/issues.csv` with one hand-made fix.
- `search.html` (new): Pagefind search that merges the period indexes in the browser, as the Economist does.
- `about.html` (new): the source, the OCR method and its limits, the licence and how to cite.
- `assets/` (new): the shared CSS, the fonts and the small scripts for every reading site.
- `index.html`, the appointments explorer, is unchanged apart from the site links.

**Period sites: nine repositories, `the_london_gazette_<start>_<end>`.**
- `index.html`: the period's issues, by year and month.
- `issues/<issue number>.html`: one issue.
- `404.html`.

**Search sites: nine repositories, `the_london_gazette_<start>_<end>_search`.**
- `pagefind/`: the period's index. It is kept out of the period site so that the pages and the index each stay
  under the 1 GB GitHub Pages limit.
- `index.html`: a note pointing to the hub.

### Periods

Every issue's address contains its period, so these boundaries never change once published. An issue belongs to a
period by its manifest `year` (the year as printed; before 1752 most issues follow the Old Style year).

| Period | Issues | Markdown | Expected pages | Expected index |
|---|---|---|---|---|
| 1665–1799 | 14,159 | 381 MB | ~390 MB | ~160 MB |
| 1800–1839 | 4,475 | 618 MB | ~640 MB | ~250 MB |
| 1840–1859 | 2,526 | 659 MB | ~680 MB | ~270 MB |
| 1860–1869 | 1,230 | 512 MB | 526 MB (measured) | 209 MB (measured) |
| 1870–1879 | 1,223 | 493 MB | ~510 MB | ~200 MB |
| 1880–1889 | 1,182 | 417 MB | ~430 MB | ~170 MB |
| 1890–1899 | 1,124 | 403 MB | ~420 MB | ~170 MB |
| 1900–1909 | 1,025 | 441 MB | ~460 MB | ~180 MB |
| 1910–1925 | 1,712 | 716 MB | ~740 MB | ~300 MB |

The measured figures come from a pilot on spark. Pagefind indexed the 1860s in 28 seconds and used 11.4 GB of
memory at its peak. That is why the build runs on spark, not in WSL, where it crashed.

## Issue page

Address: `/the_london_gazette_<period>/issues/<issue>.html`, e.g. `/the_london_gazette_1840_1859/issues/21059.html`.
The issue number is the stable identifier.

**Header**
- The shared site header: brand, then Issues (the archive), Search, Colonial appointments (the explorer), About,
  and the dark-mode button.
- Dark mode uses the same stored choice (`tube-mode` in localStorage) and the same `d` key as jimclifford.ca and
  the Economist edition.

**Details** (`data-pagefind-ignore`)
- The title (`The London Gazette, no. 21059`; *The Oxford Gazette* for nos. 1–23) and the date.
- `date_note` where the manifest has one.
- Scan pages and the last printed page number.
- A link to the issue PDF on thegazette.co.uk (`source_url`), and a link to the issue's text file in ocr_11.
- A citation in The Gazette's suggested form: "Recorded in The Gazette (London Gazette), issue 21059,
  15 January 1850".
- A one-line warning that the text is machine OCR, uncorrected, and that tables may slip.

**Text** (`data-pagefind-body`)
- The ocr_11 Markdown rendered with python-markdown.
- Images become their alt text in brackets, e.g. "[Image: Royal Coat of Arms …]".
- Raw HTML in the text (mostly Chandra's tables) is passed through an allowlist:
  - `table thead tbody tr th td br b i u sup sub p hr ol ul li del small span div`;
  - only `colspan` and `rowspan` survive as attributes;
  - anything else is escaped as text.
- `<math>` content is shown as plain text.

**Pager**
- Previous and next issue by issue number, crossing period boundaries.

**Search metadata**
- Pagefind meta `date` and a `year` filter.
- A `date` sort key, so results can be sorted by date.

## Period index page

- The period's issues as a year-by-month calendar, each issue linking to its page.
- The calendar uses the Economist's "line and stations" style.
- Links to the neighbouring periods and to the hub.

## Search

- `search.html` on the hub loads Pagefind UI from the newest period's search site.
- It merges the other eight indexes (`mergeIndex`), each with its own `baseUrl`, exactly as the Economist's
  `search.js` does.
- `?q=` runs a search on load.
- The year filter narrows results across periods.

## Design

- The Economist edition's design language: its CSS custom properties (light and dark), the Atkinson Hyperlegible
  Next fonts (OFL, self-hosted in the hub's `assets/fonts/`), the header, and the calendar.
- The CSS is copied into this repository's builder and adapted, not shared at runtime, so the two editions can
  change independently.
- The pages make no third-party requests. The only external links are to thegazette.co.uk and GitHub.

## Build

`reading/build_reading_site.py` in this repository.
- **Code:** Python standard library plus `markdown` (python-markdown, already on spark and in WSL).
- **Input:** an ocr_11 clone (`--ocr-root`).
- **Output:** `<out>/<site>/` for the 9 period sites and 9 search sites, plus the hub's `search.html`,
  `about.html` and `assets/` written into `docs/`.
- **Search indexes:** with `--pagefind`, each period is indexed by the Pagefind 1.6.0 binary into its search site.
  The binary is the release build, its checksum verified, in `~/gazette_reading/tools/` on spark.
- **Where it runs:** on spark (aarch64, 121 GB of memory), against a full ocr_11 clone there. Spark has GitHub
  access.

**Checks** (the build exits non-zero and writes nothing on failure):
- every manifest issue to 1925 has exactly one page, and no other pages exist;
- every pager and calendar link resolves to a page that exists;
- no site exceeds 950 MB, as a margin under the 1 GB Pages limit;
- the sanitizer leaves no tag outside the allowlist.

**Publishing:** `reading/publish.sh`.
- It creates any missing repository (public) with `gh`, copies the site into a clone, commits and pushes, then
  enables Pages from `main` `/`.
- Pushes are under 2 GB each.
- Re-publishing replaces a site's files.
- The hub changes go through this repository as usual.

## Testing

- **pytest** for the renderer:
  - the sanitizer (allowed tags, stripped attributes, escaped tags);
  - images to alt text;
  - the page template;
  - the period of an issue, including boundary years;
  - the pager across period boundaries;
  - the archive linking (to 1925 versus after).
- **Build checks:** as above.
- **Browser check on a local server** that serves `<out>` and `docs/` together (links are root-relative):
  - an issue page in light, dark and narrow layouts;
  - a table-heavy 1820s issue;
  - the pager across a period boundary;
  - search finding a term in two periods;
  - the archive's reading links.
- **Live check after publishing:** five issues from different centuries load, and search works.
