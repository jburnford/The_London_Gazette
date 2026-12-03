"""Score the colonial-appointment parser against gold annotations.

usage: python3 -I score.py dev|test|test2 [--show-errors N] [--parser MODULE]
(--parser parse_colonial.frozen_v0.9 scores a frozen copy; test2 also reports strata A (random) and B (imperial-weighted))
Lenient: a record is found when subtype and surname match. Strict (v1.0): name, territory and dateline must
also be right. Reads eval/<set>_notices.json and eval/gold_<set>_part*.jsonl, runs parse_notice on each notice, matches
records within a notice (same subtype family, name similarity), and reports record-level P/R/F1 and
field accuracy on matched pairs, overall and by era. Writes eval/errors_<set>.jsonl for review.
"""
import collections, glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import importlib
PARSER = sys.argv[sys.argv.index("--parser") + 1] if "--parser" in sys.argv else "parse_colonial"
if PARSER.startswith("parse_colonial."):          # file names with dots: load by path
    import importlib.util
    _sp = importlib.util.spec_from_file_location("pc_frozen", os.path.join(os.path.dirname(HERE), PARSER + ".py"))
    _m = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_m)
else:
    _m = importlib.import_module(PARSER)
parse_notice = _m.parse_notice
# gold territories are labelled with the scored parser's own gazetteer, so a frozen version is scored as it
# was at the time (the live gazetteer would change its territory scores)
find_territories = _m.find_territories

SET = sys.argv[1]
SHOW = int(sys.argv[sys.argv.index("--show-errors") + 1]) if "--show-errors" in sys.argv else 0
era = lambda y: "1700-1799" if y < 1800 else "1800-1861" if y < 1862 else "1862-1913" if y < 1914 else "1914-1960"


def nrm(s):
    s = (s or "").lower().replace("ſ", "s")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(?:the|of|a|an|his|her|majesty|majestys|s|said|esq|esquire|mr|in|for|and)\b", " ", s)
    return " ".join(s.split())


def toks(s): return set(nrm(s).split())


def sim(a, b):
    A, B = toks(a), toks(b)
    if not A and not B: return 1.0
    if not A or not B: return 0.0
    return len(A & B) / len(A | B)


def name_sim(a, b):
    A, B = nrm(a).split(), nrm(b).split()
    if not A or not B: return 0.0
    if A[-1] != B[-1] and sim(a, b) < 0.5: return 0.0
    return max(sim(a, b), 0.6 if A[-1] == B[-1] else 0.0)


def terr_labels(s):
    return {h[2] for h in find_territories(s or "")}


gold = collections.defaultdict(list)
for f in glob.glob(f"{HERE}/gold_{SET}_part*.jsonl"):
    for l in open(f):
        l = l.strip()
        if not l: continue
        r = json.loads(l)
        if r.get("subtype") != "none": gold[r["notice_id"]].append(r)
notices = json.load(open(f"{HERE}/{SET}_notices.json"))

strict = collections.defaultdict(collections.Counter)
FIELDS = ["name", "office", "territory", "kind", "predecessor", "dateline_date", "prior_post", "postnominals", "title"]
tot = collections.defaultdict(collections.Counter)      # era -> tp/fp/fn
fld = collections.defaultdict(collections.Counter)      # field -> ok/n
fld_era = collections.defaultdict(collections.Counter)
errors = []
for n in notices:
    e = era(n["year"])
    st = n.get("stratum")
    pred = [p for p in parse_notice(n)]
    g = gold.get(n["id"], [])
    used = set()
    for gr in g:
        fam = gr["subtype"]
        best, bs = None, 0.0
        for i, p in enumerate(pred):
            if i in used or p["subtype"] != fam: continue
            s = name_sim(gr.get("name"), p["appointee"]["name"])
            # same person can hold two offices in one notice: break ties on office similarity
            s2 = s + 0.01 * sim(gr.get("office"), p["office"])
            if s >= 0.5 and s2 > bs: best, bs = i, s2
        if best is None:
            tot[e]["fn"] += 1; tot["ALL"]["fn"] += 1; tot["sub:" + fam]["fn"] += 1
            if st: tot[f"stratum {st}"]["fn"] += 1; tot[f"stratum {st} imperial"]["fn"] += fam == "imperial"
            errors.append({"type": "missed", "notice_id": n["id"], "year": n["year"], "gold": gr}); continue
        used.add(best); p = pred[best]
        tot[e]["tp"] += 1; tot["ALL"]["tp"] += 1; tot["sub:" + fam]["tp"] += 1
        if st: tot[f"stratum {st}"]["tp"] += 1; tot[f"stratum {st} imperial"]["tp"] += fam == "imperial"
        a = p["appointee"]
        checks = {
            "name": nrm(gr.get("name")) == nrm(a["name"]),
            "office": sim(gr.get("office"), p["office"]) >= 0.8,
            # v1.0 scorer: a gold territory the gazetteer cannot label is compared as text, so the parser's
            # gazetteer gaps count as errors instead of agreeing by both being empty
            "territory": (bool(terr_labels(gr.get("territory"))) and (
                              terr_labels(gr.get("territory")) == ({p["territory_norm"]} if p["territory_norm"] else set())
                              or (bool(p.get("territories_all")) and terr_labels(gr.get("territory")) == set(p["territories_all"] or []))))
                         or (not gr.get("territory") and not p["territory_norm"] and not p["territory"])
                         or (bool(gr.get("territory")) and not terr_labels(gr.get("territory")) and sim(gr.get("territory"), p["territory"]) >= 0.6),
            "kind": (gr.get("kind") or "appoint") == p["appointment_kind"],
            "predecessor": nrm(gr.get("predecessor")) == nrm(p["predecessor"]) or sim(gr.get("predecessor"), p["predecessor"]) >= 0.7,
            "dateline_date": (gr.get("dateline_date") or None) == (p["dateline_date"] or None),
            "prior_post": sim(gr.get("prior_post"), a["prior_post"]) >= 0.6,
            "postnominals": nrm(gr.get("postnominals")) == nrm(a["postnominals"]),
            "title": nrm(gr.get("title")) == nrm(a["title"]),
        }
        for k, ok in checks.items():
            fld[k]["ok"] += ok; fld[k]["n"] += 1
            fld_era[(k, e)]["ok"] += ok; fld_era[(k, e)]["n"] += 1
        bad = [k for k, ok in checks.items() if not ok]
        # strict: the record also has the right name, territory and dateline
        if checks["name"] and checks["territory"] and checks["dateline_date"]:
            strict["ALL"]["tp"] += 1; strict["sub:" + fam]["tp"] += 1
        if bad:
            errors.append({"type": "field", "notice_id": n["id"], "year": n["year"], "fields": bad,
                           "gold": {k: gr.get(k) for k in FIELDS},
                           "pred": {"name": a["name"], "title": a["title"], "postnominals": a["postnominals"], "prior_post": a["prior_post"],
                                    "office": p["office"], "territory": p["territory"], "territory_norm": p["territory_norm"],
                                    "kind": p["appointment_kind"], "predecessor": p["predecessor"], "dateline_date": p["dateline_date"]}})
    for i, p in enumerate(pred):
        if i not in used:
            tot[e]["fp"] += 1; tot["ALL"]["fp"] += 1; tot["sub:" + p["subtype"]]["fp"] += 1
            if st: tot[f"stratum {st}"]["fp"] += 1; tot[f"stratum {st} imperial"]["fp"] += p["subtype"] == "imperial"
            errors.append({"type": "spurious", "notice_id": n["id"], "year": n["year"],
                           "pred": {"subtype": p["subtype"], "name": p["appointee"]["name"], "office": p["office"], "territory": p["territory"]},
                           "evidence": p["evidence"][:200]})

def prf(c):
    P = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 0
    R = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 0
    F = 2 * P * R / (P + R) if P + R else 0
    return f"P {P:.2f}  R {R:.2f}  F1 {F:.2f}  (tp {c['tp']}, fp {c['fp']}, fn {c['fn']})"

print(f"== {SET} ({PARSER}): {len(notices)} notices, {sum(len(v) for v in gold.values())} gold records")
for k in ["ALL", "1700-1799", "1800-1861", "1862-1913", "1914-1960", "sub:imperial", "sub:foreign_consular", "sub:honour_order",
          "stratum A", "stratum A imperial", "stratum B", "stratum B imperial"]:
    if tot[k]: print(f"  {k:22s} {prf(tot[k])}")
for k in ["ALL", "sub:imperial"]:
    c = tot[k]; t = strict[k]["tp"]
    if c["tp"]:
        P = t / (c["tp"] + c["fp"]); R = t / (c["tp"] + c["fn"]); F = 2 * P * R / (P + R) if P + R else 0
        print(f"  strict {k:15s} P {P:.2f}  R {R:.2f}  F1 {F:.2f}  (name, territory and dateline also right: {t} of {c['tp']})")
print("  field accuracy on matched records:")
for k in FIELDS:
    c = fld[k]
    by = "  ".join(f"{e} {fld_era[(k, e)]['ok']}/{fld_era[(k, e)]['n']}" for e in ["1700-1799", "1800-1861", "1862-1913", "1914-1960"] if fld_era[(k, e)]["n"])
    print(f"    {k:14s} {c['ok']}/{c['n']} = {c['ok']/max(1,c['n']):.2f}   [{by}]")
with open(f"{HERE}/errors_{SET}.jsonl", "w") as f:
    for x in errors: f.write(json.dumps(x, ensure_ascii=False) + "\n")
if SHOW:
    for x in errors[:SHOW]: print(json.dumps(x, ensure_ascii=False)[:400])
