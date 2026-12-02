"""Link Gazette colonial-appointment records to persons in the Imperial Careers KG
(col_matching data/kg = Colonial Office List, data/iol = India Office List).

For each Gazette record: candidate KG persons share the normalised surname and have compatible forenames
(first initial must agree; differing full first names reject). Evidence is then scored:
  +3  a KG career event in the same colony within +/-2 years of the Gazette date
  +1  a KG career event in the same colony at any date
  +1  the KG event's position shares a key office word with the Gazette office (governor, secretary, judge...)
  +1  full first forename matches (not just the initial)
  reject if birth year makes the appointment age < 16 or > 85
Links with score >= 4 are 'strong', 2-3 'possible'. Ambiguous strong links (2+ persons) are marked.

Outputs (in /mnt/data/gazette/kg_anchors/):
  ickg_links.jsonl         one row per Gazette record with its best link(s) and evidence
  review_date_check.csv    Gazette date vs the matched KG event's year (the Gazette is treated as the
                           authoritative date; disagreements are candidate fixes for the KG)
"""
import collections, csv, json, os, re, sys
KG = os.path.expanduser("~/Documents/ceylon/col_matching/data")
OUT = "/mnt/data/gazette/kg_anchors"
TITLES = {"SIR", "HON", "HONOURABLE", "THE", "RIGHT", "REV", "REVEREND", "DR", "MR", "MRS", "MISS", "LADY", "LORD",
          "CAPTAIN", "CAPT", "MAJOR", "COLONEL", "COL", "GENERAL", "LIEUTENANT", "LT", "ADMIRAL", "A", "VENERABLE"}
PARTICLES = {"DE", "VAN", "VON", "DA", "DI", "LE", "LA", "DU", "DES", "DEL", "ST", "SAINT", "MAC", "MC"}
OFFICE_WORDS = ["governor", "lieutenant-governor", "secretary", "treasurer", "judge", "justice", "attorney", "solicitor",
                "surgeon", "auditor", "collector", "magistrate", "council", "commissioner", "resident", "administrator",
                "bishop", "chaplain", "registrar", "inspector", "superintendent", "postmaster", "surveyor", "agent",
                "consul", "president", "advocate", "receiver", "comptroller", "engineer", "officer", "master"]


def norm_sur(s):
    return re.sub(r"[^A-Z]", "", (s or "").upper().replace("Ü", "U").replace("É", "E"))


def split_gazette_name(name):
    toks = [t for t in re.split(r"[\s]+", re.sub(r"[,()]", " ", name)) if t]
    toks = [t for t in toks if t.upper().strip(".") not in TITLES]
    if not toks: return None, []
    sur = toks[-1]
    # compound surnames with particles: 'de Silva', 'van Buren'
    i = len(toks) - 2
    while i >= 0 and toks[i].upper().strip(".") in PARTICLES:
        sur = toks[i] + sur; i -= 1
    return norm_sur(sur), [t.strip(".").upper() for t in toks[:i + 1]]


def fore_tokens(given):
    return [t.strip(".").upper() for t in re.split(r"[\s.]+", given or "") if t and t.strip(".").upper() not in TITLES]


def compatible(g_fore, k_fore):
    """(ok, full_first_match)"""
    if not g_fore or not k_fore:
        return True, False
    a, b = g_fore[0], k_fore[0]
    if a[0] != b[0]:
        return False, False
    if len(a) > 1 and len(b) > 1:
        return (a == b), (a == b)
    return True, False


def load_kg():
    persons, events = {}, collections.defaultdict(list)
    by_sur = collections.defaultdict(list)
    for corp in ("kg", "iol"):
        base = f"{KG}/{corp}/graph_stage3"
        for l in open(base + "/persons.jsonl"):
            p = json.loads(l); p["corpus"] = "co" if corp == "kg" else "iol"
            persons[p["person_id"]] = p
            by_sur[norm_sur(p["surname"])].append(p["person_id"])
        for l in open(base + "/career_facts.jsonl"):
            e = json.loads(l)
            events[e["person_id"]].append((e.get("year_start"), e.get("colony_label"), (e.get("position_raw") or "") + " " + (e.get("role_label") or "")))
    return persons, events, by_sur


def office_words(s):
    s = (s or "").lower()
    return {w for w in OFFICE_WORDS if w in s}


def link(rec, persons, events, by_sur):
    sur, fore = split_gazette_name(rec["appointee"]["name"])
    if not sur: return []
    when = rec.get("dateline_date") or ""
    year = int(when[:4]) if when else int(re.findall(r"\d{4}", rec.get("pub_date") or "0000")[-1])
    colony = rec.get("territory_norm")
    ow = office_words(rec.get("office"))
    out = []
    for pid in by_sur.get(sur, []):
        p = persons[pid]
        ok, full = compatible(fore, fore_tokens(p["given_names"]))
        if not ok: continue
        by = p.get("birth_year")
        if by and not (16 <= year - by <= 85): continue
        score, ev, best_ev = (1 if full else 0), [], None
        same_col = [e for e in events[pid] if colony and e[1] == colony]
        near = [e for e in same_col if e[0] and abs(e[0] - year) <= 2]
        if near:
            score += 3; best_ev = min(near, key=lambda e: abs(e[0] - year)); ev.append(f"KG event {best_ev[0]} {colony}: {best_ev[2].strip()[:60]}")
        elif same_col:
            score += 1; ev.append(f"KG has {colony} at other dates")
        cand = near or same_col or events[pid]
        if ow and any(ow & office_words(e[2]) for e in cand):
            score += 1; ev.append("office word match")
            if not best_ev:
                ow_ev = [e for e in cand if ow & office_words(e[2]) and e[0]]
                if ow_ev: best_ev = min(ow_ev, key=lambda e: abs(e[0] - year))
        same_post = [e for e in same_col if e[0] and ow and (ow & office_words(e[2]))]
        sp = min(same_post, key=lambda e: abs(e[0] - year)) if same_post else None
        if score >= 2:
            out.append({"person_id": pid, "corpus": p["corpus"], "kg_name": f"{p['given_names']} {p['surname']}",
                        "score": score, "evidence": ev, "kg_event_year": best_ev[0] if best_ev else None,
                        "kg_event": best_ev[2].strip()[:80] if best_ev else None,
                        "same_post_year": sp[0] if sp else None, "same_post_event": sp[2].strip()[:80] if sp else None})
    out.sort(key=lambda x: -x["score"])
    return out


if __name__ == "__main__":
    persons, events, by_sur = load_kg()
    recs = [json.loads(l) for l in open(OUT + "/colonial_appointments.jsonl")]
    stats = collections.Counter(); per_dec = collections.defaultdict(collections.Counter)
    with open(OUT + "/ickg_links.jsonl", "w") as fo, open(OUT + "/review_date_check.csv", "w", newline="") as fc:
        w = csv.writer(fc)
        w.writerow(["record_id", "gazette_date", "appointee", "office", "territory", "kg_person", "kg_name", "kg_event_year", "kg_event", "diff_years", "status"])
        for r in recs:
            if r["subtype"] != "imperial": continue
            links = link(r, persons, events, by_sur)
            strong = [x for x in links if x["score"] >= 4]
            status = ("strong" if len(strong) == 1 else "strong-ambiguous" if strong else "possible" if links else "unlinked")
            y = int((r["dateline_date"] or r["pub_date"][-4:])[:4])
            stats[status] += 1; per_dec[y // 10 * 10][status] += 1
            fo.write(json.dumps({"record_id": r["record_id"], "status": status, "links": links[:3]}, ensure_ascii=False) + "\n")
            if len(strong) == 1 and r["dateline_date"]:
                k = strong[0]
                if k["same_post_year"]:
                    d = int(r["dateline_date"][:4]) - k["same_post_year"]
                    st = "same year" if d == 0 else "within 1 year" if abs(d) == 1 else "same post, year differs"
                    w.writerow([r["record_id"], r["dateline_date"], r["appointee"]["name"], r["office"], r["territory_norm"],
                                k["person_id"], k["kg_name"], k["same_post_year"], k["same_post_event"], d, st])
                else:
                    w.writerow([r["record_id"], r["dateline_date"], r["appointee"]["name"], r["office"], r["territory_norm"],
                                k["person_id"], k["kg_name"], "", "", "", "post not in KG (Gazette adds it)"])
    print("link status (imperial records):", dict(stats))
    for d in sorted(per_dec):
        if d >= 1780: print(d, dict(per_dec[d]))
