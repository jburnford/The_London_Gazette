# The London Gazette, 1665–1960: OCR and structured records

This repository holds the code and the first structured datasets from a full OCR of the *London Gazette*, the
official journal of the British state. It covers every issue from no. 1 (7 November 1665) to no. 42230
(27 December 1960): 32,279 issues, 954,781 pages.

The work has three stages:

1. **OCR.** The page images were transcribed with Chandra 2 (`datalab-to/chandra-ocr-2`) served by vLLM, with
   running headers and footers kept. This ran on an NVIDIA GB10 workstation and on A100 GPUs on the University of
   Saskatchewan's Plato cluster. ([`ocr/`](ocr/))
2. **Notices.** Issues were split into about 5.06 million notices, and the notice types were classified.
   ([`kg/step0/`](kg/step0/))
3. **Structured records.** Parsers turn the formulaic notices into dated records, starting with colonial and
   imperial appointments. These records are then linked to the Imperial Careers knowledge graph, built from the
   Colonial Office List and India Office List. ([`kg/anchors/`](kg/anchors/))

## Data in this repository

| File | Contents |
|---|---|
| [`data/issues/issues.csv`](data/issues/issues.csv) | Every issue: number, publication date, last printed page number, PDF size and file name. The `pages` column is the issue's **last printed page number**, not a page count. |
| [`data/colonial_appointments/colonial_appointments.jsonl.gz`](data/colonial_appointments/) | 33,893 appointment records (parser v1.1): 11,966 imperial (governors, colonial officials, councils, India Office), 21,048 British and foreign consular appointments, 793 honours and 86 diplomatic. Each record keeps the verbatim text it was read from. The schema is in [`kg/anchors/SCHEMA.md`](kg/anchors/SCHEMA.md). |
| [`data/colonial_appointments/ickg_links.jsonl.gz`](data/colonial_appointments/) | For each imperial record, the v2.3 link decision, including 4,031 strong, 48 strong links to duplicate KG entries, 798 possible, 15 ambiguous and 7,074 unlinked. |
| `data/colonial_appointments/review_*.csv` | Review queues: places where the Gazette and the KG disagree on a date, and KG persons that appear to be entered twice. |

The merged layer, with Gazette persons, career facts and attestations of existing KG events, is published in
[jburnford/col_matching](https://github.com/jburnford/col_matching) under `data/gazette/`. That repository also
has the Neo4j loader.

### Not in this repository (too large for GitHub)

| Dataset | Size |
|---|---|
| Chandra 2 OCR output: Markdown, HTML and per-page metadata for all 32,279 issues | 13 GB |
| Segmented notices, `kg_notices/notices_*.jsonl.gz` (5.06M notices) | 1.3 GB |
| Source PDFs, downloaded from thegazette.co.uk | 101 GB |

These are planned for a separate data deposit. The scripts expect them under `/mnt/data/gazette/`. Change those
paths at the top of each script to match your machine.

## Explorer

A static explorer for the imperial and consular appointment records is in [`docs/`](docs/), published with
GitHub Pages at <https://jimclifford.ca/The_London_Gazette/>: a timeline, a map of territories, a territory
ranking and a record table with the Gazette text of each notice. A second page,
[`archive.html`](https://jimclifford.ca/The_London_Gazette/archive.html), lists all 32,279 issues by year from
[`data/issues/issues.csv`](data/issues/issues.csv). The issue links open the Gazette issue as a PDF on
thegazette.co.uk. To rebuild the data after the records, links or issue list change:

    python3 explorer/build_data.py --linker-version v2.3

The build prints warnings, including a count of the records whose territorial period was dropped because it
doesn't cover the record's date (with the periods concerned). Territory coordinates are in
[`explorer/territory_coords.csv`](explorer/territory_coords.csv) (`explorer/fetch_coords.py` refreshes the
Wikidata rows and keeps the manual ones). The vendored d3 and topojson libraries in `docs/vendor/` are refreshed with
[`explorer/vendor.sh`](explorer/vendor.sh), which checks them against
[`explorer/vendor.sha256`](explorer/vendor.sha256). Tests: `python3 -m pytest` and `npm test`
(needs Node 22 or later). To view
it locally: `python3 -m http.server -d docs`.

## Accuracy

The full method and evaluation are in
[`kg/anchors/COLONIAL_PILOT_REPORT.md`](kg/anchors/COLONIAL_PILOT_REPORT.md). In brief:

- **OCR:** Chandra's text agrees with the PDF text layers at a median word overlap of 0.88–0.93. 25 pages in
  21 issues, mostly dense numeric tables from the 1820s, still end at the model's output limit.
- **Appointment parser v1.1**, rerun on the 200 notices held out for v1.0: imperial records reach precision 0.98, recall 0.88
  and F1 0.93. Requiring the name, territory and date to be exactly right as well gives F1 0.76. Recall is poor
  for the 1700s.
- **Linker v2.3**, rerun on the 120 records held out for v2.2: all 67 strong links were correct (recall 0.78). Counting
  possible links too, recall is 0.94.
- **Caveat:** every gold set was annotated by independent Claude subagents (automated, single pass). None has
  been checked by a person yet.

## Repository layout

```
ocr/gb10/          OCR driver used on the GB10 workstation (systemd service, local vLLM)
ocr/plato/         Slurm scripts and drivers for the Plato A100 runs, plus the fix-up passes for capped pages
kg/KG_PLAN.md      overall knowledge-graph plan
kg/step0/          notice segmentation, classification and corpus census (STEP0_REPORT.md)
kg/anchors/        appointment parser, territory gazetteer, KG linker, merge into the Imperial Careers KG
  eval/            parser test sets (dev, test, test2–4), gold annotations, scorer, score files
  eval_link/       linker test sets and gold
  eval_merge/      person-cluster check
  *.frozen_*.py    frozen versions used for held-out scoring (score.py --parser loads them by path)
kg/pilot_bankruptcy/  collection script for the bankruptcy pilot (1770–1869)
explorer/          build scripts for the explorer: territory coordinates, data build, vendored libraries
docs/              the explorer (GitHub Pages), its design spec and implementation plan
data/              the datasets listed above
```

## Copyright, licences and attribution

**Source text.** The Gazette is Crown copyright. Crown copyright in published works lasts 50 years from the end of
the year of publication (Copyright, Designs and Patents Act 1988, s.163(3)(b)). Every issue in this corpus is therefore out
of copyright. The Gazette also makes its content available under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

> Source: The London Gazette (thegazette.co.uk). Contains public sector information licensed under the Open
> Government Licence v3.0.

This project is not endorsed by or affiliated with The Gazette, The Stationery Office or the Crown.

**This repository.** The code is under the MIT licence ([`LICENSE`](LICENSE)). The derived datasets (records,
links, annotations) are dedicated to the public domain under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/); see [`LICENSE-DATA`](LICENSE-DATA). This matches
[jburnford/col_matching](https://github.com/jburnford/col_matching). A citation is welcome but not required.

**Personal data.** The OGL does not cover personal data. These records name historical public office-holders
from the official record of their appointments. The most recent date from 1960, so a few of the people named
may still be living. To have a record corrected or removed, open an issue on this repository.
