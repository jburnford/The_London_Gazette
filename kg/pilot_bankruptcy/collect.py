"""Segment + classify every issue dated 1770-1869 and keep bankruptcy-family notices.
Writes /mnt/data/gazette/kg_pilot_bankruptcy/notices_1770_1869.jsonl.gz"""
import csv, gzip, json, os, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.expanduser("~/Documents/gazette_ocr/kg/step0"))
from segment import segment
from classify import classify_issue
G = "/mnt/data/gazette"
OUT = G + "/kg_pilot_bankruptcy/notices_1770_1869.jsonl.gz"
KEEP = lambda t: t.startswith("bankruptcy_")

def work(a):
    i, d, y = a
    p = f"{G}/chandra2/gazette_{i:06d}/gazette_{i:06d}.md"
    if not os.path.exists(p): return []
    md = open(p, errors="replace").read()
    ns = segment(md, i); labs = classify_issue(ns, y)
    return [{"id": f"{i}-{n.seq}-{n.start}", "issue": i, "date": d, "year": y, "start": n.start, "end": n.end,
             "type": t, "section": n.section, "text": n.text} for n, (t, f) in zip(ns, labs) if n.kind == "notice" and KEEP(t)]

if __name__ == "__main__":
    todo = []
    for r in csv.DictReader(open(G + "/metadata.csv")):
        y = int(r["date"].split()[-1])
        if 1770 <= y <= 1869: todo.append((int(r["issue"]), r["date"], y))
    n = 0
    with Pool(8) as pool, gzip.open(OUT, "wt") as fo:
        for rows in pool.imap_unordered(work, todo, chunksize=20):
            for r in rows: fo.write(json.dumps(r) + "\n"); n += 1
    print(len(todo), "issues;", n, "bankruptcy notices")
