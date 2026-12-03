"""Build the London Gazette layer for the Imperial Careers KG.

Reads the imperial appointment records and the v2 links, and writes a self-contained layer to
~/Documents/ceylon/col_matching/data/gazette/ (graph_stage3 is not modified):

  gazette_notices.jsonl      one row per imperial appointment record (the anchor): appointee as printed,
                             office, territory (KG label, QID, territorial-evolution colony_id), exact
                             dates, notice id and evidence text
  gazette_person_links.jsonl record -> KG person, for strong links (and links to KG duplicate pairs)
  gazette_attestations.jsonl the record confirms an existing KG career fact (same person, compatible
                             role, same territory, KG year within 1 of the Gazette year): adds the exact
                             date and the Gazette citation to (person_id, seq)
  gazette_career_facts.jsonl new career facts for linked KG persons (posts the KG lacks, or the same post
                             with a year 2+ apart), shaped like graph_stage3/career_facts.jsonl plus
                             date_start, notice_id, source='london_gazette'
  gazette_persons.jsonl      new persons for unlinked records, clustered within the Gazette (same surname
                             and full forenames, chained within 25 years; 2+ full forenames or the same
                             territory needed to chain). A cluster that also contains a strongly linked
                             record inherits that link (status 'via_gazette_cluster')
  review_possible_links.jsonl  candidate links not merged (possible / ambiguous), for review
  review_date_conflicts.csv  same post in the KG with a year 2+ from the Gazette date (Gazette = authority)
  review_kg_duplicates.csv   KG person pairs one Gazette appointment fits equally (KG dedup candidates)
  gazette_manifest.json      counts, method, evaluation
"""
import collections, csv, json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
# merge v1 ran with linker v2.1: load the frozen copy, not the live link_ickg
_sp = importlib.util.spec_from_file_location("link_ickg_frozen_v2_1", os.path.join(os.path.dirname(os.path.abspath(__file__)), "link_ickg.frozen_v2.1.py"))
_lk = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_lk)
load_kg, role_keys, roles_compatible, split_gazette_name, rec_year, ABBR, ANCH = (
    _lk.load_kg, _lk.role_keys, _lk.roles_compatible, _lk.split_gazette_name, _lk.rec_year, _lk.ABBR, _lk.OUT)

DST = os.path.expanduser("~/Documents/ceylon/col_matching/data/gazette")
os.makedirs(DST, exist_ok=True)
persons, events, by_sur = load_kg()

# role key -> existing KG role node (ids from graph_stage3/roles.jsonl, shared by the CO and IOL corpora)
ROLE_NODE = {
    "governor": ("Q132050", "governor"), "governor_general": ("Q382844", "governor-general"),
    "lieutenant_governor": ("colkg:lieutenant_governor", "lieutenant governor"),
    "high_commissioner": ("Q123695", "high commissioner"),
    "administrator": ("colkg:administrator_of_the_government", "administrator of the government"),
    "chief_secretary": ("colkg:colonial_secretary", "colonial secretary"),
    "attorney_general": ("Q1501926", "attorney general"), "solicitor_general": ("Q7557772", "solicitor general"),
    "chief_justice": ("Q3188089", "chief justice"), "puisne_judge": ("colkg:puisne_judge", "puisne judge"),
    "judge": ("Q16533", "judge"),
    "executive_council": ("colkg:member_of_executive_council", "member of the executive council"),
    "legislative_council": ("colkg:member_of_legislative_council", "member of legislative council"),
    "privy_council": ("colkg:privy_councillor", "privy councillor"),
    "council_generic": ("colkg:member_of_council", "member of council"),
    "treasurer": ("Q388338", "treasurer"), "auditor": ("Q10949665", "auditor"),
    "medical": ("colkg:colonial_surgeon", "colonial surgeon"), "bishop": ("Q29182", "bishop"),
    "archdeacon": ("colkg:archdeacon", "archdeacon"), "chaplain": ("Q208762", "chaplain"),
    "resident_magistrate": ("colkg:resident_magistrate", "resident magistrate"),
    "resident": ("colkg:resident", "resident"), "magistrate": ("Q4594605", "magistrate"),
    "collector_customs": ("colkg:collector_of_customs", "collector of customs"),
    "surveyor_general": ("Q7647118", "surveyor general"),
    "public_works": ("colkg:director_of_public_works", "director of public works"),
    "postmaster": ("Q1416611", "postmaster"), "registrar": ("Q6104047", "registrar"),
    "provost_marshal": ("Q7252814", "provost marshal"), "police": ("colkg:superintendent_of_police", "superintendent of police"),
    "crown_agent": ("colkg:crown_agent", "crown agent"), "counsel": ("Q1533366", "king's counsel"),
    "commissioner": ("Q524778", "commissioner"), "secretary": ("Q80687", "secretary"),
}
# most specific key first when an office carries several
KEY_ORDER = [k for k, _ in _lk.ROLE_PATTERNS]

recs = [json.loads(l) for l in open(ANCH + "/colonial_appointments.jsonl")]
recs = [r for r in recs if r["subtype"] == "imperial"]
links = {json.loads(l)["record_id"]: json.loads(l) for l in open(ANCH + "/ickg_links.jsonl")}


def iso(r):
    return r.get("dateline_date") or None


def gz_role(office):
    ks = sorted(role_keys(office), key=KEY_ORDER.index)
    nodes = [ROLE_NODE[k] for k in ks if k in ROLE_NODE]
    return ks, nodes


f_not = open(f"{DST}/gazette_notices.jsonl", "w")
f_lnk = open(f"{DST}/gazette_person_links.jsonl", "w")
f_att = open(f"{DST}/gazette_attestations.jsonl", "w")
f_fac = open(f"{DST}/gazette_career_facts.jsonl", "w")
f_rev = open(f"{DST}/review_possible_links.jsonl", "w")
f_dc = open(f"{DST}/review_date_conflicts.csv", "w", newline=""); w_dc = csv.writer(f_dc)
w_dc.writerow(["record_id", "notice_id", "gazette_date", "appointee", "office", "territory", "person_id", "kg_name",
               "kg_seq", "kg_year", "kg_event", "diff_years"])
C = collections.Counter()
linked_pid = {}     # record_id -> [person_id, ...]
for r in recs:
    rid, y = r["record_id"], rec_year(r)
    tp = r.get("territory_period") or {}
    ks, rnodes = gz_role(r["office"])
    f_not.write(json.dumps({
        "record_id": rid, "notice_id": r["notice_id"], "issue": r["issue"], "pub_date": r["pub_date"],
        "dateline_date": iso(r), "year": y, "issuing_office": r.get("issuing_office"),
        "name": r["appointee"]["name"], "title": r["appointee"].get("title"),
        "postnominals": r["appointee"].get("postnominals"), "prior_post": r["appointee"].get("prior_post"),
        "office": r["office"], "role_keys": ks, "role_id": rnodes[0][0] if rnodes else None,
        "role_label": rnodes[0][1] if rnodes else None, "appointment_kind": r.get("appointment_kind"),
        "predecessor": r.get("predecessor"), "territory_printed": r.get("territory"),
        "territory_label": r.get("territory_norm"), "territory_qid": r.get("territory_qid"),
        "ee_colony_id": tp.get("colony_id"), "ee_qid": tp.get("ee_qid"), "ee_years": tp.get("ee_years"),
        "ee_date_mismatch": tp.get("date_mismatch"), "evidence": r.get("evidence"),
        "parser_version": r.get("parser_version")}, ensure_ascii=False) + "\n")
    L = links.get(rid) or {"status": "unlinked", "links": []}
    st = L["status"]
    if st in ("possible", "strong-ambiguous"):
        f_rev.write(json.dumps({"record_id": rid, "status": st, "name": r["appointee"]["name"], "office": r["office"],
                                "territory": r.get("territory_norm"), "date": iso(r) or r["pub_date"],
                                "candidates": L["links"]}, ensure_ascii=False) + "\n")
    if st not in ("strong", "strong-kgdup"):
        continue
    targets = L["links"] if st == "strong-kgdup" else L["links"][:1]
    linked_pid[rid] = [t["person_id"] for t in targets]
    for t in targets:
        pid = t["person_id"]
        f_lnk.write(json.dumps({"record_id": rid, "person_id": pid, "corpus": t["corpus"], "status": st,
                                "evidence": t["evidence"], "linker": "link_ickg v2.1"}, ensure_ascii=False) + "\n")
        C["links"] += 1
    t = targets[0]; pid = t["person_id"]
    sp_year, sp_seq = t.get("same_post_year"), t.get("same_post_seq")
    if sp_year is not None and abs(sp_year - y) <= 1:
        for tt in targets:
            if tt.get("same_post_seq") is None: continue
            f_att.write(json.dumps({"person_id": tt["person_id"], "seq": tt["same_post_seq"], "kg_year": tt["same_post_year"],
                                    "date_start": iso(r), "year_gazette": y, "diff_years": y - tt["same_post_year"],
                                    "record_id": rid, "notice_id": r["notice_id"], "source": "london_gazette"},
                                   ensure_ascii=False) + "\n")
        C["attest"] += 1
        continue
    if sp_year is not None:
        w_dc.writerow([rid, r["notice_id"], iso(r) or r["pub_date"], r["appointee"]["name"], r["office"],
                       r.get("territory_norm"), pid, t["kg_name"], sp_seq, sp_year, t.get("same_post_event"), y - sp_year])
        C["date_conflict"] += 1
    for tt in targets:
        f_fac.write(json.dumps({
            "person_id": tt["person_id"], "seq": f"gz:{rid}",
            "role_id": rnodes[0][0] if rnodes else None, "role_label": rnodes[0][1] if rnodes else None,
            "role_keys": ks, "is_acting": r.get("appointment_kind") in ("acting", "provisional"),
            "org_id": None, "org_label": None, "org_type": None, "place_qid": None, "place_label": None,
            "colony_qid": r.get("territory_qid"), "colony_label": r.get("territory_norm"),
            "ee_colony_id": tp.get("colony_id"), "year_start": y, "year_end": None, "date_start": iso(r),
            "position_raw": r["office"], "role_source": "gazette_rules", "org_source": None,
            "source": "london_gazette", "record_id": rid, "notice_id": r["notice_id"]}, ensure_ascii=False) + "\n")
    C["new_fact"] += 1

# ---- new persons: unlinked records, clustered within the Gazette ----------------------------------
def name_key(r):
    sur, fore = split_gazette_name(r["appointee"]["name"])
    fore = tuple(ABBR.get(t, t) for t in fore)
    return sur, fore

groups = collections.defaultdict(list)
for r in recs:
    sur, fore = name_key(r)
    if sur and any(len(t) > 1 for t in fore):
        groups[(sur, fore)].append(r)
cluster_of = {}
for (sur, fore), rs in groups.items():
    rs.sort(key=rec_year)
    nfull = sum(len(t) > 1 for t in fore)
    cur = [rs[0]]
    def flush(cur):
        cid = f"gzp_{cur[0]['record_id']}"
        for x in cur: cluster_of[x["record_id"]] = cid
    for a, b in zip(rs, rs[1:]):
        if rec_year(b) - rec_year(a) <= 25 and rec_year(b) - rec_year(cur[0]) <= 40 and (nfull >= 2 or (a.get("territory_norm") and a.get("territory_norm") == b.get("territory_norm"))):
            cur.append(b)
        else:
            flush(cur); cur = [b]
    flush(cur)

members = collections.defaultdict(list)
for r in recs:
    members[cluster_of.get(r["record_id"], f"gzp_{r['record_id']}")].append(r)
f_per = open(f"{DST}/gazette_persons.jsonl", "w")
f_cl = open(f"{DST}/gazette_cluster_links.jsonl", "w")
for cid, rs in members.items():
    kg = collections.Counter(p for x in rs for p in linked_pid.get(x["record_id"], []))
    unlinked = [x for x in rs if x["record_id"] not in linked_pid]
    if not unlinked: continue
    if kg and len({p for p in kg}) <= 2:
        # the cluster already belongs to a KG person: attach its other records to that person
        def fits(x, pid):
            sp = persons[pid]["span"]; y = rec_year(x)
            early = 20 if x.get("territory_norm") in persons[pid]["colonies"] else 5
            return not sp or sp[0] - early <= y <= sp[1] + 10
        ok = [x for x in unlinked if all(fits(x, p) for p in kg)]
        if len(ok) < len(unlinked):
            C["via_cluster_rejected_span"] += len(unlinked) - len(ok)
            rest = [x for x in unlinked if x not in ok]
            ys = [rec_year(x) for x in rest]
            f_per.write(json.dumps({"person_id": f"{cid}_b", "name": max((x["appointee"]["name"] for x in rest), key=len),
                                    "surname_key": name_key(rest[0])[0], "titles": [], "first_year": min(ys), "last_year": max(ys),
                                    "n_records": len(rest), "record_ids": [x["record_id"] for x in rest],
                                    "territories": sorted({x["territory_norm"] for x in rest if x.get("territory_norm")}),
                                    "source": "london_gazette"}, ensure_ascii=False) + "\n")
            C["new_persons"] += 1; C["new_person_records"] += len(rest)
        for x in ok:
            for p in kg:
                f_cl.write(json.dumps({"record_id": x["record_id"], "person_id": p, "status": "via_gazette_cluster",
                                       "cluster_id": cid, "via_records": [y["record_id"] for y in rs if y["record_id"] in linked_pid]},
                                      ensure_ascii=False) + "\n")
            C["via_cluster_records"] += 1
        continue
    ys = [rec_year(x) for x in unlinked]
    f_per.write(json.dumps({"person_id": cid, "name": max((x["appointee"]["name"] for x in unlinked), key=len),
                            "surname_key": name_key(unlinked[0])[0], "titles": sorted({x["appointee"]["title"] for x in unlinked if x["appointee"].get("title")}),
                            "first_year": min(ys), "last_year": max(ys), "n_records": len(unlinked),
                            "record_ids": [x["record_id"] for x in unlinked],
                            "territories": sorted({x["territory_norm"] for x in unlinked if x.get("territory_norm")}),
                            "source": "london_gazette"}, ensure_ascii=False) + "\n")
    C["new_persons"] += 1; C["new_person_records"] += len(unlinked)
    if len(unlinked) > 1: C["new_persons_multi"] += 1
for f in (f_not, f_lnk, f_att, f_fac, f_rev, f_dc, f_per, f_cl): f.close()
shutil.copy(ANCH + "/review_kg_duplicates.csv", DST + "/review_kg_duplicates.csv")

st = collections.Counter(l["status"] for l in links.values())
pre = sum(1 for r in recs if rec_year(r) < 1862)
manifest = {
    "layer": "london_gazette", "built": "2026-11-30", "records_imperial": len(recs), "records_pre_1862": pre,
    "link_status": dict(st), "links_written": C["links"],
    "attestations": C["attest"], "new_career_facts": C["new_fact"], "date_conflicts_for_review": C["date_conflict"],
    "records_attached_via_gazette_cluster": C["via_cluster_records"],
    "via_cluster_rejected_by_span": C["via_cluster_rejected_span"],
    "evaluation_clusters": {"via_cluster_same": "25/30 (2 different = 1 distinct group, 3 unsure), before span check",
                            "multi_record_gazette_persons_same": "38/40 (both errors were parser name fragments, now filtered)"},
    "new_persons": C["new_persons"], "new_person_records": C["new_person_records"], "new_persons_with_2plus_records": C["new_persons_multi"],
    "role_nodes_used": {k: list(v) for k, v in sorted(ROLE_NODE.items())},
    "method": {"parser": recs[0]["parser_version"], "linker": "link_ickg v2.1 (surname + positional forenames, "
               "canonical role keys, prior post, birth-year and career-span filters)",
               "merge_rule": "strong and strong-kgdup links only; possible links go to review"},
    "evaluation": {"parser_test_imperial_F1_v0.7_heldout": 0.68,
                   "link_test_heldout": {"strong_precision": "72/72 (parser v0.8 records); 71/71 (v0.9)", "strong_recall": 0.81, "strong_or_possible_recall": 0.94},
                   "link_dev": {"strong_precision": "82/82", "strong_recall": 0.90},
                   "parser_dev_imperial_v0.9": {"P": 0.98, "R": 0.86, "F1": 0.92}},
}
json.dump(manifest, open(f"{DST}/gazette_manifest.json", "w"), indent=1)
print(json.dumps({k: v for k, v in manifest.items() if k not in ("role_nodes_used", "method", "evaluation")}, indent=1))
