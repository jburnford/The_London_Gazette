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


def fallback_labels(records):
    """Labels in the territories that have no QID of their own (their QID is a territorial-evolution one)."""
    labels, own = set(), set()
    for r in records:
        lab = r.get("territory_norm")
        if r.get("subtype") not in SUBTYPES or not lab:
            continue
        labels.add(lab)
        if r.get("territory_qid"):
            own.add(lab)
    return labels - own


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


def merge(existing, territories, coords, fallback=()):
    """existing: {label: row}. Manual rows are kept as they are; every other row is rebuilt.

    fallback: labels whose QID is a territorial-evolution one rather than their own; their rows say so in the note.
    Existing rows whose label is no longer a territory are dropped, with a warning on stderr."""
    for lab in sorted(set(existing) - set(territories)):
        print(f"warning: dropping {existing[lab]['source']} row for {lab!r}: no longer among the territories",
              file=sys.stderr)
    rows = []
    for lab, qid in sorted(territories.items()):
        old = existing.get(lab)
        if old and old["source"] == "manual":
            rows.append(old)
        elif qid and qid in coords:
            lat, lon = coords[qid]
            rows.append({"label": lab, "qid": qid, "lat": f"{lat:.4f}", "lon": f"{lon:.4f}",
                         "source": "wikidata",
                         "note": f"via territorial-evolution QID {qid}" if lab in fallback else ""})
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
    rows = merge(read_csv(OUT), territories, coords, fallback_labels(records))
    write_csv(OUT, rows)
    by = collections.Counter(r["source"] for r in rows)
    print(f"{len(rows)} territories: {by['wikidata']} from Wikidata, {by['manual']} manual, {by['missing']} missing")
    for r in rows:
        if r["source"] == "missing":
            print(f"  missing: {r['label']} ({r['note']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
