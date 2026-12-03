# Colonial appointments explorer: design (2026-12-03)

A static web page, published with GitHub Pages from this repository, for researchers to explore the London
Gazette appointment records in `data/colonial_appointments/`.

## Scope

**In:**
- Imperial records (11,966) and foreign consular records (21,048), from parser v1.0.
- KG link status for imperial records, from `ickg_links.jsonl.gz`. The page reports whichever linker version
  the data was built with: v2.2 now, v2.3 after its re-run.
- A point map of grounded territories.

**Out (first version):**
- Honours (793) and diplomatic (86) records. They are not evaluated.
- KG person pages. The Imperial Careers KG has no public site to link to.
- Geocoding consular ports that have no territory, such as London and Liverpool.
- Historical boundary maps.
- A narrative or "highlights" section.

## Page

One scrolling page, `docs/index.html`, with four linked views. Every view reads one shared filter state and
redraws when it changes.

1. **Header.**
   - Title, record count for the current filters, and a short accuracy note: imperial parser F1 0.93, and the
     gold sets were annotated by automated reviewers that no person has checked.
   - A link to `kg/anchors/COLONIAL_PILOT_REPORT.md` on GitHub for the full method.
2. **Filter bar.**
   - Subtype: imperial and consular toggles; default is imperial only.
   - Territory: a native select with type-ahead, listing "All territories", "No territory" and the 134
     territories.
   - Text search: case-insensitive substring match over appointee name and office.
   - Appointment kind: the kinds present in the data (appoint, approve, confirm, acting, provisional).
   - Year range: shown as text; set by brushing the timeline.
   - A "Reset filters" control.
3. **Timeline.**
   - Bar chart of records per year, 1686–1960, for all filters except the year range.
   - Brushing sets the year range, and double-clicking clears it.
4. **Map and territory ranking**, side by side; stacked on narrow screens.
   - **Map:** a land outline with no modern borders (Natural Earth 110m land, Equal Earth projection). It has one circle
     per territory with coordinates, with area proportional to the record count under every filter except territory, so the other territories
     stay visible and selectable; the selected territory is highlighted.
     Hovering shows the label and count. Clicking sets the territory filter; clicking again clears it.
   - **Ranking:** the 15 territories with the most records (also ignoring the territory filter), as horizontal bars, plus a separate "No territory"
     bar for records without `territory_norm`. Clicking a bar sets the territory filter.
5. **Record table.**
   - Columns: date, appointee, office, territory (`territory_norm`, else the printed territory in muted text),
     kind, and KG status (imperial only: linked, possible, unlinked).
   - 50 rows per page; date order, with an ascending/descending toggle.
   - Clicking a row expands it to show:
     - the verbatim `evidence` text;
     - the predecessor, if any;
     - whether the date is the dateline or the issue date;
     - the issue number and notice ID;
     - a link to the issue on thegazette.co.uk.
6. **Download.** "Download filtered CSV" exports the filtered records. Evidence is included if it is already
   loaded; otherwise the needed decade files are fetched first.
7. **Footer.**
   - Data versions: the parser version, read from the data, and the linker version, passed to the build
     (`--linker-version`) because the links file doesn't record it.
   - Licence: code MIT, data CC0.
   - Source attribution: "Source: The London Gazette (thegazette.co.uk). Contains public sector information
     licensed under the Open Government Licence v3.0."
   - A link to open an issue for corrections or removal.

Year for each record: the dateline year if present, else the issue year. `date_basis` (`dateline` or
`published`) is stored so the detail view can say which was used.

## Data build

`explorer/build_data.py` uses the Python standard library only. It reads
`data/colonial_appointments/colonial_appointments.jsonl.gz`, `ickg_links.jsonl.gz` and
`explorer/territory_coords.csv`, and writes to `docs/data/`:

| File | Content | Loaded |
|---|---|---|
| `records.json` | Columnar arrays for all included records: `id`, `date`, `year`, `basis`, `subtype` (code), `kind` (code), `terr` (index into territories, or -1), `terr_printed`, `name`, `office`, `link` (code: linked, possible, unlinked; -1 for consular). Lookup tables for the codes. | On page load |
| `evidence_<decade>.json` | `record_id` → `{evidence, predecessor, issue, notice_id, period}`, where `period` is the record's territorial-evolution entity and years (it varies by date within one territory) for records in that decade | When a row from that decade is expanded, or for CSV export |
| `territories.json` | Index → `{label, qid, lat, lon}` for the 134 territories; `lat`/`lon` null when there are no coordinates | On page load |
| `meta.json` | Build date, parser and linker versions, record counts by subtype | On page load |

**Build checks.** The script exits non-zero if:
- the record counts per subtype differ from the source;
- any record ID is duplicated;
- any `territory_norm` in the records is missing from `territory_coords.csv`.

It also warns (without failing) about records whose dateline year is more than a year from the issue year,
and about territorial periods that don't cover the record's year. Those periods come from upstream territory
resolution and are omitted (`period` is null) rather than shown wrong. Open-ended periods read
"Name (from 1609)". In `territories.json`, `qid` is the records' own `territory_qid` for that territory.

It prints the territories whose coordinates are null. These appear in the ranking and the table but not on the
map.

## Territory coordinates

`explorer/territory_coords.csv` has the columns `label, qid, lat, lon, source, note` and is checked into the
repository.

- `explorer/fetch_coords.py` fills it once. It queries Wikidata SPARQL for coordinate location (P625) of each
  territory's existing QID, falling back to the QID of its territorial-evolution entity when the territory has
  none (e.g. the American colonies). The QIDs are already grounded, so this is a lookup by ID, not a name search.
- Rows with no P625 are filled by hand (`source=manual`) with a representative point (the capital or main
  port), and `note` says which.
- Map points are seats of government, not centroids. Where Wikidata's P625 is a centroid far from the capital
  (e.g. Province of Canada, Western Australia), the row is overridden by hand with the colonial-period capital.
- Rows whose point came from the territorial-evolution fallback QID say so in `note`
  (`via territorial-evolution QID <Q>`), so they can be audited.
- A person reviews the whole CSV once before the first publication.

## Front end

- `docs/index.html`, `docs/style.css` and small ES modules in `docs/js/`. No framework and no bundler. The build
  scripts live in `explorer/` (not `site/`, which would shadow Python's standard-library `site` module).
- D3 (v7), topojson-client and `land-110m.json` from world-atlas are copied into `docs/vendor/`, with their
  licence files. The page makes no third-party requests at runtime.
- **State.** One filter state object. Each view has a `render(filteredIndices)` function, and filtering is a
  single pass over the columnar arrays. That is ~33,000 rows, which is fast enough to run on every input change.
  Text search is debounced by 150 ms.
- **Appearance.** Colours come from CSS custom properties with light and dark values (`prefers-color-scheme`).
  One accent colour is used for data marks; muted grey is used for "No territory" and unselected marks.
- **Accessibility.**
  - The filters are native form controls.
  - The table is a real `<table>`.
  - Map circles and ranking bars are keyboard-focusable and have text labels.
  - The timeline brush has an equivalent pair of year inputs.
- **Errors.** If a data file fails to load, the page shows an inline message naming the file. The rest of the
  page keeps working where it can, e.g. the table without evidence.

## Gazette links

Issue links use `https://www.thegazette.co.uk/London/issue/<issue>`, which opens the issue as a PDF (checked in
a browser; the site blocks automated checks). The link text says "(PDF)". Records carry no page number, so
links go to the issue, not the page.

## Publishing

- Set GitHub Pages to serve `/docs` from `main`.
- Add `docs/.nojekyll` so files are served as-is.
- `docs/specs/` is therefore public too. This is acceptable for a public repository.
- To update the site, run `python3 explorer/build_data.py --linker-version v2.2` and commit `docs/data/`. Do this again after linker v2.3
  is run on the full data.

## Testing

- **Build checks:** as above.
- **Unit tests:** pytest for the build and coordinate scripts; `node --test` for the browser modules that
  don't touch the page (filtering, decoding, CSV).
- **Manual check in a local server** (`python3 -m http.server -d docs`), in light and dark mode and at a
  narrow width:
  - the filter combinations update all four views consistently;
  - the total matches the record count;
  - expanding rows from three different decades loads their evidence;
  - the CSV export opens with the expected rows.
- **Spot check** five records against their Gazette issue pages.

## Open questions

None. The deferred items are listed under Scope.
