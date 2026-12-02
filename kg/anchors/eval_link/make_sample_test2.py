"""Fresh held-out link sample ("test2", 2026-12-01) for linker v2.2, built as make_sample.py but: all years
(1700+, not 1840+), excluding every notice in the dev and test samples, seed 11, 120 records.

Original description:
Build the link-judgement sample independently of the linker's scoring.

Population: imperial Gazette records dated 1840+ with at least one broad candidate in the KG:
same normalised surname, same first initial (or no forenames on one side), and a KG span
(career events + List editions) overlapping the Gazette year +/-15. Up to 10 candidates are shown,
those with any event in the record's territory first, then by person_id. Uniform random sample,
seed 7, split into dev and test (120 each).
"""
import json, random, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from link_ickg import load_kg, split_gazette_name, fore_tokens, rec_year
HERE = os.path.dirname(os.path.abspath(__file__))
persons, events, by_sur = load_kg()
SEEN = {c["record_id"].split("#")[0] for s in ("dev", "test") for c in json.load(open(f"{HERE}/{s}_cards.json"))}
pop = []
for l in open("/mnt/data/gazette/kg_anchors/colonial_appointments.jsonl"):
    r = json.loads(l)
    if r["subtype"] != "imperial": continue
    y = rec_year(r)
    if r["notice_id"] in SEEN: continue
    sur, fore = split_gazette_name(r["appointee"]["name"])
    if not sur: continue
    cands = []
    for pid in by_sur.get(sur, []):
        p = persons[pid]; kf = fore_tokens(p["given_names"])
        if fore and kf and fore[0][0] != kf[0][0]: continue
        if not p["span"] or y < p["span"][0] - 15 or y > p["span"][1] + 15: continue
        cands.append(pid)
    if cands: pop.append((r, cands))
print("population", len(pop))
random.seed(11); random.shuffle(pop)
def card(r, cands):
    t = r.get("territory_norm")
    cands = sorted(cands, key=lambda pid: (not any(e["colony"] == t for e in events[pid]), pid))
    out = {"record_id": r["record_id"], "gazette": {"name": r["appointee"]["name"], "title": r["appointee"].get("title"),
           "postnominals": r["appointee"].get("postnominals"), "prior_post": r["appointee"].get("prior_post"),
           "office": r["office"], "territory": r.get("territory"), "date": r.get("dateline_date") or r.get("pub_date"),
           "evidence": (r.get("evidence") or "")[:500]}, "n_candidates_total": len(cands), "candidates": []}
    for i, pid in enumerate(cands[:10]):
        p = persons[pid]
        evs = sorted([e for e in events[pid]], key=lambda e: (e["year"] or 0, e["seq"] or 0))
        out["candidates"].append({"cand": chr(65 + i), "person_id": pid, "name": f"{p['given_names']} {p['surname']}",
            "birth_year": p.get("birth_year"), "list": "Colonial Office List" if p["corpus"] == "co" else "India Office List",
            "list_editions": f"{min(p['editions'])}-{max(p['editions'])}" if p.get("editions") else None,
            "career": [f"{e['year'] or '?'}: {e['text'].split(' | ')[0]}" + (f" [{e['colony']}]" if e["colony"] else "") for e in evs][:30]})
    return out
for name, part in (("test2", pop[:120]),):
    cards = [card(r, c) for r, c in part]
    json.dump(cards, open(f"{HERE}/{name}_cards.json", "w"), ensure_ascii=False, indent=1)
    for k in range(2):
        with open(f"{HERE}/{name}_part{k+1}.txt", "w") as f:
            for c in cards[k * 60:(k + 1) * 60]:
                g = c["gazette"]
                f.write(f"########## RECORD {c['record_id']}\nGAZETTE: {g['name']} | title: {g['title']} | postnominals: {g['postnominals']} | prior post: {g['prior_post']}\n  office: {g['office']} | territory: {g['territory']} | date: {g['date']}\n  text: {g['evidence']}\n")
                f.write(f"CANDIDATES ({c['n_candidates_total']} found, {len(c['candidates'])} shown):\n")
                for p in c["candidates"]:
                    f.write(f"  [{p['cand']}] {p['name']} | born {p['birth_year']} | {p['list']} editions {p['list_editions']}\n")
                    for e in p["career"]: f.write(f"        {e}\n")
                f.write("\n")
