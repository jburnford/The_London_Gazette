"""Build the appointments explorer's data files in docs/data/ from data/colonial_appointments/.

usage: python3 explorer/build_data.py --linker-version v2.2 [--out docs/data]
Writes records.json, territories.json, meta.json, evidence_<decade>.json and, from data/issues/issues.csv,
issues.json for the issue archive page. If a check fails it exits 1
and writes nothing. See docs/specs/2026-12-03-appointments-explorer-design.md.
"""
import argparse
import collections
import csv
import datetime
import gzip
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/colonial_appointments"
COORDS = ROOT / "explorer/territory_coords.csv"
ISSUES = ROOT / "data/issues/issues.csv"
# Dates in issues.csv that are plainly wrong, with the correction. They come from the date_note in the
# ocr_11 manifest (e.g. issue 40511 sits between issues of 10 and 17 June 1955 but is dated 1995).
ISSUE_DATE_FIXES = {
    1486: "1679-02-12",
    1539: "1680-08-16",
    1829: "1683-05-28",
    19748: "1839-07-05",
    20684: "1846-12-18",
    25639: "1886-11-02",
    27065: "1899-03-24",
    40511: "1955-06-14",
}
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
    day = datetime.date(int(y), MONTHS[m.lower()], int(d))
    return day.isoformat()


def record_date(rec):
    """(iso date, year, basis): the dateline date if printed, else the issue date."""
    rid = rec.get("record_id")
    if rec.get("dateline_date"):
        iso, basis = rec["dateline_date"], "dateline"
        try:
            if datetime.date.fromisoformat(iso).isoformat() != iso:
                raise ValueError(iso)
        except (ValueError, TypeError):
            raise BuildError(f"record {rid} has a malformed dateline_date: {iso!r}") from None
    else:
        try:
            iso, basis = pub_iso(rec["pub_date"]), "published"
        except (ValueError, KeyError, AttributeError, TypeError):
            raise BuildError(f"record {rid} has a malformed pub_date: {rec.get('pub_date')!r}") from None
    return iso, int(iso[:4]), basis


def read_jsonl(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_coords(path):
    with open(path, newline="", encoding="utf-8") as f:
        return {row["label"]: row for row in csv.DictReader(f)}


def _num(s):
    return float(s) if s not in ("", None) else None


def period_text(tp, year):
    """Return (text, dropped). ee_years is "YYYY-YYYY", "YYYY-None" (open end) or absent. An open end reads
    "Name (from 1609)". If the years parse and the record's year is outside them, the period is wrong for this
    record, so return (None, True)."""
    name = tp.get("ee_name")
    if not name:
        return None, False
    years = tp.get("ee_years")
    parts = str(years).split("-") if years else []
    if len(parts) != 2:
        return (f"{name} ({years})" if years else name), False
    lo, hi = (int(x) if x.strip().isdigit() else None for x in parts)
    if lo is None and hi is None:
        return name, False
    if (lo is not None and year < lo) or (hi is not None and year > hi):
        return None, True
    if hi is None:
        return f"{name} (from {lo})", False
    if lo is None:
        return f"{name} (to {hi})", False
    return f"{name} ({lo}-{hi})", False


def build(records, links, coords, linker_version, built, dropped=None):
    """Return {file name: JSON-serialisable object}. records: all source records, any subtype.
    links: {record_id: linker status}. coords: {label: territory_coords.csv row}.
    dropped: optional Counter, incremented per period name omitted because it doesn't cover the record's year."""
    keep = sorted((r for r in records if r["subtype"] in SUBTYPES),
                  key=lambda r: (record_date(r)[0], r["record_id"]))
    labels = sorted({r["territory_norm"] for r in keep if r.get("territory_norm")})
    missing = [lab for lab in labels if lab not in coords]
    if missing:
        raise BuildError("territories missing from territory_coords.csv: " + ", ".join(missing))
    t_index = {lab: i for i, lab in enumerate(labels)}
    qid_votes = collections.defaultdict(collections.Counter)
    for r in keep:
        if r.get("territory_norm") and r.get("territory_qid"):
            qid_votes[r["territory_norm"]][r["territory_qid"]] += 1

    def territory_qid(lab):
        votes = qid_votes.get(lab)
        # most common value; ties broken by sorting
        return min(votes, key=lambda q: (-votes[q], q)) if votes else None
    kinds = sorted({r["appointment_kind"] for r in keep})
    cols = {c: [] for c in COLUMNS}
    evidence = collections.defaultdict(dict)
    for r in keep:
        iso, year, basis = record_date(r)
        appointee = r.get("appointee")
        name = appointee.get("name") if isinstance(appointee, dict) else None
        if not isinstance(name, str) or not isinstance(r.get("office"), str):
            raise BuildError(f"record {r['record_id']} has a non-string appointee name or office: "
                             f"{name!r}, {r.get('office')!r}")
        if r["subtype"] == "imperial":
            if r["record_id"] not in links:
                raise BuildError(f"imperial record {r['record_id']} has no row in ickg_links")
            status = links[r["record_id"]]
            if status not in LINK_OF_STATUS:
                raise BuildError(f"record {r['record_id']} has an unknown link status: {status!r}")
            link = LINKS.index(LINK_OF_STATUS[status])
        else:
            link = -1
        values = {"id": r["record_id"], "date": iso, "year": year, "basis": BASES.index(basis),
                  "subtype": SUBTYPES.index(r["subtype"]), "kind": kinds.index(r["appointment_kind"]),
                  "terr": t_index.get(r.get("territory_norm"), -1), "terr_printed": r.get("territory"),
                  "name": name, "office": r["office"], "link": link}
        for c in COLUMNS:
            cols[c].append(values[c])
        tp = r.get("territory_period") or {}
        period, was_dropped = period_text(tp, year)
        if was_dropped and dropped is not None:
            dropped[tp["ee_name"]] += 1
        evidence[f"evidence_{year // 10 * 10}.json"][r["record_id"]] = {
            "evidence": r.get("evidence"), "predecessor": r.get("predecessor"), "issue": r["issue"],
            "notice_id": r["notice_id"],
            "period": period}
    territories = [{"label": lab, "qid": territory_qid(lab), "lat": _num(coords[lab]["lat"]),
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
    if len(set(rj["id"])) != len(rj["id"]):
        raise BuildError("duplicate record ids")
    codes, n_terr = rj["codes"], len(outputs["territories.json"])
    for i, rid in enumerate(rj["id"]):
        sub = rj["subtype"][i]
        problems = []
        if not -1 <= rj["terr"][i] < n_terr:
            problems.append("terr out of range")
        for col in ("kind", "basis", "subtype"):
            if not 0 <= rj[col][i] < len(codes[col]):
                problems.append(f"{col} code out of range")
        if not -1 <= rj["link"][i] < len(codes["link"]):
            problems.append("link code out of range")
        elif (rj["link"][i] == -1) != (0 <= sub < len(codes["subtype"]) and codes["subtype"][sub] == "foreign_consular"):
            problems.append("link must be -1 exactly for consular records")
        if rj["year"][i] != int(rj["date"][i][:4]):
            problems.append("year does not match date")
        if i and rj["date"][i] < rj["date"][i - 1]:
            problems.append("dates not sorted")
        ev = outputs.get(f"evidence_{rj['year'][i] // 10 * 10}.json", {})
        if rid not in ev:
            problems.append("no evidence entry")
        if problems:
            raise BuildError(f"record {rid}: " + "; ".join(problems))
    src = collections.Counter(r["subtype"] for r in records if r["subtype"] in SUBTYPES)
    got = collections.Counter(rj["codes"]["subtype"][s] for s in rj["subtype"])
    if got != src:
        raise BuildError(f"record counts differ from the source: built {dict(got)}, source {dict(src)}")
    n_ev = sum(len(v) for k, v in outputs.items() if k.startswith("evidence_"))
    if n_ev != len(rj["id"]):
        raise BuildError(f"{n_ev} evidence entries for {len(rj['id'])} records")


def build_issues(issue_rows, records):
    """issues.json for the archive page: one column per field, in issue order. `n` is the number of explorer
    records from that issue. Dates are as printed, so before 1752 January-March carry the previous year."""
    rows = []
    for row in issue_rows:
        try:
            issue = int(row["issue"])
            date = ISSUE_DATE_FIXES.get(issue) or pub_iso(row["date"])
            pages = int(row["pages"])
        except (ValueError, KeyError, AttributeError, TypeError):
            raise BuildError(f"issues.csv has a malformed row: {row!r}") from None
        rows.append((issue, date, pages))
    rows.sort()
    numbers = [r[0] for r in rows]
    if len(set(numbers)) != len(numbers):
        dup = sorted(k for k, v in collections.Counter(numbers).items() if v > 1)
        raise BuildError(f"issues.csv repeats issue numbers: {dup[:10]}")
    per_issue = collections.Counter(int(r["issue"]) for r in records if r.get("subtype") in SUBTYPES)
    missing = sorted(set(per_issue) - set(numbers))
    if missing:
        raise BuildError(f"{len(missing)} record issues are not in issues.csv, e.g. {missing[:10]}")
    return {"issue": numbers, "date": [r[1] for r in rows], "pages": [r[2] for r in rows],
            "n": [per_issue.get(r[0], 0) for r in rows]}


def date_warnings(records):
    """Records whose dateline year differs from the issue year by more than 1."""
    out = []
    for r in records:
        if r["subtype"] in SUBTYPES and r.get("dateline_date"):
            try:
                gap = abs(int(r["dateline_date"][:4]) - int(pub_iso(r["pub_date"])[:4]))
            except (ValueError, KeyError, AttributeError, TypeError):
                continue
            if gap > 1:
                out.append(r["record_id"])
    return out


def write_atomically(outputs, out):
    """Write all files to a sibling temp dir, then move them into out; drop stale evidence files last."""
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=out.parent, prefix=".build_data_"))
    try:
        for name, obj in outputs.items():
            (tmp / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        for name in outputs:
            os.replace(tmp / name, out / name)
        for stale in out.glob("evidence_*.json"):
            if stale.name not in outputs:
                stale.unlink()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--linker-version", required=True, help="linker version of ickg_links, e.g. v2.2")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    records = read_jsonl(SRC / "colonial_appointments.jsonl.gz")
    links = {row["record_id"]: row["status"] for row in read_jsonl(SRC / "ickg_links.jsonl.gz")}
    dropped = collections.Counter()
    try:
        outputs = build(records, links, read_coords(COORDS), args.linker_version,
                        datetime.date.today().isoformat(), dropped)
        check(outputs, records)
        with open(ISSUES, newline="", encoding="utf-8") as f:
            outputs["issues.json"] = build_issues(list(csv.DictReader(f)), records)
    except BuildError as e:
        print(f"build failed: {e}", file=sys.stderr)
        return 1
    write_atomically(outputs, args.out)
    odd = date_warnings(records)
    if odd:
        print(f"warning: {len(odd)} records have a dateline year more than 1 year from the issue year: "
              + ", ".join(odd), file=sys.stderr)
    if dropped:
        print(f"warning: {sum(dropped.values())} territory periods omitted because they don't cover the record's "
              "year: " + "; ".join(f"{k} x{v}" for k, v in sorted(dropped.items())), file=sys.stderr)
    meta = outputs["meta.json"]
    print(f"wrote {sum(meta['counts'].values()):,} records ({meta['counts']['imperial']:,} imperial, "
          f"{meta['counts']['foreign_consular']:,} consular), {len(outputs['territories.json'])} territories, "
          f"{len(meta['decades'])} evidence files, {len(outputs['issues.json']['issue']):,} issues to {args.out}")
    nulls = [t["label"] for t in outputs["territories.json"] if t["lat"] is None]
    if nulls:
        print("territories without coordinates (not on the map): " + ", ".join(nulls))
    return 0


if __name__ == "__main__":
    sys.exit(main())
