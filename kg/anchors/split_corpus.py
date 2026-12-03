"""Segment + classify every OCR'd Gazette issue; write all notices, sharded by decade.
Output: /mnt/data/gazette/kg_notices/notices_<decade>.jsonl.gz  (one row per notice/table, with offsets)
Each row: id, issue, date, year, seq, start, end, kind, cue, section, type, family, text"""
import collections, csv, gzip, json, os, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "step0"))   # this repo's kg/step0
from segment import segment
from classify import classify_issue
G = "/mnt/data/gazette"; OUT = G + "/kg_notices"

def work(a):
    i, d, y = a
    p = f"{G}/chandra2/gazette_{i:06d}/gazette_{i:06d}.md"
    if not os.path.exists(p): return y, []
    ns = segment(open(p, errors="replace").read(), i); labs = classify_issue(ns, y)
    return y, [{"id": f"{i}-{n.start}", "issue": i, "date": d, "year": y, "seq": n.seq, "start": n.start, "end": n.end,
                "kind": n.kind, "cue": n.cue, "section": n.section, "type": t, "family": f, "text": n.text}
               for n, (t, f) in zip(ns, labs) if n.kind in ("notice", "table")]

if __name__ == "__main__":
    todo = [(int(r["issue"]), r["date"], int(r["date"].split()[-1])) for r in csv.DictReader(open(G + "/metadata.csv"))]
    todo = [t for t in todo if 1665 <= t[2] <= 1960]
    files = {}; cnt = collections.Counter()
    with Pool(8) as pool:
        for y, rows in pool.imap_unordered(work, todo, chunksize=20):
            dec = y // 10 * 10
            if dec not in files: files[dec] = gzip.open(f"{OUT}/notices_{dec}.jsonl.gz", "wt")
            for r in rows:
                files[dec].write(json.dumps(r) + "\n"); cnt[r["type"]] += 1
    for f in files.values(): f.close()
    json.dump(cnt, open(OUT + "/type_counts.json", "w"), indent=1)
    print(len(todo), "issues;", sum(cnt.values()), "notices")
