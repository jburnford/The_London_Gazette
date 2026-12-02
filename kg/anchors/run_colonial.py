"""Run the colonial-appointment parser over every notice in /mnt/data/gazette/kg_notices.
Writes /mnt/data/gazette/kg_anchors/colonial_appointments.jsonl (one row per appointment record)
and prints counts by decade / subtype / territory resolution."""
import collections, glob, gzip, json, os, re, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_colonial import parse_notice, TRIGGER, norm

OUT = "/mnt/data/gazette/kg_anchors"; os.makedirs(OUT, exist_ok=True)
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

if __name__ == "__main__":
    files = sorted(glob.glob("/mnt/data/gazette/kg_notices/notices_*.jsonl.gz"))
    c_dec, c_sub, c_res = collections.Counter(), collections.Counter(), collections.Counter()
    with Pool(8) as pool, open(OUT + "/colonial_appointments.jsonl", "w") as fo:
        for recs in pool.imap_unordered(work, files):
            for r in recs:
                fo.write(json.dumps(r, ensure_ascii=False) + "\n")
                y = int((r["dateline_date"] or r["pub_date"][-4:])[:4])
                c_dec[y // 10 * 10] += 1; c_sub[r["subtype"]] += 1
                tp = r.get("territory_period")
                c_res["no territory" if not r["territory_norm"] else "territory, no period match" if not tp else
                      "period (date mismatch)" if tp["date_mismatch"] else "period match"] += 1
    print("records:", sum(c_dec.values()), dict(c_sub))
    print("territory resolution:", dict(c_res))
    print("by decade:", dict(sorted(c_dec.items())))
