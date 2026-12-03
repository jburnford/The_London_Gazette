# Colonial appointments explorer implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use usask-foundation:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Status (2026-12-03):** implemented on branch `explorer`. Code reviews after each task changed details that
> this plan does not show (e.g. frozen view state, roving tabindex on the map, atomic build writes, CSV formula
> guard, period checks), and the expected test counts here are out of date. The code and the design spec are
> the current reference.

**Goal:** A static GitHub Pages explorer (`docs/`) for the 33,014 imperial and consular appointment records,
with a timeline, point map, territory ranking, record table with Gazette evidence, and CSV download.

**Architecture:**
- Two standard-library Python scripts in `explorer/`:
  - one writes territory coordinates;
  - one turns `data/colonial_appointments/` into compact JSON in `docs/data/`.
- The page is plain HTML and CSS plus small ES modules in `docs/js/`:
  - pure modules (no DOM): filtering, decoding, CSV;
  - one module per view;
  - `main.js` wires them to a single filter state.
- D3 and the world outline are vendored into `docs/vendor/`.

**Tech stack:**
- Python 3.12 (standard library) and pytest 9.
- Node 22 (`node --test`) for tests only.
- D3 7.9.0, topojson-client 3.1.0, world-atlas 2.0.2 (`land-110m.json`).

**Spec:** `docs/specs/2026-12-03-appointments-explorer-design.md`

## Global constraints

- **Records:** subtypes `imperial` and `foreign_consular` only. Honours and diplomatic records are excluded.
- **Record year:** the dateline year if `dateline_date` is set, else the issue year from `pub_date`
  (`"22 May 1897"`). `date_basis` is `dateline` or `published`.
- **Python in `explorer/`:** standard library only. Tests use pytest. The directory is `explorer/`, never `site/`
  (that would shadow Python's `site` module).
- **Front end:**
  - No framework and no bundler.
  - Vendored libraries only: no third-party requests at runtime, and no CDN `<script>` tags.
  - Never put data into `innerHTML`; use `textContent` and DOM methods.
- **Defaults and sizes:** imperial only; 50 table rows per page; top 15 territories in the ranking; text search
  debounced by 150 ms.
- **Copy:**
  - Sentence case; no "please", "successfully" or exclamation marks.
  - Attribution line verbatim: "Source: The London Gazette (thegazette.co.uk). Contains public sector
    information licensed under the Open Government Licence v3.0."
- **Gazette issue link:** `https://www.thegazette.co.uk/London/issue/<issue>`.
- **Wikidata:**
  - Coordinates are looked up by existing QID through SPARQL only.
  - To find a city QID for a manual row, use the WikidataMCP vector search (`search_items`), never the
    `wbsearchentities` REST API.
  - The request User-Agent names no person or project.
- **Git:**
  - Work on branch `explorer`.
  - The working tree already holds unrelated uncommitted changes (the linker fixes, one of them staged).
    Always commit with explicit paths (`git commit -m "…" -- <paths>`) so they are never swept in.
  - End every commit message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## File structure

| Path | Responsibility |
|---|---|
| `explorer/fetch_coords.py` | Territory → QID (own, else territorial-evolution QID); Wikidata P625 lookup; merge into the CSV, keeping manual rows |
| `explorer/territory_coords.csv` | `label, qid, lat, lon, source, note` for all 134 territories (checked in, reviewed by a person) |
| `explorer/build_data.py` | Records + links + coords → `docs/data/*.json`, with build checks |
| `explorer/vendor.sh` | Downloads the pinned D3, topojson-client and world outline (plus licences) into `docs/vendor/` |
| `tests/explorer/conftest.py`, `test_fetch_coords.py`, `test_build_data.py` | pytest |
| `package.json` | `"type": "module"` and `npm test` → `node --test` |
| `tests/js/fixture.js`, `state.test.js`, `data.test.js`, `csv.test.js` | node tests for the pure modules |
| `docs/index.html`, `docs/style.css`, `docs/.nojekyll` | Page shell, styling (light and dark), Pages config |
| `docs/js/data.js` | Fetching, decoding `records.json`, evidence cache, `decadeOf`, `issueURL` |
| `docs/js/state.js` | Filter state, `filterIndices`, `countBy`, `topTerritories` |
| `docs/js/csv.js` | CSV building |
| `docs/js/timeline.js`, `map.js`, `ranking.js`, `table.js` | One view each: `create…()` returns `{ update(view) }` |
| `docs/js/main.js` | Loads data, binds the filter controls, owns the state, calls every view's `update` |

**The view contract** (used by Tasks 3–7). `render()` in `main.js` calls `update(view)` on every view, with:

```js
view = {
  data,            // decoded records (see decodeRecords in Task 3)
  territories,     // array of {label, qid, lat, lon}
  meta,            // meta.json
  land,            // world-atlas topology, or null
  state,           // {imperial, consular, territory, kind, text, from, to}
  idx,             // indices matching every filter
  idxNoYears,      // every filter except the year range (timeline)
  idxNoTerritory,  // every filter except territory (map, ranking)
}
```

---

### Task 1: Territory coordinates

**Files:**
- Create: `explorer/fetch_coords.py`, `explorer/territory_coords.csv` (generated, then completed by hand)
- Test: `tests/explorer/conftest.py`, `tests/explorer/test_fetch_coords.py`

**Interfaces:**
- Produces `explorer/territory_coords.csv`, with header `label,qid,lat,lon,source,note`.
  - `source` is one of `wikidata`, `manual` or `missing`.
  - `lat` and `lon` are 4-decimal strings, or empty.
- Produces these functions (used only here and in tests):
  - `collect_territories(records) -> dict[str, str | None]`
  - `parse_point(s) -> tuple[float, float] | None`
  - `parse_sparql(result) -> dict[str, tuple[float, float]]`
  - `sparql_query(qids) -> str`
  - `merge(existing, territories, coords) -> list[dict]`
  - `read_csv(path) -> dict[str, dict]`
  - `write_csv(path, rows)`

- [ ] **Step 0: Branch**

```bash
cd /home/jic823/The_London_Gazette && git switch -c explorer
```

- [ ] **Step 1: Write the failing tests**

`tests/explorer/conftest.py`:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "explorer"))
```

`tests/explorer/test_fetch_coords.py`:

```python
import pytest

import fetch_coords as fc


def r(label, qid=None, ee=None, subtype="imperial"):
    return {"subtype": subtype, "territory_norm": label, "territory_qid": qid,
            "territory_period": {"ee_qid": ee} if ee else None}


def test_collect_prefers_own_qid():
    assert fc.collect_territories([r("Jamaica", "Q766", "Q9")]) == {"Jamaica": "Q766"}


def test_collect_falls_back_to_most_common_ee_qid():
    recs = [r("Virginia", ee="Q2"), r("Virginia", ee="Q1"), r("Virginia", ee="Q1")]
    assert fc.collect_territories(recs) == {"Virginia": "Q1"}


def test_collect_keeps_territories_with_no_qid():
    assert fc.collect_territories([r("Minorca")]) == {"Minorca": None}


def test_collect_ignores_other_subtypes_and_blank_territories():
    assert fc.collect_territories([r("Malta", "Q233", subtype="honour_order"), r(None, "Q1")]) == {}


def test_parse_point():
    assert fc.parse_point("Point(-77.5 18.25)") == (18.25, -77.5)
    assert fc.parse_point("not a point") is None


def test_parse_sparql_first_sorted_point_wins():
    res = {"results": {"bindings": [
        {"item": {"value": "http://www.wikidata.org/entity/Q766"}, "coord": {"value": "Point(-76.8 18.0)"}},
        {"item": {"value": "http://www.wikidata.org/entity/Q766"}, "coord": {"value": "Point(-77.3 17.9)"}},
    ]}}
    assert fc.parse_sparql(res) == {"Q766": (17.9, -77.3)}


def test_sparql_query_lists_values_sorted():
    assert "VALUES ?item { wd:Q1 wd:Q2 }" in fc.sparql_query(["Q2", "Q1"])


def test_sparql_query_rejects_bad_qids():
    with pytest.raises(ValueError):
        fc.sparql_query(["Q1", "Q1 } DROP"])


def test_merge_keeps_manual_rows_and_marks_missing():
    manual = {"label": "Minorca", "qid": "", "lat": "39.8885", "lon": "4.2658", "source": "manual",
              "note": "capital: Mahón"}
    rows = fc.merge({"Minorca": manual}, {"Jamaica": "Q766", "Minorca": None, "Virginia": "Q5"},
                    {"Q766": (18.0, -77.0)})
    assert rows == [
        {"label": "Jamaica", "qid": "Q766", "lat": "18.0000", "lon": "-77.0000", "source": "wikidata", "note": ""},
        manual,
        {"label": "Virginia", "qid": "Q5", "lat": "", "lon": "", "source": "missing",
         "note": "no coordinate location (P625) on this QID"},
    ]


def test_merge_no_qid_note():
    assert fc.merge({}, {"Minorca": None}, {})[0]["note"] == "no QID"


def test_csv_round_trip(tmp_path):
    path = tmp_path / "coords.csv"
    rows = fc.merge({}, {"Jamaica": "Q766"}, {"Q766": (18.0, -77.0)})
    fc.write_csv(path, rows)
    assert fc.read_csv(path) == {"Jamaica": rows[0]}
    assert fc.read_csv(tmp_path / "absent.csv") == {}
```

- [ ] **Step 2: Run the tests to check they fail**

Run: `python3 -m pytest tests/explorer/test_fetch_coords.py -v`
Expected: collection error, `ModuleNotFoundError: No module named 'fetch_coords'`.

- [ ] **Step 3: Implement `explorer/fetch_coords.py`**

```python
"""Fill explorer/territory_coords.csv with a point for every territory in the appointment records.

Coordinates come from Wikidata (P625, coordinate location) for each territory's existing QID, or the QID of
its territorial-evolution entity when the territory has none. This is a lookup by known ID, not a name
search. Rows marked source=manual are never overwritten. Rows with no coordinates are written with
source=missing and listed on stdout, to be filled by hand.

usage: python3 explorer/fetch_coords.py
"""
import collections
import csv
import gzip
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / "data/colonial_appointments/colonial_appointments.jsonl.gz"
OUT = ROOT / "explorer/territory_coords.csv"
SUBTYPES = ("imperial", "foreign_consular")
FIELDS = ["label", "qid", "lat", "lon", "source", "note"]
SPARQL = "https://query.wikidata.org/sparql"
USER_AGENT = "TerritoryCoordsFetcher/0.1 (python-urllib; coordinate lookup by QID)"
POINT = re.compile(r"^Point\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)$")
QID = re.compile(r"^Q\d+$")


def collect_territories(records):
    """label -> QID: the territory's own QID, else its most common territorial-evolution QID, else None."""
    labels, own = set(), {}
    ee = collections.defaultdict(collections.Counter)
    for r in records:
        lab = r.get("territory_norm")
        if r.get("subtype") not in SUBTYPES or not lab:
            continue
        labels.add(lab)
        if r.get("territory_qid") and lab not in own:
            own[lab] = r["territory_qid"]
        tp = r.get("territory_period") or {}
        if tp.get("ee_qid"):
            ee[lab][tp["ee_qid"]] += 1
    out = {}
    for lab in sorted(labels):
        if lab in own:
            out[lab] = own[lab]
        elif ee[lab]:
            out[lab] = min(ee[lab].items(), key=lambda kv: (-kv[1], kv[0]))[0]
        else:
            out[lab] = None
    return out


def parse_point(s):
    """'Point(lon lat)' -> (lat, lon), or None."""
    m = POINT.match(s or "")
    return (float(m.group(2)), float(m.group(1))) if m else None


def parse_sparql(result):
    """SPARQL JSON -> {qid: (lat, lon)}; with several P625 values, the first in sorted order wins."""
    pts = collections.defaultdict(list)
    for b in result["results"]["bindings"]:
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        p = parse_point(b["coord"]["value"])
        if p:
            pts[qid].append(p)
    return {q: sorted(v)[0] for q, v in pts.items()}


def sparql_query(qids):
    bad = [q for q in qids if not QID.match(q)]
    if bad:
        raise ValueError(f"not QIDs: {bad}")
    values = " ".join(f"wd:{q}" for q in sorted(set(qids)))
    return f"SELECT ?item ?coord WHERE {{ VALUES ?item {{ {values} }} ?item wdt:P625 ?coord }}"


def query_coords(qids):
    if not qids:
        return {}
    url = SPARQL + "?" + urllib.parse.urlencode({"query": sparql_query(qids), "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return parse_sparql(json.load(resp))


def merge(existing, territories, coords):
    """existing: {label: row}. Manual rows are kept as they are; every other row is rebuilt."""
    rows = []
    for lab, qid in sorted(territories.items()):
        old = existing.get(lab)
        if old and old["source"] == "manual":
            rows.append(old)
        elif qid and qid in coords:
            lat, lon = coords[qid]
            rows.append({"label": lab, "qid": qid, "lat": f"{lat:.4f}", "lon": f"{lon:.4f}",
                         "source": "wikidata", "note": ""})
        else:
            rows.append({"label": lab, "qid": qid or "", "lat": "", "lon": "", "source": "missing",
                         "note": "no coordinate location (P625) on this QID" if qid else "no QID"})
    return rows


def read_csv(path):
    if not Path(path).exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {row["label"]: row for row in csv.DictReader(f)}


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def main():
    with gzip.open(RECORDS, "rt", encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    territories = collect_territories(records)
    coords = query_coords([q for q in territories.values() if q])
    rows = merge(read_csv(OUT), territories, coords)
    write_csv(OUT, rows)
    by = collections.Counter(r["source"] for r in rows)
    print(f"{len(rows)} territories: {by['wikidata']} from Wikidata, {by['manual']} manual, {by['missing']} missing")
    for r in rows:
        if r["source"] == "missing":
            print(f"  missing: {r['label']} ({r['note']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the tests to check they pass**

Run: `python3 -m pytest tests/explorer/test_fetch_coords.py -v`
Expected: 11 passed.

- [ ] **Step 5: Fetch the coordinates**

Run: `python3 explorer/fetch_coords.py`
Expected: `134 territories: N from Wikidata, 0 manual, M missing`, followed by one `missing:` line per
territory without coordinates. The American colonies (Virginia, Maryland and so on) and Minorca are likely
to appear.

- [ ] **Step 6: Fill the missing rows by hand**

For each `missing` row, choose the territory's capital or main port in the period the records cover.
- Find the city's QID with the WikidataMCP `search_items` tool. Never use `wbsearchentities`.
- Read its P625 with `get_statement_values`.
- Edit the row: `lat` and `lon` to 4 decimals, `source=manual`, and `note=capital: <City> (<QID>)`.

Example:

```
Virginia,,37.2707,-76.7075,manual,capital: Williamsburg (Q495657)
```

Check the QID and coordinates with the tool, not from memory. Then re-run `python3 explorer/fetch_coords.py`.
Expected: the manual rows are unchanged, and the `missing` count is 0. If a territory has no sensible single
point, leave it `missing` and say so in the task report.

- [ ] **Step 7: Commit**

```bash
git add explorer/fetch_coords.py explorer/territory_coords.csv tests/explorer/conftest.py tests/explorer/test_fetch_coords.py
git commit -m "Add territory coordinates for the appointments explorer

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- explorer/fetch_coords.py explorer/territory_coords.csv tests/explorer/conftest.py tests/explorer/test_fetch_coords.py
```

---

### Task 2: Data build

**Files:**
- Create: `explorer/build_data.py`; `docs/data/` (generated)
- Test: `tests/explorer/test_build_data.py`

**Interfaces:**
- Consumes `explorer/territory_coords.csv` (Task 1).
- Produces these files in `docs/data/` (all later tasks read them):
  - `records.json`:
    `{version: 1, codes: {subtype: ["imperial","foreign_consular"], kind: [sorted kinds], basis: ["dateline","published"], link: ["linked","possible","unlinked"]}, id, date, year, basis, subtype, kind, terr, terr_printed, name, office, link}`.
    - Each field is an array of equal length.
    - `basis`, `subtype`, `kind` and `link` are indexes into `codes`.
    - `terr` is an index into `territories.json`, or -1.
    - `link` is -1 for consular records.
    - Rows are sorted by `(date, id)`.
  - `territories.json`: `[{label, qid, lat, lon}]`, sorted by label; `qid`, `lat` and `lon` may be null.
  - `meta.json`: `{built, parser_versions, linker_version, counts: {imperial, foreign_consular}, years: [min, max], decades}`.
  - `evidence_<decade>.json`: `{record_id: {evidence, predecessor, issue, notice_id, period}}`.
- Produces these functions:
  - `build(records, links, coords, linker_version, built) -> dict[str, object]`
  - `check(outputs, records)`
  - `main(argv) -> int`
  - `BuildError`

- [ ] **Step 1: Write the failing tests** in `tests/explorer/test_build_data.py`

```python
import csv
import gzip
import json

import pytest

import build_data as bd


def rec(rid, subtype="imperial", terr="Jamaica", dateline="1850-03-04", pub="9 March 1850", kind="appoint",
        period=None):
    return {"record_id": rid, "subtype": subtype, "territory_norm": terr, "territory": terr or "Liverpool",
            "dateline_date": dateline, "pub_date": pub, "appointment_kind": kind,
            "appointee": {"name": f"Name {rid}"}, "office": "Governor", "issue": 21000,
            "notice_id": rid.split("#")[0], "evidence": f"Evidence {rid}", "predecessor": None,
            "parser_version": "colonial-1.0", "territory_period": period}


COORDS = {
    "Jamaica": {"label": "Jamaica", "qid": "Q766", "lat": "18.0", "lon": "-77.0", "source": "wikidata", "note": ""},
    "Virginia": {"label": "Virginia", "qid": "", "lat": "", "lon": "", "source": "missing", "note": "no QID"},
}


def sample():
    records = [
        rec("2-5#0", dateline="1861-05-01",
            period={"ee_name": "Colony of Jamaica", "ee_years": "1655-1962", "ee_qid": "Q1"}),
        rec("1-1#0"),
        rec("3-9#0", subtype="foreign_consular", terr=None, dateline=None, pub="1 June 1850", kind="approve"),
        rec("4-2#0", subtype="honour_order"),
    ]
    return records, {"2-5#0": "strong-kgdup", "1-1#0": "possible"}


def test_pub_iso():
    assert bd.pub_iso("9 March 1850") == "1850-03-09"


def test_record_date_prefers_dateline():
    assert bd.record_date(rec("1-1#0")) == ("1850-03-04", 1850, "dateline")


def test_record_date_falls_back_to_issue_date():
    assert bd.record_date(rec("1-1#0", dateline=None, pub="2 January 1861")) == ("1861-01-02", 1861, "published")


def test_build_columns_and_codes():
    out = bd.build(*sample(), COORDS, "v2.2", "2026-12-03")
    rj = out["records.json"]
    assert rj["id"] == ["1-1#0", "3-9#0", "2-5#0"]          # date order; honours excluded
    assert rj["codes"] == {"subtype": ["imperial", "foreign_consular"], "kind": ["appoint", "approve"],
                           "basis": ["dateline", "published"], "link": ["linked", "possible", "unlinked"]}
    assert rj["subtype"] == [0, 1, 0]
    assert rj["kind"] == [0, 1, 0]
    assert rj["basis"] == [0, 1, 0]
    assert rj["terr"] == [0, -1, 0]
    assert rj["terr_printed"] == ["Jamaica", "Liverpool", "Jamaica"]
    assert rj["link"] == [1, -1, 0]                          # possible, consular, linked (kgdup)
    assert rj["year"] == [1850, 1850, 1861]
    assert rj["date"] == ["1850-03-04", "1850-06-01", "1861-05-01"]
    assert rj["name"][0] == "Name 1-1#0" and rj["office"][0] == "Governor"
    assert out["territories.json"] == [{"label": "Jamaica", "qid": "Q766", "lat": 18.0, "lon": -77.0}]


def test_build_splits_evidence_by_decade():
    out = bd.build(*sample(), COORDS, "v2.2", "2026-12-03")
    assert sorted(k for k in out if k.startswith("evidence_")) == ["evidence_1850.json", "evidence_1860.json"]
    assert out["evidence_1860.json"]["2-5#0"] == {"evidence": "Evidence 2-5#0", "predecessor": None,
                                                  "issue": 21000, "notice_id": "2-5",
                                                  "period": "Colony of Jamaica (1655-1962)"}
    assert out["evidence_1850.json"]["3-9#0"]["period"] is None


def test_build_meta():
    meta = bd.build(*sample(), COORDS, "v2.2", "2026-12-03")["meta.json"]
    assert meta == {"built": "2026-12-03", "parser_versions": ["colonial-1.0"], "linker_version": "v2.2",
                    "counts": {"imperial": 2, "foreign_consular": 1}, "years": [1850, 1861],
                    "decades": [1850, 1860]}


def test_null_coordinates_are_allowed():
    out = bd.build([rec("1-1#0", terr="Virginia")], {"1-1#0": "unlinked"}, COORDS, "v2.2", "x")
    assert out["territories.json"] == [{"label": "Virginia", "qid": None, "lat": None, "lon": None}]
    assert out["records.json"]["link"] == [2]


def test_territory_missing_from_coords_fails():
    with pytest.raises(bd.BuildError, match="Ceylon"):
        bd.build([rec("1-1#0", terr="Ceylon")], {"1-1#0": "strong"}, COORDS, "v2.2", "x")


def test_imperial_record_without_link_fails():
    with pytest.raises(bd.BuildError, match="1-1#0"):
        bd.build([rec("1-1#0")], {}, COORDS, "v2.2", "x")


def test_check_passes_on_good_build():
    records, links = sample()
    bd.check(bd.build(records, links, COORDS, "v2.2", "x"), records)


def test_check_catches_count_mismatch():
    records, links = sample()
    out = bd.build(records, links, COORDS, "v2.2", "x")
    with pytest.raises(bd.BuildError, match="counts"):
        bd.check(out, records + [rec("9-9#0")])


def test_check_catches_duplicate_ids():
    records, links = sample()
    out = bd.build(records, links, COORDS, "v2.2", "x")
    out["records.json"]["id"][1] = out["records.json"]["id"][0]
    with pytest.raises(bd.BuildError, match="duplicate"):
        bd.check(out, records)


def write_inputs(tmp_path, records, links):
    src = tmp_path / "src"
    src.mkdir()
    with gzip.open(src / "colonial_appointments.jsonl.gz", "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in records)
    with gzip.open(src / "ickg_links.jsonl.gz", "wt", encoding="utf-8") as f:
        f.writelines(json.dumps({"record_id": k, "status": v, "links": []}) + "\n" for k, v in links.items())
    coords = tmp_path / "coords.csv"
    with open(coords, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["label", "qid", "lat", "lon", "source", "note"])
        w.writeheader()
        w.writerows(COORDS.values())
    out = tmp_path / "out"
    out.mkdir()
    return src, coords, out


def test_main_writes_files_and_removes_stale_evidence(tmp_path, monkeypatch):
    src, coords, out = write_inputs(tmp_path, *sample())
    (out / "evidence_1700.json").write_text("{}")
    monkeypatch.setattr(bd, "SRC", src)
    monkeypatch.setattr(bd, "COORDS", coords)
    assert bd.main(["--linker-version", "v2.2", "--out", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["evidence_1850.json", "evidence_1860.json", "meta.json",
                                                     "records.json", "territories.json"]
    assert json.loads((out / "meta.json").read_text(encoding="utf-8"))["linker_version"] == "v2.2"


def test_main_fails_without_writing(tmp_path, monkeypatch):
    src, coords, out = write_inputs(tmp_path, [rec("1-1#0", terr="Ceylon")], {"1-1#0": "strong"})
    monkeypatch.setattr(bd, "SRC", src)
    monkeypatch.setattr(bd, "COORDS", coords)
    assert bd.main(["--linker-version", "v2.2", "--out", str(out)]) == 1
    assert list(out.iterdir()) == []
```

- [ ] **Step 2: Run the tests to check they fail**

Run: `python3 -m pytest tests/explorer/test_build_data.py -v`
Expected: collection error, `ModuleNotFoundError: No module named 'build_data'`.

- [ ] **Step 3: Implement `explorer/build_data.py`**

```python
"""Build the appointments explorer's data files in docs/data/ from data/colonial_appointments/.

usage: python3 explorer/build_data.py --linker-version v2.2 [--out docs/data]
Writes records.json, territories.json, meta.json and evidence_<decade>.json. If a check fails it exits 1
and writes nothing. See docs/specs/2026-12-03-appointments-explorer-design.md.
"""
import argparse
import collections
import csv
import datetime
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/colonial_appointments"
COORDS = ROOT / "explorer/territory_coords.csv"
OUT = ROOT / "docs/data"
SUBTYPES = ["imperial", "foreign_consular"]
BASES = ["dateline", "published"]
LINKS = ["linked", "possible", "unlinked"]
LINK_OF_STATUS = {"strong": "linked", "strong-kgdup": "linked", "possible": "possible",
                  "strong-ambiguous": "possible", "unlinked": "unlinked"}
MONTHS = {m: i for i, m in enumerate(
    "january february march april may june july august september october november december".split(), 1)}
COLUMNS = ["id", "date", "year", "basis", "subtype", "kind", "terr", "terr_printed", "name", "office", "link"]


class BuildError(Exception):
    pass


def pub_iso(pub_date):
    """'22 May 1897' -> '1897-05-22'."""
    d, m, y = pub_date.split()
    return f"{int(y):04d}-{MONTHS[m.lower()]:02d}-{int(d):02d}"


def record_date(rec):
    """(iso date, year, basis): the dateline date if printed, else the issue date."""
    if rec.get("dateline_date"):
        iso, basis = rec["dateline_date"], "dateline"
    else:
        iso, basis = pub_iso(rec["pub_date"]), "published"
    return iso, int(iso[:4]), basis


def read_jsonl(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_coords(path):
    with open(path, newline="", encoding="utf-8") as f:
        return {row["label"]: row for row in csv.DictReader(f)}


def _num(s):
    return float(s) if s not in ("", None) else None


def build(records, links, coords, linker_version, built):
    """Return {file name: JSON-serialisable object}. records: all source records, any subtype.
    links: {record_id: linker status}. coords: {label: territory_coords.csv row}."""
    keep = sorted((r for r in records if r["subtype"] in SUBTYPES),
                  key=lambda r: (record_date(r)[0], r["record_id"]))
    labels = sorted({r["territory_norm"] for r in keep if r.get("territory_norm")})
    missing = [lab for lab in labels if lab not in coords]
    if missing:
        raise BuildError("territories missing from territory_coords.csv: " + ", ".join(missing))
    t_index = {lab: i for i, lab in enumerate(labels)}
    kinds = sorted({r["appointment_kind"] for r in keep})
    cols = {c: [] for c in COLUMNS}
    evidence = collections.defaultdict(dict)
    for r in keep:
        iso, year, basis = record_date(r)
        if r["subtype"] == "imperial":
            if r["record_id"] not in links:
                raise BuildError(f"imperial record {r['record_id']} has no row in ickg_links")
            link = LINKS.index(LINK_OF_STATUS[links[r["record_id"]]])
        else:
            link = -1
        values = {"id": r["record_id"], "date": iso, "year": year, "basis": BASES.index(basis),
                  "subtype": SUBTYPES.index(r["subtype"]), "kind": kinds.index(r["appointment_kind"]),
                  "terr": t_index.get(r.get("territory_norm"), -1), "terr_printed": r.get("territory"),
                  "name": r["appointee"]["name"], "office": r["office"], "link": link}
        for c in COLUMNS:
            cols[c].append(values[c])
        tp = r.get("territory_period") or {}
        evidence[f"evidence_{year // 10 * 10}.json"][r["record_id"]] = {
            "evidence": r.get("evidence"), "predecessor": r.get("predecessor"), "issue": r["issue"],
            "notice_id": r["notice_id"],
            "period": f"{tp['ee_name']} ({tp['ee_years']})" if tp.get("ee_name") else None}
    territories = [{"label": lab, "qid": coords[lab]["qid"] or None, "lat": _num(coords[lab]["lat"]),
                    "lon": _num(coords[lab]["lon"])} for lab in labels]
    counts = collections.Counter(r["subtype"] for r in keep)
    meta = {"built": built, "parser_versions": sorted({r["parser_version"] for r in keep}),
            "linker_version": linker_version, "counts": {s: counts[s] for s in SUBTYPES},
            "years": [min(cols["year"]), max(cols["year"])],
            "decades": sorted(int(name[len("evidence_"):-len(".json")]) for name in evidence)}
    records_json = {"version": 1, "codes": {"subtype": SUBTYPES, "kind": kinds, "basis": BASES, "link": LINKS},
                    **cols}
    return {"records.json": records_json, "territories.json": territories, "meta.json": meta, **evidence}


def check(outputs, records):
    rj = outputs["records.json"]
    lengths = {c: len(rj[c]) for c in COLUMNS}
    if len(set(lengths.values())) != 1:
        raise BuildError(f"columns differ in length: {lengths}")
    src = collections.Counter(r["subtype"] for r in records if r["subtype"] in SUBTYPES)
    got = collections.Counter(rj["codes"]["subtype"][s] for s in rj["subtype"])
    if got != src:
        raise BuildError(f"record counts differ from the source: built {dict(got)}, source {dict(src)}")
    if len(set(rj["id"])) != len(rj["id"]):
        raise BuildError("duplicate record ids")
    n_ev = sum(len(v) for k, v in outputs.items() if k.startswith("evidence_"))
    if n_ev != len(rj["id"]):
        raise BuildError(f"{n_ev} evidence entries for {len(rj['id'])} records")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--linker-version", required=True, help="linker version of ickg_links, e.g. v2.2")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    records = read_jsonl(SRC / "colonial_appointments.jsonl.gz")
    links = {row["record_id"]: row["status"] for row in read_jsonl(SRC / "ickg_links.jsonl.gz")}
    try:
        outputs = build(records, links, read_coords(COORDS), args.linker_version,
                        datetime.date.today().isoformat())
        check(outputs, records)
    except BuildError as e:
        print(f"build failed: {e}", file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    for stale in args.out.glob("evidence_*.json"):
        stale.unlink()
    for name, obj in outputs.items():
        (args.out / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    meta = outputs["meta.json"]
    print(f"wrote {sum(meta['counts'].values()):,} records ({meta['counts']['imperial']:,} imperial, "
          f"{meta['counts']['foreign_consular']:,} consular), {len(outputs['territories.json'])} territories, "
          f"{len(meta['decades'])} evidence files to {args.out}")
    nulls = [t["label"] for t in outputs["territories.json"] if t["lat"] is None]
    if nulls:
        print("territories without coordinates (not on the map): " + ", ".join(nulls))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the tests to check they pass**

Run: `python3 -m pytest tests/explorer -v`
Expected: 25 passed (11 from Task 1, 14 here).

- [ ] **Step 5: Build the real data**

Run: `python3 explorer/build_data.py --linker-version v2.2 && du -sh docs/data && ls docs/data | head`
Expected: `wrote 33,014 records (11,966 imperial, 21,048 consular), 134 territories, 28 evidence files to …`,
where the count of evidence files is the number of decades present. `docs/data` should be about 8–10 MB.

- [ ] **Step 6: Commit**

```bash
git add explorer/build_data.py tests/explorer/test_build_data.py docs/data
git commit -m "Build the explorer's data files from the appointment records

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- explorer/build_data.py tests/explorer/test_build_data.py docs/data
```

---

### Task 3: Page shell, data loading and filters

**Files:**
- Create:
  - `explorer/vendor.sh`, `docs/vendor/*` (downloaded)
  - `package.json`
  - `docs/index.html`, `docs/style.css`
  - `docs/js/data.js`, `docs/js/state.js`, `docs/js/main.js`
- Test: `tests/js/fixture.js`, `tests/js/data.test.js`, `tests/js/state.test.js`

**Interfaces:**
- Consumes `docs/data/*.json` (Task 2).
- Produces from `data.js`:
  - `decodeRecords(raw)`, which returns
    `{n, codes, id, date, year, basis, subtype, kind, terr, terrPrinted, name, office, link, search}`;
  - `fetchJSON(url)`;
  - `loadAll(base = "data/")`, which returns `{data, territories, meta, land, landError}`;
  - `loadEvidence(decade, base = "data/")`, which returns a promise of `{record_id: {...}}`;
  - `decadeOf(year)`;
  - `issueURL(issue)`.
- Produces from `state.js`:
  - `initialState()`;
  - `filterIndices(data, state, {ignoreYears, ignoreTerritory})`, which returns `number[]`;
  - `countBy(column, idx)`, which returns a `Map`;
  - `topTerritories(counts, k)`, which returns `[{terr, count}]`.
- Produces in `main.js`:
  - `render()`;
  - `setState(patch)`;
  - the `createViews()` function, where later tasks add views;
  - the variable `current`, which holds the latest `idx`.

- [ ] **Step 1: Vendor the libraries**

`explorer/vendor.sh`:

```bash
#!/usr/bin/env bash
# Download the pinned front-end libraries and world outline into docs/vendor/ (run from anywhere).
set -euo pipefail
cd "$(dirname "$0")/../docs"
mkdir -p vendor
cd vendor
CDN=https://cdn.jsdelivr.net/npm
curl -fsSL -o d3.min.js "$CDN/d3@7.9.0/dist/d3.min.js"
curl -fsSL -o d3.LICENSE "$CDN/d3@7.9.0/LICENSE"
curl -fsSL -o topojson-client.min.js "$CDN/topojson-client@3.1.0/dist/topojson-client.min.js"
curl -fsSL -o topojson-client.LICENSE "$CDN/topojson-client@3.1.0/LICENSE"
curl -fsSL -o land-110m.json "$CDN/world-atlas@2.0.2/land-110m.json"
curl -fsSL -o world-atlas.LICENSE "$CDN/world-atlas@2.0.2/LICENSE"
head -c 60 d3.min.js; echo
```

Run: `chmod +x explorer/vendor.sh && explorer/vendor.sh && ls docs/vendor`
Expected: the first line is `// https://d3js.org v7.9.0 Copyright 2010-2023 Mike Bostock`, followed by six
files.

- [ ] **Step 2: Write the failing JS tests**

`package.json`:

```json
{
  "private": true,
  "type": "module",
  "scripts": {
    "test": "node --test \"tests/js/*.test.js\""
  }
}
```

`tests/js/fixture.js`:

```js
import { decodeRecords } from "../../docs/js/data.js";

export function makeData() {
  return decodeRecords({
    version: 1,
    codes: {
      subtype: ["imperial", "foreign_consular"],
      kind: ["appoint", "approve"],
      basis: ["dateline", "published"],
      link: ["linked", "possible", "unlinked"],
    },
    id: ["a#0", "b#0", "c#0", "d#0"],
    date: ["1850-03-04", "1850-06-01", "1861-05-01", "1900-01-02"],
    year: [1850, 1850, 1861, 1900],
    basis: [0, 1, 0, 0],
    subtype: [0, 1, 0, 0],
    kind: [0, 1, 0, 0],
    terr: [0, -1, 0, 1],
    terr_printed: ["Jamaica", "Liverpool", "Jamaica", "Ceylon"],
    name: ["John Smith", "Señor Don Pedro Ruiz", "George Colley", "Anne Brown"],
    office: ["Governor", "Consul of Spain", "High Commissioner", "Colonial Secretary"],
    link: [0, -1, 1, 2],
  });
}

export const territories = [
  { label: "Jamaica", qid: "Q766", lat: 18, lon: -77 },
  { label: "Ceylon", qid: "Q854", lat: 7, lon: 80 },
];
```

`tests/js/data.test.js`:

```js
import test from "node:test";
import assert from "node:assert/strict";
import { decadeOf, issueURL, fetchJSON, loadEvidence } from "../../docs/js/data.js";
import { makeData } from "./fixture.js";

test("decodeRecords keeps the columns and adds a lower-case search column", () => {
  const data = makeData();
  assert.equal(data.n, 4);
  assert.equal(data.terrPrinted[1], "Liverpool");
  assert.equal(data.search[1], "señor don pedro ruiz consul of spain");
});

test("decadeOf", () => {
  assert.equal(decadeOf(1859), 1850);
  assert.equal(decadeOf(1860), 1860);
});

test("issueURL", () => {
  assert.equal(issueURL(24837), "https://www.thegazette.co.uk/London/issue/24837");
});

test("fetchJSON names the file when it fails", async () => {
  globalThis.fetch = async () => ({ ok: false, status: 404 });
  await assert.rejects(fetchJSON("data/records.json"), /Couldn't load data\/records\.json \(HTTP 404\)/);
});

test("loadEvidence caches results and retries after a failure", async () => {
  let calls = 0;
  globalThis.fetch = async () => {
    calls += 1;
    if (calls === 1) return { ok: false, status: 500 };
    return { ok: true, json: async () => ({ "a#0": { evidence: "x" } }) };
  };
  await assert.rejects(loadEvidence(1850, "t/"));
  assert.deepEqual(await loadEvidence(1850, "t/"), { "a#0": { evidence: "x" } });
  await loadEvidence(1850, "t/");
  assert.equal(calls, 2);
});
```

`tests/js/state.test.js`:

```js
import test from "node:test";
import assert from "node:assert/strict";
import { initialState, filterIndices, countBy, topTerritories } from "../../docs/js/state.js";
import { makeData } from "./fixture.js";

const data = makeData();
const st = (patch) => ({ ...initialState(), ...patch });

test("default shows imperial records only", () => {
  assert.deepEqual(filterIndices(data, st({})), [0, 2, 3]);
});

test("consular toggle adds consular records", () => {
  assert.deepEqual(filterIndices(data, st({ consular: true })), [0, 1, 2, 3]);
});

test("no subtype selected matches nothing", () => {
  assert.deepEqual(filterIndices(data, st({ imperial: false })), []);
});

test("territory filter, including no territory", () => {
  assert.deepEqual(filterIndices(data, st({ territory: 0 })), [0, 2]);
  assert.deepEqual(filterIndices(data, st({ consular: true, territory: -1 })), [1]);
});

test("kind filter", () => {
  assert.deepEqual(filterIndices(data, st({ consular: true, kind: 1 })), [1]);
});

test("text search is trimmed and case-insensitive over name and office", () => {
  assert.deepEqual(filterIndices(data, st({ text: "  colley " })), [2]);
  assert.deepEqual(filterIndices(data, st({ text: "SECRETARY" })), [3]);
});

test("year range is inclusive", () => {
  assert.deepEqual(filterIndices(data, st({ from: 1850, to: 1861 })), [0, 2]);
});

test("ignoreYears and ignoreTerritory drop only their own filter", () => {
  const s = st({ territory: 1, from: 1850, to: 1860 });
  assert.deepEqual(filterIndices(data, s), []);
  assert.deepEqual(filterIndices(data, s, { ignoreYears: true }), [3]);
  assert.deepEqual(filterIndices(data, s, { ignoreTerritory: true }), [0]);
});

test("countBy and topTerritories", () => {
  const counts = countBy(data.terr, [0, 1, 2, 3]);
  assert.deepEqual([...counts], [[0, 2], [-1, 1], [1, 1]]);
  assert.deepEqual(topTerritories(counts, 15), [{ terr: 0, count: 2 }, { terr: 1, count: 1 }]);
  assert.deepEqual(topTerritories(counts, 1), [{ terr: 0, count: 2 }]);
});
```

- [ ] **Step 3: Run the tests to check they fail**

Run: `npm test`
Expected: failures with `ERR_MODULE_NOT_FOUND` for `docs/js/data.js` and `docs/js/state.js`.

- [ ] **Step 4: Implement `docs/js/data.js`**

```js
// Loading and decoding the explorer's data files. No DOM, so it can be tested with node --test.

export function decodeRecords(raw) {
  const n = raw.id.length;
  const search = new Array(n);
  for (let i = 0; i < n; i++) search[i] = `${raw.name[i]} ${raw.office[i]}`.toLowerCase();
  return {
    n,
    codes: raw.codes,
    id: raw.id,
    date: raw.date,
    year: raw.year,
    basis: raw.basis,
    subtype: raw.subtype,
    kind: raw.kind,
    terr: raw.terr,
    terrPrinted: raw.terr_printed,
    name: raw.name,
    office: raw.office,
    link: raw.link,
    search,
  };
}

export const decadeOf = (year) => Math.floor(year / 10) * 10;

export const issueURL = (issue) => `https://www.thegazette.co.uk/London/issue/${encodeURIComponent(issue)}`;

export async function fetchJSON(url) {
  let response;
  try {
    response = await fetch(url);
  } catch (e) {
    throw new Error(`Couldn't load ${url}: ${e.message}`);
  }
  if (!response.ok) throw new Error(`Couldn't load ${url} (HTTP ${response.status})`);
  return response.json();
}

export async function loadAll(base = "data/") {
  let landError = null;
  const [raw, territories, meta, land] = await Promise.all([
    fetchJSON(`${base}records.json`),
    fetchJSON(`${base}territories.json`),
    fetchJSON(`${base}meta.json`),
    fetchJSON("vendor/land-110m.json").catch((e) => {
      landError = `${e.message}. The map can't be drawn.`;
      return null;
    }),
  ]);
  return { data: decodeRecords(raw), territories, meta, land, landError };
}

const evidenceCache = new Map();

export function loadEvidence(decade, base = "data/") {
  const key = `${base}${decade}`;
  if (!evidenceCache.has(key)) {
    const p = fetchJSON(`${base}evidence_${decade}.json`).catch((e) => {
      evidenceCache.delete(key);
      throw e;
    });
    evidenceCache.set(key, p);
  }
  return evidenceCache.get(key);
}
```

- [ ] **Step 5: Implement `docs/js/state.js`**

```js
// Filter state and counting over the columnar records. No DOM, so it can be tested with node --test.
// territory: null = all, -1 = records without a territory, else an index into territories.json.
// kind: null = all, else an index into codes.kind. from/to: inclusive years, or null.

export function initialState() {
  return { imperial: true, consular: false, territory: null, kind: null, text: "", from: null, to: null };
}

export function makeFilter(data, state, { ignoreYears = false, ignoreTerritory = false } = {}) {
  const allowed = new Set();
  if (state.imperial) allowed.add(data.codes.subtype.indexOf("imperial"));
  if (state.consular) allowed.add(data.codes.subtype.indexOf("foreign_consular"));
  const text = state.text.trim().toLowerCase();
  const territory = ignoreTerritory ? null : state.territory;
  const from = ignoreYears ? null : state.from;
  const to = ignoreYears ? null : state.to;
  return (i) =>
    allowed.has(data.subtype[i]) &&
    (territory === null || data.terr[i] === territory) &&
    (state.kind === null || data.kind[i] === state.kind) &&
    (from === null || data.year[i] >= from) &&
    (to === null || data.year[i] <= to) &&
    (text === "" || data.search[i].includes(text));
}

export function filterIndices(data, state, options) {
  const keep = makeFilter(data, state, options);
  const out = [];
  for (let i = 0; i < data.n; i++) if (keep(i)) out.push(i);
  return out;
}

export function countBy(column, idx) {
  const counts = new Map();
  for (const i of idx) counts.set(column[i], (counts.get(column[i]) || 0) + 1);
  return counts;
}

export function topTerritories(counts, k) {
  return [...counts]
    .filter(([terr]) => terr !== -1)
    .sort((a, b) => b[1] - a[1] || a[0] - b[0])
    .slice(0, k)
    .map(([terr, count]) => ({ terr, count }));
}
```

- [ ] **Step 6: Run the tests to check they pass**

Run: `npm test`
Expected: 14 tests pass, 0 fail.

- [ ] **Step 7: Write `docs/index.html`**

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Colonial appointments in the London Gazette, 1686–1960</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <header>
    <h1>Colonial appointments in the London Gazette, 1686–1960</h1>
    <p id="summary" aria-live="polite">Loading records…</p>
    <p class="note">Each record was read from a Gazette appointment notice by a rule-based parser (imperial
      records: F1 0.93 on held-out notices). The test sets were annotated by automated reviewers and haven't
      yet been checked by a person.
      <a href="https://github.com/jburnford/The_London_Gazette/blob/main/kg/anchors/COLONIAL_PILOT_REPORT.md">Read the method and evaluation</a>.</p>
    <p id="error" class="error" role="alert" hidden></p>
  </header>
  <main>
    <section class="filters" aria-label="Filters">
      <fieldset>
        <legend>Records</legend>
        <label><input type="checkbox" id="f-imperial" checked> Imperial</label>
        <label><input type="checkbox" id="f-consular"> Consular</label>
      </fieldset>
      <label>Territory <select id="f-territory"></select></label>
      <label>Kind <select id="f-kind"></select></label>
      <label>Name or office <input type="search" id="f-text" placeholder="Colonial Secretary"></label>
      <button type="button" id="f-reset">Reset filters</button>
    </section>
    <section aria-labelledby="h-timeline">
      <h2 id="h-timeline">Records per year</h2>
      <p class="hint">Drag across the chart to choose years. Double-click it to clear them.</p>
      <div id="timeline" class="chart"></div>
      <div class="years">
        <label>From <input type="number" id="f-from" step="1"></label>
        <label>To <input type="number" id="f-to" step="1"></label>
      </div>
    </section>
    <div class="geo">
      <section aria-labelledby="h-map">
        <h2 id="h-map">Map</h2>
        <p class="hint">Select a circle to filter by territory. Select it again to clear.</p>
        <div id="map" class="chart"></div>
      </section>
      <section aria-labelledby="h-ranking">
        <h2 id="h-ranking">Territories with the most records</h2>
        <ol id="ranking" class="ranking"></ol>
      </section>
    </div>
    <section aria-labelledby="h-records">
      <h2 id="h-records">Records</h2>
      <div class="table-tools">
        <button type="button" id="sort-dir" aria-pressed="false">Oldest first</button>
        <button type="button" id="download">Download filtered CSV</button>
      </div>
      <div class="table-wrap">
        <table id="records">
          <thead>
            <tr><th scope="col">Date</th><th scope="col">Appointee</th><th scope="col">Office</th>
              <th scope="col">Territory</th><th scope="col">Kind</th><th scope="col">KG link</th></tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
      <nav id="pager" class="pager" aria-label="Pages"></nav>
    </section>
  </main>
  <footer>
    <p>Source: The London Gazette (thegazette.co.uk). Contains public sector information licensed under the Open Government Licence v3.0.</p>
    <p>Not endorsed by or affiliated with The Gazette, The Stationery Office or the Crown. Code: MIT licence.
      Data: CC0 1.0. <span id="versions"></span></p>
    <p>Spotted a wrong record, or want one removed?
      <a href="https://github.com/jburnford/The_London_Gazette/issues">Open an issue</a>.</p>
  </footer>
  <script src="vendor/d3.min.js"></script>
  <script src="vendor/topojson-client.min.js"></script>
  <script type="module" src="js/main.js"></script>
</body>
</html>
```

- [ ] **Step 8: Write `docs/style.css`**

```css
:root {
  color-scheme: light dark;
  --bg: #fdfcfa; --fg: #1f1e1c; --muted: #6b6a66; --border: #dedbd3; --panel: #f3f1ec;
  --accent: #185fa5; --accent-soft: rgba(24, 95, 165, 0.35); --mark: #888780; --error: #a32d2d;
  --land: #e7e4dc; --sea: #f6f5f1;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #1a1a19; --fg: #ecebe7; --muted: #a3a29c; --border: #3a3936; --panel: #242422;
    --accent: #85b7eb; --accent-soft: rgba(133, 183, 235, 0.35); --mark: #6f6e69; --error: #f09595;
    --land: #34332f; --sea: #20201e;
  }
}
* { box-sizing: border-box; }
body { margin: 0 auto; max-width: 1100px; padding: 1.5rem 1rem 3rem; background: var(--bg); color: var(--fg);
  font: 16px/1.6 system-ui, sans-serif; }
h1 { font-size: 1.6rem; font-weight: 600; margin: 0 0 .25rem; }
h2 { font-size: 1.1rem; margin: 0 0 .25rem; }
a { color: var(--accent); }
.note, .hint, footer { color: var(--muted); font-size: .9rem; }
.hint { margin: 0 0 .5rem; }
.error { color: var(--error); }
section { margin: 1.5rem 0; }
.filters { display: flex; flex-wrap: wrap; gap: .75rem 1rem; align-items: end; padding: .75rem;
  border: 1px solid var(--border); border-radius: 8px; }
.filters fieldset { border: 0; margin: 0; padding: 0; display: flex; gap: .75rem; }
.filters legend { font-size: .85rem; color: var(--muted); }
label { font-size: .9rem; }
select, input[type=search], input[type=number], button { font: inherit; font-size: .9rem; padding: .3rem .5rem;
  border: 1px solid var(--border); border-radius: 6px; background: var(--bg); color: var(--fg); }
button { cursor: pointer; }
button:hover { background: var(--panel); }
button:disabled { cursor: default; color: var(--muted); }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.chart svg { width: 100%; height: auto; display: block; }
.bars rect { fill: var(--accent); }
.bars rect.out { fill: var(--mark); opacity: .5; }
.axis text { fill: var(--muted); font-size: 11px; }
.axis path, .axis line { stroke: var(--border); }
.brush .selection { fill: var(--accent-soft); stroke: var(--accent); }
.years { display: flex; gap: 1rem; margin-top: .5rem; }
.years input { width: 6rem; }
.geo { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: 1.5rem; }
@media (max-width: 760px) { .geo { grid-template-columns: minmax(0, 1fr); } }
.sphere { fill: var(--sea); stroke: var(--border); }
.land { fill: var(--land); }
.dots circle { fill: var(--accent-soft); stroke: var(--accent); stroke-width: 1; cursor: pointer; }
.dots circle.selected { fill: var(--accent); }
.ranking { list-style: none; margin: 0; padding: 0; }
.rank { display: grid; grid-template-columns: 9rem 1fr 4rem; gap: .5rem; align-items: center; width: 100%;
  border: 0; background: none; padding: .15rem .25rem; text-align: left; }
.rank-label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rank-track { height: .6rem; background: var(--panel); border-radius: 3px; }
.rank-bar { display: block; height: 100%; background: var(--accent); border-radius: 3px; }
.rank.muted .rank-bar { background: var(--mark); }
.rank.selected { background: var(--panel); font-weight: 600; }
.rank-count { text-align: right; color: var(--muted); font-variant-numeric: tabular-nums; }
.table-tools { display: flex; gap: .5rem; margin-bottom: .5rem; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: .9rem; }
th, td { text-align: left; padding: .4rem .5rem; border-bottom: 1px solid var(--border); vertical-align: top; }
th { color: var(--muted); font-weight: 500; }
tr.rec { cursor: pointer; }
tr.rec:hover { background: var(--panel); }
td.date { white-space: nowrap; font-variant-numeric: tabular-nums; }
.printed { color: var(--muted); font-style: italic; }
tr.detail td { background: var(--panel); }
.evidence { font-family: Georgia, "Times New Roman", serif; margin: 0 0 .5rem; white-space: pre-wrap; }
.facts { margin: 0; color: var(--muted); }
.pager { display: flex; gap: .75rem; align-items: center; margin-top: .5rem; }
footer { border-top: 1px solid var(--border); margin-top: 2rem; padding-top: 1rem; }
```

- [ ] **Step 9: Write `docs/js/main.js`**

```js
import { loadAll, loadEvidence } from "./data.js";
import { initialState, filterIndices } from "./state.js";
// view imports: later tasks add one line each below this line

const $ = (id) => document.getElementById(id);
const views = [];
let ctx = null;
let current = []; // indices matching every filter, as last rendered

function showError(message) {
  const p = $("error");
  p.textContent = p.hidden ? message : `${p.textContent} ${message}`;
  p.hidden = false;
}

function fillSelect(select, options) {
  select.replaceChildren(
    ...options.map(([value, label]) => {
      const o = document.createElement("option");
      o.value = value;
      o.textContent = label;
      return o;
    }),
  );
}

const toIndex = (value) => (value === "" ? null : Number(value));

function syncControls() {
  const s = ctx.state;
  $("f-imperial").checked = s.imperial;
  $("f-consular").checked = s.consular;
  $("f-territory").value = s.territory === null ? "" : String(s.territory);
  $("f-kind").value = s.kind === null ? "" : String(s.kind);
  if ($("f-text").value !== s.text) $("f-text").value = s.text;
  $("f-from").value = s.from ?? "";
  $("f-to").value = s.to ?? "";
}

function render() {
  const { data, state, meta } = ctx;
  const idx = filterIndices(data, state);
  const idxNoYears = filterIndices(data, state, { ignoreYears: true });
  const idxNoTerritory = filterIndices(data, state, { ignoreTerritory: true });
  current = idx;
  const [lo, hi] = meta.years;
  $("summary").textContent =
    `${idx.length.toLocaleString()} of ${data.n.toLocaleString()} records · ${state.from ?? lo}–${state.to ?? hi}`;
  const view = { ...ctx, idx, idxNoYears, idxNoTerritory };
  for (const v of views) v.update(view);
}

function setState(patch) {
  Object.assign(ctx.state, patch);
  syncControls();
  render();
}

function readYear(input) {
  if (input.value === "") return null;
  const [lo, hi] = ctx.meta.years;
  return Math.min(hi, Math.max(lo, Math.round(Number(input.value))));
}

function bindControls() {
  $("f-imperial").addEventListener("change", (e) => setState({ imperial: e.target.checked }));
  $("f-consular").addEventListener("change", (e) => setState({ consular: e.target.checked }));
  $("f-territory").addEventListener("change", (e) => setState({ territory: toIndex(e.target.value) }));
  $("f-kind").addEventListener("change", (e) => setState({ kind: toIndex(e.target.value) }));
  let timer;
  $("f-text").addEventListener("input", (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => setState({ text: e.target.value }), 150);
  });
  const years = () => {
    let from = readYear($("f-from"));
    let to = readYear($("f-to"));
    if (from !== null && to !== null && from > to) [from, to] = [to, from];
    setState({ from, to });
  };
  $("f-from").addEventListener("change", years);
  $("f-to").addEventListener("change", years);
  $("f-reset").addEventListener("click", () => setState(initialState()));
}

function createViews() {
  // Each view is { update(view) }; see render() for the fields of `view`.
  // views: later tasks add their views below this line
}

async function start() {
  try {
    ctx = await loadAll();
  } catch (e) {
    $("summary").textContent = "";
    showError(e.message);
    return;
  }
  if (ctx.landError) showError(ctx.landError);
  ctx.state = initialState();
  fillSelect($("f-territory"), [
    ["", "All territories"],
    ["-1", "No territory"],
    ...ctx.territories.map((t, i) => [String(i), t.label]),
  ]);
  fillSelect($("f-kind"), [["", "All kinds"], ...ctx.data.codes.kind.map((k, i) => [String(i), k])]);
  const [lo, hi] = ctx.meta.years;
  for (const id of ["f-from", "f-to"]) {
    $(id).min = lo;
    $(id).max = hi;
  }
  $("versions").textContent =
    `Parser ${ctx.meta.parser_versions.join(", ")}, linker ${ctx.meta.linker_version}, built ${ctx.meta.built}.`;
  bindControls();
  createViews();
  syncControls();
  render();
}

start();
```

`loadEvidence` and `current` are imported/declared here and used from Task 6 and Task 7.

- [ ] **Step 10: Check it in a browser**

Run: `python3 -m http.server -d docs 8000`, then open `http://localhost:8000/`.
Expected:
- The summary reads `11,966 of 33,014 records · 1686–1960`.
- Ticking Consular gives `33,014 of 33,014`.
- Choosing Jamaica, typing `secretary`, or setting From 1850 / To 1860 each change the count.
- Reset filters returns to `11,966`.
- Renaming `docs/data/meta.json` temporarily shows `Couldn't load data/meta.json (HTTP 404)` in red. Rename
  it back.
- The browser console shows no errors.

- [ ] **Step 11: Commit**

```bash
git add explorer/vendor.sh docs/vendor package.json docs/index.html docs/style.css docs/js/data.js docs/js/state.js docs/js/main.js tests/js
git commit -m "Add the explorer page shell, data loading and filters

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- explorer/vendor.sh docs/vendor package.json docs/index.html docs/style.css docs/js/data.js docs/js/state.js docs/js/main.js tests/js
```

---

### Task 4: Timeline

**Files:**
- Create: `docs/js/timeline.js`
- Modify: `docs/js/main.js` (one import, one view)

**Interfaces:**
- Consumes `countBy` (`state.js`); the view contract (`idxNoYears`, `state`, `data`); and `window.d3`.
- Produces `createTimeline(el, { minYear, maxYear, onBrush(from|null, to|null) })`, which returns
  `{ update(view) }`.

- [ ] **Step 1: Implement `docs/js/timeline.js`**

```js
import { countBy } from "./state.js";

// Bar chart of records per year under every filter except the year range. Brushing sets the range;
// double-clicking clears it. update() moves the brush to match the state without calling onBrush.
export function createTimeline(el, { minYear, maxYear, onBrush }) {
  const d3 = window.d3;
  const width = 960;
  const height = 150;
  const m = { top: 8, right: 8, bottom: 22, left: 44 };
  const years = d3.range(minYear, maxYear + 1);
  const x = d3.scaleLinear().domain([minYear, maxYear + 1]).range([m.left, width - m.right]);
  const y = d3.scaleLinear().range([height - m.bottom, m.top]);
  const svg = d3.select(el).append("svg")
    .attr("viewBox", `0 0 ${width} ${height}`)
    .attr("role", "img")
    .attr("aria-label", "Bar chart of records per year");
  const bars = svg.append("g").attr("class", "bars");
  const yAxis = svg.append("g").attr("class", "axis").attr("transform", `translate(${m.left},0)`);
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${height - m.bottom})`)
    .call(d3.axisBottom(x).ticks(14).tickFormat(d3.format("d")));
  const brush = d3.brushX()
    .extent([[m.left, m.top], [width - m.right, height - m.bottom]])
    .on("end", (event) => {
      if (!event.sourceEvent) return; // moved by update(), not by the reader
      if (!event.selection) {
        onBrush(null, null);
        return;
      }
      const [a, b] = event.selection.map(x.invert);
      const from = Math.max(minYear, Math.round(a));
      const to = Math.min(maxYear, Math.max(from, Math.round(b) - 1));
      onBrush(from, to);
    });
  const gBrush = svg.append("g").attr("class", "brush").call(brush);
  gBrush.on("dblclick", () => onBrush(null, null));
  const barWidth = Math.max(1, x(minYear + 1) - x(minYear) - 0.4);

  return {
    update({ data, idxNoYears, state }) {
      const counts = countBy(data.year, idxNoYears);
      const value = (yr) => counts.get(yr) || 0;
      y.domain([0, d3.max(years, value) || 1]).nice();
      yAxis.call(d3.axisLeft(y).ticks(4).tickFormat(d3.format("~s")));
      bars.selectAll("rect").data(years).join("rect")
        .attr("x", (yr) => x(yr))
        .attr("width", barWidth)
        .attr("y", (yr) => y(value(yr)))
        .attr("height", (yr) => y(0) - y(value(yr)))
        .classed("out", (yr) => (state.from !== null && yr < state.from) || (state.to !== null && yr > state.to));
      const selection = state.from === null && state.to === null
        ? null
        : [x(state.from ?? minYear), x((state.to ?? maxYear) + 1)];
      gBrush.call(brush.move, selection);
    },
  };
}
```

- [ ] **Step 2: Wire it into `docs/js/main.js`**

Add this line after the comment `// view imports: later tasks add one line each below this line`:

```js
import { createTimeline } from "./timeline.js";
```

Add this inside `createViews()`, after the comment `// views: later tasks add their views below this line`:

```js
  views.push(createTimeline($("timeline"), {
    minYear: ctx.meta.years[0],
    maxYear: ctx.meta.years[1],
    onBrush: (from, to) => setState({ from, to }),
  }));
```

- [ ] **Step 3: Check it in a browser** (`python3 -m http.server -d docs 8000`)

Expected:
- Bars run from 1686 to 1960 with the axis labelled.
- Dragging across 1850–1880 sets From/To to those years, updates the summary, and greys the bars outside the
  range.
- Typing years in From/To moves the brush.
- Double-clicking the chart clears the range.
- Ticking Consular raises the bars.
- In dark mode, the bars and axis are readable.
- The console shows no errors.

- [ ] **Step 4: Run the unit tests** (they must still pass)

Run: `npm test && python3 -m pytest tests/explorer -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add docs/js/timeline.js docs/js/main.js
git commit -m "Add the explorer timeline with year brushing

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- docs/js/timeline.js docs/js/main.js
```

---

### Task 5: Map and territory ranking

**Files:**
- Create: `docs/js/map.js`, `docs/js/ranking.js`
- Modify: `docs/js/main.js` (two imports, two views)

**Interfaces:**
- Consumes `countBy` and `topTerritories` (`state.js`); the view contract (`idxNoTerritory`, `state`, `data`);
  `ctx.land`; `window.d3`; and `window.topojson`.
- Produces:
  - `createMap(el, { land, territories, onSelect(terrIndex) })`, which returns `{ update(view) }`;
  - `createRanking(el, { territories, onSelect(terrIndex), k = 15 })`, which returns `{ update(view) }`.

- [ ] **Step 1: Implement `docs/js/map.js`**

```js
import { countBy } from "./state.js";

// One circle per territory that has coordinates and records under every filter except territory.
// Circle area is proportional to the count. Circles are focusable; Enter or Space selects.
export function createMap(el, { land, territories, onSelect }) {
  const d3 = window.d3;
  if (!land) {
    el.textContent = "The map outline couldn't be loaded.";
    return { update() {} };
  }
  const width = 640;
  const height = 330;
  const projection = d3.geoEqualEarth().fitSize([width, height], { type: "Sphere" });
  const path = d3.geoPath(projection);
  const svg = d3.select(el).append("svg")
    .attr("viewBox", `0 0 ${width} ${height}`)
    .attr("role", "group")
    .attr("aria-label", "Map of territories; each circle is sized by its number of records");
  svg.append("path").attr("class", "sphere").attr("d", path({ type: "Sphere" }));
  svg.append("path").attr("class", "land").attr("d", path(window.topojson.feature(land, land.objects.land)));
  const placed = territories
    .map((t, i) => ({ ...t, i }))
    .filter((t) => t.lat !== null && t.lon !== null)
    .map((t) => ({ ...t, xy: projection([t.lon, t.lat]) }));
  const radius = d3.scaleSqrt().range([0, 18]);
  const dots = svg.append("g").attr("class", "dots");
  const label = (t, n) => `${t.label}: ${n.toLocaleString()} records`;

  return {
    update({ data, idxNoTerritory, state }) {
      const counts = countBy(data.terr, idxNoTerritory);
      radius.domain([0, d3.max(placed, (t) => counts.get(t.i) || 0) || 1]);
      const shown = placed
        .filter((t) => counts.get(t.i))
        .sort((a, b) => counts.get(b.i) - counts.get(a.i)); // small circles drawn last, on top
      dots.selectAll("circle")
        .data(shown, (t) => t.i)
        .join((enter) => enter.append("circle")
          .attr("tabindex", 0)
          .attr("role", "button")
          .on("click", (_, t) => onSelect(t.i))
          .on("keydown", (event, t) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              onSelect(t.i);
            }
          })
          .call((c) => c.append("title")))
        .order()
        .attr("cx", (t) => t.xy[0])
        .attr("cy", (t) => t.xy[1])
        .attr("r", (t) => Math.max(2, radius(counts.get(t.i))))
        .classed("selected", (t) => state.territory === t.i)
        .attr("aria-pressed", (t) => String(state.territory === t.i))
        .attr("aria-label", (t) => label(t, counts.get(t.i)))
        .select("title")
        .text((t) => label(t, counts.get(t.i)));
    },
  };
}
```

- [ ] **Step 2: Implement `docs/js/ranking.js`**

```js
import { countBy, topTerritories } from "./state.js";

function span(className, text) {
  const s = document.createElement("span");
  s.className = className;
  if (text !== undefined) s.textContent = text;
  return s;
}

// The top k territories under every filter except territory, a muted "No territory" bar, and the selected
// territory if it is not already listed. Each bar is a button that selects (or clears) its territory.
export function createRanking(el, { territories, onSelect, k = 15 }) {
  return {
    update({ data, idxNoTerritory, state }) {
      const counts = countBy(data.terr, idxNoTerritory);
      const items = topTerritories(counts, k).map(({ terr, count }) => ({ terr, count, label: territories[terr].label }));
      const none = counts.get(-1) || 0;
      if (none) items.push({ terr: -1, count: none, label: "No territory", muted: true });
      const selected = state.territory;
      if (selected !== null && !items.some((it) => it.terr === selected)) {
        items.push({
          terr: selected,
          count: counts.get(selected) || 0,
          label: selected === -1 ? "No territory" : territories[selected].label,
          muted: selected === -1,
        });
      }
      const max = Math.max(1, ...items.map((it) => it.count));
      el.replaceChildren(...items.map((it) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = `rank${it.muted ? " muted" : ""}${it.terr === selected ? " selected" : ""}`;
        button.setAttribute("aria-pressed", String(it.terr === selected));
        const track = span("rank-track");
        const bar = span("rank-bar");
        bar.style.width = `${(100 * it.count) / max}%`;
        track.append(bar);
        button.append(span("rank-label", it.label), track, span("rank-count", it.count.toLocaleString()));
        button.addEventListener("click", () => onSelect(it.terr));
        const li = document.createElement("li");
        li.append(button);
        return li;
      }));
    },
  };
}
```

- [ ] **Step 3: Wire them into `docs/js/main.js`**

Add these after the timeline import:

```js
import { createMap } from "./map.js";
import { createRanking } from "./ranking.js";
```

Add this inside `createViews()`, after the timeline view:

```js
  const selectTerritory = (i) => setState({ territory: ctx.state.territory === i ? null : i });
  views.push(createMap($("map"), { land: ctx.land, territories: ctx.territories, onSelect: selectTerritory }));
  views.push(createRanking($("ranking"), { territories: ctx.territories, onSelect: selectTerritory }));
```

- [ ] **Step 4: Check it in a browser**

Expected:
- Land is drawn with no country borders, and circles sit on the right places (Jamaica in the Caribbean,
  Ceylon south of India).
- Hovering a circle shows `Jamaica: 365 records` (imperial only).
- Clicking a circle filters every view and highlights it, and the other circles stay visible. Clicking it
  again clears the filter.
- Tab reaches the circles, and Enter selects.
- The ranking lists 15 territories plus "No territory". Clicking a bar matches the map's behaviour.
- With Consular ticked, the "No territory" bar becomes large (about 13,000).
- At a window width under 760 px, the map and ranking stack.
- The console shows no errors.

- [ ] **Step 5: Run the unit tests**

Run: `npm test && python3 -m pytest tests/explorer -q`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add docs/js/map.js docs/js/ranking.js docs/js/main.js
git commit -m "Add the explorer map and territory ranking

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- docs/js/map.js docs/js/ranking.js docs/js/main.js
```

---

### Task 6: Record table with Gazette evidence

**Files:**
- Create: `docs/js/table.js`
- Modify: `docs/js/main.js` (one import, one view)

**Interfaces:**
- Consumes `decadeOf` and `issueURL` (`data.js`); `loadEvidence` (passed in); and the view contract (`idx`,
  `data`).
- Produces `createTable(table, pager, sortButton, { territories, loadEvidence })`, which returns
  `{ update(view) }`.

- [ ] **Step 1: Implement `docs/js/table.js`**

```js
import { decadeOf, issueURL } from "./data.js";

const PAGE_SIZE = 50;
const LINK_LABELS = { linked: "Linked", possible: "Possible", unlinked: "Unlinked" };

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

// Paged table of the filtered records (records.json is already in date order). Selecting a row opens a detail
// row with the verbatim Gazette text, loaded per decade on demand.
export function createTable(table, pager, sortButton, { territories, loadEvidence }) {
  const tbody = table.querySelector("tbody");
  const status = el("span", "page-status");
  const prev = el("button", null, "Previous");
  const next = el("button", null, "Next");
  prev.type = "button";
  next.type = "button";
  pager.replaceChildren(prev, status, next);
  let data = null;
  let rows = [];
  let page = 0;
  let newestFirst = false;

  prev.addEventListener("click", () => {
    if (page > 0) { page -= 1; draw(); }
  });
  next.addEventListener("click", () => {
    if ((page + 1) * PAGE_SIZE < rows.length) { page += 1; draw(); }
  });
  sortButton.addEventListener("click", () => {
    newestFirst = !newestFirst;
    sortButton.textContent = newestFirst ? "Newest first" : "Oldest first";
    sortButton.setAttribute("aria-pressed", String(newestFirst));
    page = 0;
    draw();
  });

  function territoryCell(i) {
    const t = data.terr[i];
    return t === -1 ? el("td", "printed", data.terrPrinted[i] || "") : el("td", null, territories[t].label);
  }

  function fillDetail(td, i, ev) {
    td.replaceChildren();
    if (!ev) {
      td.textContent = "No Gazette text was found for this record.";
      return;
    }
    td.append(el("blockquote", "evidence", ev.evidence || ""));
    const facts = [
      data.codes.basis[data.basis[i]] === "dateline"
        ? `Date from the notice's dateline: ${data.date[i]}.`
        : `The notice has no dateline; ${data.date[i]} is the issue date.`,
    ];
    if (ev.predecessor) facts.push(`In succession to ${ev.predecessor}.`);
    if (ev.period) facts.push(`Territory at this date: ${ev.period}.`);
    for (const f of facts) td.append(el("p", "facts", f));
    const source = el("p", "facts", `Issue ${ev.issue} · notice ${ev.notice_id} · `);
    const a = el("a", null, "View the issue on thegazette.co.uk");
    a.href = issueURL(ev.issue);
    a.target = "_blank";
    a.rel = "noopener";
    source.append(a);
    td.append(source);
  }

  function toggle(tr, i) {
    if (tr.getAttribute("aria-expanded") === "true") {
      tr.nextElementSibling?.remove();
      tr.setAttribute("aria-expanded", "false");
      return;
    }
    tr.setAttribute("aria-expanded", "true");
    const detail = el("tr", "detail");
    const td = el("td", null, "Loading the Gazette text…");
    td.colSpan = 6;
    detail.append(td);
    tr.after(detail);
    loadEvidence(decadeOf(data.year[i]))
      .then((ev) => fillDetail(td, i, ev[data.id[i]]))
      .catch((e) => {
        td.textContent = e.message;
        td.classList.add("error");
      });
  }

  function rowFor(i) {
    const tr = el("tr", "rec");
    tr.tabIndex = 0;
    tr.setAttribute("aria-expanded", "false");
    const link = data.link[i] === -1 ? "—" : LINK_LABELS[data.codes.link[data.link[i]]];
    tr.append(
      el("td", "date", data.date[i]),
      el("td", null, data.name[i]),
      el("td", null, data.office[i]),
      territoryCell(i),
      el("td", null, data.codes.kind[data.kind[i]]),
      el("td", null, link),
    );
    tr.addEventListener("click", () => toggle(tr, i));
    tr.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        toggle(tr, i);
      }
    });
    return tr;
  }

  function draw() {
    const ordered = newestFirst ? [...rows].reverse() : rows;
    const start = page * PAGE_SIZE;
    const end = Math.min(rows.length, start + PAGE_SIZE);
    tbody.replaceChildren(...ordered.slice(start, end).map(rowFor));
    status.textContent = rows.length
      ? `${(start + 1).toLocaleString()}–${end.toLocaleString()} of ${rows.length.toLocaleString()}`
      : "No records match these filters.";
    prev.disabled = page === 0;
    next.disabled = end >= rows.length;
  }

  return {
    update(view) {
      data = view.data;
      rows = view.idx;
      page = 0;
      draw();
    },
  };
}
```

- [ ] **Step 2: Wire it into `docs/js/main.js`**

Add this after the ranking import:

```js
import { createTable } from "./table.js";
```

Add this inside `createViews()`, after the ranking view:

```js
  views.push(createTable($("records"), $("pager"), $("sort-dir"), { territories: ctx.territories, loadEvidence }));
```

- [ ] **Step 3: Check the Gazette issue link pattern**

Open these in a normal browser, not curl, because the site blocks scripted requests:
- `https://www.thegazette.co.uk/London/issue/6873` (1730)
- `https://www.thegazette.co.uk/London/issue/24837` (1880)
- `https://www.thegazette.co.uk/London/issue/42230` (1960)

Expected: each opens that issue. If the pattern is wrong, fix `issueURL` in `data.js` and its test in
`tests/js/data.test.js` to match the working pattern, then run `npm test`.

- [ ] **Step 4: Check it in a browser**

Expected:
- The table shows 50 rows and `1–50 of 11,966`; Next and Previous page through.
- "Oldest first" toggles to "Newest first", and the first row's date changes to 1960.
- Selecting a row (click, or Tab and Enter) opens the Gazette text, the date basis, the predecessor (if any),
  the territory period, and a working issue link. Selecting it again closes it.
- Rows from 1730, 1880 and 1950 all load their text.
- Consular rows with no territory show the printed place in grey italics and "—" for KG link.
- Filters that match nothing show "No records match these filters."
- Renaming `docs/data/evidence_1880.json` shows the `Couldn't load …` message in that row only. Rename it
  back.

- [ ] **Step 5: Run the unit tests**

Run: `npm test && python3 -m pytest tests/explorer -q`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add docs/js/table.js docs/js/main.js
git commit -m "Add the explorer record table with Gazette evidence

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- docs/js/table.js docs/js/main.js tests/js/data.test.js docs/js/data.js
```

(`tests/js/data.test.js` and `docs/js/data.js` are only changed if Step 3 needed a fix; listing them unchanged
is harmless.)

---

### Task 7: CSV download

**Files:**
- Create: `docs/js/csv.js`
- Modify: `docs/js/main.js` (one import, one handler)
- Test: `tests/js/csv.test.js`

**Interfaces:**
- Consumes `decadeOf` (`data.js`), `loadEvidence`, and `current` (`main.js`).
- Produces:
  - `CSV_COLUMNS`;
  - `csvCell(value)`;
  - `buildCSV(data, territories, idx, evidenceByDecade: Map<number, object>)`, which returns a string with
    CRLF line ends.

- [ ] **Step 1: Write the failing test** in `tests/js/csv.test.js`

```js
import test from "node:test";
import assert from "node:assert/strict";
import { CSV_COLUMNS, csvCell, buildCSV } from "../../docs/js/csv.js";
import { makeData, territories } from "./fixture.js";

test("csvCell quotes commas, quotes and newlines", () => {
  assert.equal(csvCell("plain"), "plain");
  assert.equal(csvCell('a "b", c'), '"a ""b"", c"');
  assert.equal(csvCell("a\nb"), '"a\nb"');
  assert.equal(csvCell(null), "");
  assert.equal(csvCell(undefined), "");
  assert.equal(csvCell(1850), "1850");
});

test("buildCSV writes a header and one row per record", () => {
  const evidence = new Map([[1850, {
    "a#0": { evidence: "Downing Street, March 4, 1850.", predecessor: "X", issue: 21000, notice_id: "21000-5",
             period: "Colony of Jamaica (1655-1962)" },
  }]]);
  const lines = buildCSV(makeData(), territories, [0, 1], evidence).split("\r\n");
  assert.equal(lines[0], CSV_COLUMNS.join(","));
  assert.equal(lines[1], 'a#0,1850-03-04,dateline,1850,imperial,appoint,John Smith,Governor,Jamaica,Jamaica,linked,21000,21000-5,X,Colony of Jamaica (1655-1962),"Downing Street, March 4, 1850."');
  assert.equal(lines[2], "b#0,1850-06-01,published,1850,foreign_consular,approve,Señor Don Pedro Ruiz,Consul of Spain,,Liverpool,,,,,,");
  assert.equal(lines[3], "");
  assert.equal(lines.length, 4);
});
```

- [ ] **Step 2: Run the test to check it fails**

Run: `npm test`
Expected: `csv.test.js` fails with `ERR_MODULE_NOT_FOUND` for `docs/js/csv.js`; the other tests pass.

- [ ] **Step 3: Implement `docs/js/csv.js`**

```js
import { decadeOf } from "./data.js";

export const CSV_COLUMNS = [
  "record_id", "date", "date_basis", "year", "subtype", "kind", "appointee", "office", "territory",
  "territory_printed", "kg_link", "issue", "notice_id", "predecessor", "territory_period", "evidence",
];

export function csvCell(value) {
  if (value === null || value === undefined) return "";
  const s = String(value);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

// evidenceByDecade: Map from decade to that decade's evidence file contents.
export function buildCSV(data, territories, idx, evidenceByDecade) {
  const lines = [CSV_COLUMNS.join(",")];
  for (const i of idx) {
    const ev = evidenceByDecade.get(decadeOf(data.year[i]))?.[data.id[i]] ?? {};
    const t = data.terr[i];
    const row = [
      data.id[i], data.date[i], data.codes.basis[data.basis[i]], data.year[i],
      data.codes.subtype[data.subtype[i]], data.codes.kind[data.kind[i]], data.name[i], data.office[i],
      t === -1 ? "" : territories[t].label, data.terrPrinted[i],
      data.link[i] === -1 ? "" : data.codes.link[data.link[i]],
      ev.issue, ev.notice_id, ev.predecessor, ev.period, ev.evidence,
    ];
    lines.push(row.map(csvCell).join(","));
  }
  return `${lines.join("\r\n")}\r\n`;
}
```

- [ ] **Step 4: Run the tests to check they pass**

Run: `npm test`
Expected: 16 tests pass, 0 fail.

- [ ] **Step 5: Wire the download into `docs/js/main.js`**

Add these after the table import:

```js
import { buildCSV } from "./csv.js";
import { decadeOf } from "./data.js";
```

Add this function directly above `function createViews()`:

```js
async function downloadCSV() {
  const button = $("download");
  const label = button.textContent;
  button.textContent = "Preparing CSV…";
  button.setAttribute("aria-busy", "true");
  try {
    const idx = current;
    const decades = [...new Set(idx.map((i) => decadeOf(ctx.data.year[i])))];
    const loaded = await Promise.all(decades.map((d) => loadEvidence(d).then((ev) => [d, ev])));
    const csv = buildCSV(ctx.data, ctx.territories, idx, new Map(loaded));
    const url = URL.createObjectURL(new Blob(["﻿", csv], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `gazette-appointments-${idx.length}.csv`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (e) {
    showError(e.message);
  } finally {
    button.textContent = label;
    button.removeAttribute("aria-busy");
  }
}
```

Add this inside `createViews()`, after the table view:

```js
  $("download").addEventListener("click", downloadCSV);
```

- [ ] **Step 6: Check it in a browser**

- Filter to Jamaica, 1850–1880, and select Download filtered CSV.
  Expected: `gazette-appointments-<n>.csv`, where `<n>` equals the summary count. It opens in a spreadsheet
  with 16 columns, accented names intact (the file has a UTF-8 BOM), and the evidence filled in.
- Download with no filters but Consular ticked.
  Expected: all 33,014 rows. This fetches every decade's evidence once.

- [ ] **Step 7: Commit**

```bash
git add docs/js/csv.js docs/js/main.js tests/js/csv.test.js
git commit -m "Add CSV download of the filtered records

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- docs/js/csv.js docs/js/main.js tests/js/csv.test.js
```

---

### Task 8: Publishing and release checks

**Files:**
- Create: `docs/.nojekyll` (empty)
- Modify: `README.md` (an "Explorer" section and layout rows)

**Interfaces:**
- Consumes everything above. Produces nothing used by code.

- [ ] **Step 1: Add `docs/.nojekyll`**

Run: `touch docs/.nojekyll`

- [ ] **Step 2: Document the explorer in `README.md`**

Insert this section before `## Accuracy`:

```markdown
## Explorer

A static explorer for the imperial and consular appointment records is in [`docs/`](docs/), published with
GitHub Pages: a timeline, a map of territories, a territory ranking and a record table with the Gazette text
of each notice. To rebuild its data after the records or links change:

    python3 explorer/build_data.py --linker-version v2.2

Territory coordinates are in [`explorer/territory_coords.csv`](explorer/territory_coords.csv)
(`explorer/fetch_coords.py` refreshes the Wikidata rows and keeps the manual ones). Tests:
`python3 -m pytest tests/explorer` and `npm test`. To view it locally: `python3 -m http.server -d docs`.
```

In the `## Repository layout` code block, add these lines before the `data/` line:

```
explorer/          build scripts for the explorer: territory coordinates, data build, vendored libraries
docs/              the explorer (GitHub Pages), its design spec and implementation plan
```

- [ ] **Step 3: Full release check in a browser**

Run: `python3 -m http.server -d docs 8000`. Check in light mode, dark mode (OS setting), and at a 400 px
window width.
- [ ] The default view shows `11,966 of 33,014 records · 1686–1960`, and all four views agree.
- [ ] For five filter combinations (territory + years, text + Consular, kind = acting, "No territory" +
      Consular, Reset), the summary count equals the table's `of N` and the downloaded CSV's row count.
- [ ] Rows from three different centuries load their evidence.
- [ ] The whole page can be used with the keyboard alone: filters, year inputs, map circles, ranking bars,
      table rows, pager and download.
- [ ] The browser's network panel shows no requests to any host other than localhost.
- [ ] Spot-check five records against their issue on thegazette.co.uk: name, office and date match.

- [ ] **Step 4: Person review of the coordinates (blocking)**

Ask the user to review `explorer/territory_coords.csv`, especially the `manual` rows and any Wikidata point
that looks odd on the map. This is required before publication. Apply any corrections they give, re-run
`python3 explorer/build_data.py --linker-version v2.2`, and continue.

- [ ] **Step 5: Run all tests**

Run: `npm test && python3 -m pytest tests/explorer -q`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add docs/.nojekyll README.md explorer/territory_coords.csv docs/data
git commit -m "Document and prepare the explorer for GitHub Pages

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- docs/.nojekyll README.md explorer/territory_coords.csv docs/data
```

- [ ] **Step 7: Hand over publishing to the user**

Publishing is the user's action, not the implementer's. Tell the user what to do, in this order:
1. Merge or push the `explorer` branch.
2. In the repository's Settings → Pages, set the source to "Deploy from a branch", `main`, `/docs`.

The site will be at `https://jburnford.github.io/The_London_Gazette/`.
