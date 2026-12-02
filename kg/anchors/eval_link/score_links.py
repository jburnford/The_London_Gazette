"""Score the linker against independent link judgements.  usage: python3 score_links.py dev|test

Strong precision: of records the linker links strongly (strong / strong-kgdup), the share whose linked
person is the gold match (or one of its gold duplicates). Records judged 'unsure' are reported apart.
Recall: of records with a gold match, the share the linker links strongly to the right person
(and, separately, strongly or possibly)."""
import collections, glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from link_ickg import load_kg, candidates, decide
SET = sys.argv[1]
cards = {c["record_id"]: c for c in json.load(open(f"{HERE}/{SET}_cards.json"))}
gold = {}
for f in sorted(glob.glob(f"{HERE}/gold_{SET}_part*.jsonl")):
    for l in open(f):
        if l.strip(): g = json.loads(l); gold[g["record_id"]] = g
recs = {}
for l in open("/mnt/data/gazette/kg_anchors/colonial_appointments.jsonl"):
    r = json.loads(l)
    if r["record_id"] in cards: recs[r["record_id"]] = r
persons, events, by_sur = load_kg()
c = collections.Counter(); errs = []
for rid, card in cards.items():
    g = gold.get(rid)
    if not g: c["no_gold"] += 1; continue
    if rid not in recs: c["dropped_by_parser"] += 1; continue
    letter2pid = {x["cand"]: x["person_id"] for x in card["candidates"]}
    gm = g["match"]
    good = ({letter2pid[gm]} | {letter2pid[a] for a in g.get("also_same", []) if a in letter2pid}) if gm in letter2pid else set()
    status, links, _ = decide(recs[rid], candidates(recs[rid], persons, events, by_sur), persons, events)
    pred = links[0]["person_id"] if links else None
    strong = status in ("strong", "strong-kgdup")
    c["gold_" + ("match" if good else gm)] += 1
    if strong:
        if gm == "unsure": c["strong_on_unsure"] += 1
        elif pred in good: c["strong_ok"] += 1
        else: c["strong_wrong"] += 1; errs.append(("strong_wrong", rid, g, status, links[:2]))
    elif status == "strong-ambiguous": c["ambiguous"] += 1
    elif status == "possible":
        if good and pred in good: c["possible_ok"] += 1
        elif gm == "unsure": c["possible_on_unsure"] += 1
        else: c["possible_wrong"] += 1
    if good and not (strong and pred in good):
        c["missed"] += 1
        if not (status == "possible" and pred in good): errs.append(("missed", rid, g, status, links[:2]))
n_strong = c["strong_ok"] + c["strong_wrong"]
n_match = c["gold_match"]
print(f"== {SET}: {len(gold)} judged ({c['dropped_by_parser']} no longer parsed as imperial records); gold match {n_match}, none {c['gold_none']}, unsure {c['gold_unsure']}")
print(f"  strong links: {n_strong + c['strong_on_unsure']}  correct {c['strong_ok']}, wrong {c['strong_wrong']}, on unsure {c['strong_on_unsure']}")
print(f"  strong precision {c['strong_ok']/max(1,n_strong):.2f}   strong recall {c['strong_ok']/max(1,n_match):.2f}   strong+possible recall {(c['strong_ok']+c['possible_ok'])/max(1,n_match):.2f}")
print(f"  possible: right person {c['possible_ok']}, wrong {c['possible_wrong']}, on unsure {c['possible_on_unsure']};  ambiguous {c['ambiguous']}")
with open(f"{HERE}/link_errors_{SET}.jsonl", "w") as f:
    for e in errs: f.write(json.dumps(e, ensure_ascii=False) + "\n")
