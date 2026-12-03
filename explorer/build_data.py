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
