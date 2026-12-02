"""Step 0 census: segment + classify the stratified sample, write notices and coverage tables.

usage: python3 -I run_census.py [OUT_DIR]   (default /mnt/data/gazette/kg_step0)
Writes:
  notices.jsonl.gz      one row per segment (issue, date, year, seq, start, end, cue, section, type, family, chars, text)
  coverage_family.csv   share of notice characters by family x decade
  coverage_type.csv     notices and characters by type x era
  unclassified_sample.txt  random unclassified segments, for rule iteration
"""
import collections, csv, gzip, json, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from segment import segment          # noqa: E402
from classify import classify_issue  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/data/gazette/kg_step0")
OUT.mkdir(parents=True, exist_ok=True)
G = Path("/mnt/data/gazette/chandra2")
sample = json.load(open(HERE / "sample_issues.json"))


def era(y):
    return "1665-1759" if y < 1760 else "1760-1849" if y < 1850 else "1850-1913" if y < 1914 else "1914-1960"


fam_chars = collections.defaultdict(collections.Counter)   # decade -> family -> chars
type_stats = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))  # era -> type -> [n, chars]
cue_stats = collections.Counter()
uncl = []
with gzip.open(OUT / "notices.jsonl.gz", "wt") as fo:
    for r in sample:
        stem = f"gazette_{r['issue']:06d}"
        md = (G / stem / f"{stem}.md").read_text(errors="replace")
        ns = segment(md, r["issue"])
        labels = classify_issue(ns, r["year"])
        for n, (typ, fam) in zip(ns, labels):
            chars = len(n.text)
            fam_chars[r["decade"]][fam] += chars
            if n.kind in ("notice", "table"):
                ts = type_stats[era(r["year"])][typ]; ts[0] += 1; ts[1] += chars
                cue_stats[n.cue.split("|")[0].split("+")[0]] += 1
            if typ == "unclassified":
                uncl.append((r["issue"], r["year"], n.cue, n.section, n.text))
            fo.write(json.dumps({"issue": r["issue"], "date": r["date"], "year": r["year"], "seq": n.seq,
                                 "start": n.start, "end": n.end, "cue": n.cue, "section": n.section,
                                 "kind": n.kind, "type": typ, "family": fam, "chars": chars, "text": n.text}) + "\n")

FAMS = ["person-legal", "company", "state", "military", "news", "property/local", "economic", "other", "furniture"]
with open(OUT / "coverage_family.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["decade", "issues", "kchars"] + FAMS + ["unclassified_share"])
    dec_issues = collections.Counter(r["decade"] for r in sample)
    for d in sorted(fam_chars):
        tot = sum(fam_chars[d].values()) or 1
        un = 0
        w.writerow([d, dec_issues[d], round(tot / 1000)] + [round(100 * fam_chars[d][k] / tot, 1) for k in FAMS] + [""])

with open(OUT / "coverage_type.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["era", "type", "notices", "kchars", "share_of_era_chars"])
    for e in sorted(type_stats):
        tot = sum(v[1] for v in type_stats[e].values()) or 1
        for t, (n, c) in sorted(type_stats[e].items(), key=lambda kv: -kv[1][1]):
            w.writerow([e, t, n, round(c / 1000), round(100 * c / tot, 1)])

random.seed(7)
with open(OUT / "unclassified_sample.txt", "w") as f:
    for i, y, cue, sec, t in random.sample(uncl, min(150, len(uncl))):
        f.write(f"##### {i} {y} [{cue}] sect={sec[:50]!r}\n{t[:500]}\n\n")

tot_n = sum(v[0] for e in type_stats.values() for v in e.values())
tot_c = sum(v[1] for e in type_stats.values() for v in e.values())
un_n = sum(type_stats[e]["unclassified"][0] for e in type_stats); un_c = sum(type_stats[e]["unclassified"][1] for e in type_stats)
print(f"notices {tot_n}, unclassified {un_n} ({100*un_n/tot_n:.1f}% of notices, {100*un_c/tot_c:.1f}% of chars)")
print("cues", cue_stats.most_common())
for e in sorted(type_stats):
    tot = sum(v[1] for v in type_stats[e].values())
    u = type_stats[e]["unclassified"]
    print(f"{e}: {sum(v[0] for v in type_stats[e].values())} notices, unclassified {100*u[1]/tot:.1f}% chars; top:",
          ", ".join(f"{t} {100*c/tot:.0f}%" for t, (n, c) in sorted(type_stats[e].items(), key=lambda kv: -kv[1][1])[:8]))
