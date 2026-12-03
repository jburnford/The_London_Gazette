"""Run the colonial-appointment parser over every notice in /mnt/data/gazette/kg_notices.
Writes /mnt/data/gazette/kg_anchors/colonial_appointments.jsonl (one row per appointment record)
and prints counts by decade / subtype / territory resolution."""
import collections, gzip, json, os, re, sys, tempfile
from pathlib import Path
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_colonial import parse_notice, TRIGGER, norm

OUT = Path(os.environ.get("GAZ_ANCHOR_DIR", "/mnt/data/gazette/kg_anchors"))
NOTICES = Path(os.environ.get("GAZ_NOTICE_DIR", "/mnt/data/gazette/kg_notices"))
PRE = re.compile(r"plea[sſ]|appoint", re.I)     # v1.0: also pleaſed / pleas'd

def work(path):
    recs = []
    for l in gzip.open(path, "rt"):
        n = json.loads(l)
        if n["kind"] != "notice": continue
        early = int(n["year"]) < 1870 and re.search(r"\bto be\b", n["text"])   # v1.0: parser's pre-1870 fallback
        if not PRE.search(n["text"]) and not early: continue
        if not TRIGGER.search(norm(n["text"])) and not early: continue
        recs.extend(parse_notice(n))
    return recs

def run(notices, out):
    files = sorted(notices.glob("notices_*.jsonl.gz"))
    if not files:
        raise SystemExit(f"No notice shards found in {notices}")
    expected = {f"notices_{year}.jsonl.gz" for year in range(1660, 1961, 10)}
    missing = expected - {p.name for p in files}
    if missing:
        raise SystemExit("Incomplete Gazette corpus, missing shards: " + ", ".join(sorted(missing)))
    out.mkdir(parents=True, exist_ok=True)
    c_dec, c_sub, c_res = collections.Counter(), collections.Counter(), collections.Counter()
    target = out / "colonial_appointments.jsonl"
    tmp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=out, delete=False)
    try:
        with tmp as fo, Pool(8) as pool:
            for recs in pool.imap(work, files):
                for r in recs:
                    fo.write(json.dumps(r, ensure_ascii=False) + "\n")
                    y = int((r["dateline_date"] or r["pub_date"][-4:])[:4])
                    c_dec[y // 10 * 10] += 1; c_sub[r["subtype"]] += 1
                    tp = r.get("territory_period")
                    c_res["no territory" if not r["territory_norm"] else "territory, no period match" if not tp else
                          "period (date mismatch)" if tp["date_mismatch"] else "period match"] += 1
        if not c_sub:
            raise SystemExit("No appointment records were produced")
        if target.exists():
            os.chmod(tmp.name, target.stat().st_mode & 0o777)
        os.replace(tmp.name, target)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    print("records:", sum(c_dec.values()), dict(c_sub))
    print("territory resolution:", dict(c_res))
    print("by decade:", dict(sorted(c_dec.items())))


if __name__ == "__main__":
    run(NOTICES, OUT)
