"""Scale the step-0 sample to corpus-wide notice estimates, by decade and type, using markdown size.
Writes corpus_estimates.csv (decade x type: est_notices, est_mchars) and prints a summary."""
import csv, collections, gzip, json, os, sys
G = "/mnt/data/gazette"
OUT = sys.argv[1] if len(sys.argv) > 1 else G + "/kg_step0"
size = collections.Counter()
for r in csv.DictReader(open(G + "/metadata.csv")):
    i = int(r["issue"]); y = int(r["date"].split()[-1])
    if not 1665 <= y <= 1960: continue
    p = f"{G}/chandra2/gazette_{i:06d}/gazette_{i:06d}.md"
    if os.path.exists(p): size[y // 10 * 10] += os.path.getsize(p)
samp_size = collections.Counter(); n = collections.defaultdict(collections.Counter); c = collections.defaultdict(collections.Counter)
seen = set()
for l in gzip.open(OUT + "/notices.jsonl.gz", "rt"):
    r = json.loads(l); d = r["year"] // 10 * 10
    if r["issue"] not in seen:
        seen.add(r["issue"]); samp_size[d] += os.path.getsize(f"{G}/chandra2/gazette_{r['issue']:06d}/gazette_{r['issue']:06d}.md")
    if r["kind"] in ("notice", "table"):
        n[d][r["type"]] += 1; c[d][r["type"]] += r["chars"]
rows = []
tot = collections.Counter()
for d in sorted(n):
    k = size[d] / samp_size[d]
    for t in n[d]:
        rows.append((d, t, round(n[d][t] * k), round(c[d][t] * k / 1e6, 2)))
        tot[t] += n[d][t] * k
with open(OUT + "/corpus_estimates.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["decade", "type", "est_notices", "est_mchars"]); w.writerows(rows)
print("corpus size (GB of md):", round(sum(size.values()) / 1e9, 2), "| est. notices+tables:", round(sum(tot.values()) / 1e6, 2), "M")
for t, v in tot.most_common(25): print(f"  {t:32s} {v/1e3:8.0f}k")
print("by decade (est. notices, k):", {d: round(sum(n[d].values()) * size[d] / samp_size[d] / 1e3) for d in sorted(n)})
