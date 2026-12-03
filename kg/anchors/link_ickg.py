"""Link Gazette colonial-appointment records to persons in the Imperial Careers KG (v2.3).

v2.3 (2026-12-03; v2.2 is frozen as link_ickg.frozen_v2.2.py): the initial "A." is a
forename, not a title (only a lower-case "a"/"à" particle is dropped); a subordinate post after "as" or "|"
("sent on special service, as acting assistant colonial secretary") is subordinate; conditional clauses ("in
the event of the absence of the Governor and Colonial Secretary") give no role keys.

v2.2 (2026-12-01, after an independent review): subordinate offices and "of/to the Governor" complements get
their own role keys; jun./sen./II suffixes are not surnames; a "KG duplicate" needs a shared career event;
name-only links are limited to 5 years before the KG span and respect the KG birth year.

KG = col_matching data/kg (Colonial Office List) and data/iol (India Office List), graph_stage3.

Candidates: same normalised surname, and forenames compatible position by position (initials must agree,
full names must agree up to OCR noise or a standard abbreviation such as Wm / Geo / Chas).

Filters:
  - birth year: age at appointment 18-85 (25+ for governors, chief justices, bishops);
  - career span: reject if the Gazette year is more than 5 years before the person's first KG year
    (career event or List edition) or more than 10 years after the last.

Evidence (roles are canonical keys from role_keys(), applied to both the Gazette office and the KG
position + role label, so 'council' no longer matches every council):
  post_here   KG event with a compatible role in the same territory; dy = year difference
  colony_near KG event in the same territory within +/-2 years
  role_any    KG event with a compatible role anywhere
  full_name   at least one full forename agrees (not just initials)

Tiers:
  strong    post_here with |dy| <= 3, or colony_near plus (full_name or role_any within 3 years)
  possible  colony_near alone, post_here further away, same territory at other dates with a full
            name, or role_any within 2 years with a full name
Several strong candidates: if they look like the same person entered twice in the KG (compatible
names, same territory), the record links to all of them and they are written to
review_kg_duplicates.csv; otherwise the record is 'strong-ambiguous'.

Outputs (in /mnt/data/gazette/kg_anchors/):
  ickg_links.jsonl          one row per imperial record: status, links, evidence
  review_date_check.csv     Gazette date vs the KG year for the same post (the Gazette is treated
                            as the authoritative date)
  review_kg_duplicates.csv  KG person pairs that one Gazette appointment links to equally well
"""
import collections, csv, difflib, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from territories import find_territories
VERSION = "v2.3"
KG = os.environ.get("GAZ_KG_DIR", os.path.expanduser("~/Documents/ceylon/col_matching/data"))
OUT = os.environ.get("GAZ_ANCHOR_DIR", "/mnt/data/gazette/kg_anchors")
TITLES = {"SIR", "HON", "HONBLE", "HONOURABLE", "THE", "RIGHT", "RT", "REV", "REVEREND", "DR", "MR", "MRS", "MISS",
          "LADY", "LORD", "CAPTAIN", "CAPT", "MAJOR", "COLONEL", "COL", "GENERAL", "GEN", "LIEUTENANT", "LIEUT", "LT",
          "ADMIRAL", "VENERABLE", "VEN", "BRIGADIER", "COMMANDER", "SURGEON", "ESQ", "ESQUIRE", "KNIGHT", "BART"}
PARTICLES = {"DE", "VAN", "VON", "DA", "DI", "LE", "LA", "DU", "DES", "DEL", "ST", "SAINT", "MAC", "MC"}
SUFFIXES = {"JUN", "JUNR", "JUNIOR", "JNR", "SEN", "SENR", "SENIOR", "SNR", "YOUNGER", "ELDER", "II", "III", "IV"}
ABBR = {"WM": "WILLIAM", "WILL": "WILLIAM", "GEO": "GEORGE", "CHAS": "CHARLES", "CHARS": "CHARLES", "THOS": "THOMAS",
        "JAS": "JAMES", "JNO": "JOHN", "ROBT": "ROBERT", "EDW": "EDWARD", "EDWD": "EDWARD", "HY": "HENRY",
        "FREDK": "FREDERICK", "FRED": "FREDERICK", "SAML": "SAMUEL", "RICHD": "RICHARD", "BENJ": "BENJAMIN",
        "ALEXR": "ALEXANDER", "ALEX": "ALEXANDER", "DANL": "DANIEL", "JOS": "JOSEPH", "MICHL": "MICHAEL",
        "NATHL": "NATHANIEL", "ST": "SAINT", "STE": "SAINT", "PHIL": "PHILIP", "STEPH": "STEPHEN", "ARCHD": "ARCHIBALD", "CHRISTR": "CHRISTOPHER"}

# Canonical role keys. Order matters: each match is blanked out before later patterns run, so
# 'lieutenant-governor' is not also read as 'governor', and 'chief justice' not as 'judge'.
ROLE_PATTERNS = [
    ("lieutenant_governor", r"lieut(?:enant)?\.?[\s-]*gov"),
    ("governor_general", r"gov(?:ernor)?\.?[\s-]*gen(?:eral|l)?\b"),
    ("high_commissioner", r"high[\s-]*com"),
    ("governor", r"captain[\s-]*general|\bgov(?:ernor|r)?\b\.?|com(?:man)?d(?:e)?r\.?[\s-]*in[\s-]*chief"),
    ("administrator", r"administ|admstd|admin\b|admr"),
    ("chief_secretary", r"colonial secretary|col(?:onial)?\.?\s*sec(?:y|retary)?\b|chief (?:of )?secretary|government secretary"),
    ("attorney_general", r"attorney[\s-]*gen|atty\.?[\s-]*gen|att\.?[\s-]*gen|(?:queen|king)'?s advocate|advocate[\s-]*gen|procureur"),
    ("solicitor_general", r"solicitor[\s-]*gen|sol\.?[\s-]*gen|crown solicitor"),
    ("chief_justice", r"chief[\s-]*justice|\bc\.\s?j\.|chief judge|president of the (?:supreme|high) court"),
    ("puisne_judge", r"puisne|judges? of (?:the |his |her |majesty's |)*(?:high|supreme) court|justice of the (?:high|supreme) court"),
    ("judge", r"\bjudge|\bjustice\b(?! of the peace)"),
    ("executive_council", r"executive council|\bex\.?\s*co\b|exec\.? council|executive and legislative"),
    ("legislative_council", r"legislative council|\bleg\.?\s*co\b|leg\.? council|legislative assembly|nominated council"),
    ("privy_council", r"privy council"),
    ("council_generic", r"\bcouncil"),
    ("treasurer", r"treasurer|receiver[\s-]*gen|accountant[\s-]*gen|financial secretary"),
    ("auditor", r"auditor"),
    ("medical", r"colonial surgeon|principal medical|medical officer|surgeon[\s-]*gen|director of medical|colonial physician"),
    ("bishop", r"\bbishop|\bconsecrated"),
    ("archdeacon", r"archdeacon"),
    ("chaplain", r"chaplain"),
    ("resident_magistrate", r"resident magistrate|stipendiary magistrate|police magistrate|chief magistrate"),
    ("resident", r"\bresident\b|political agent"),
    ("magistrate", r"magistrate"),
    ("collector_customs", r"collector of customs|customs"),
    ("surveyor_general", r"surveyor[\s-]*gen"),
    ("public_works", r"public works|colonial engineer|director of works"),
    ("postmaster", r"postmaster|post[\s-]*master"),
    ("registrar", r"registrar"),
    ("provost_marshal", r"provost[\s-]*marshal"),
    ("police", r"police|constabulary"),
    ("crown_agent", r"crown agent|agent[\s-]*general"),
    ("counsel", r"(?:king|queen|majesty)'?s counsel|\bk\.\s?c\.|\bq\.\s?c\."),
    ("commissioner", r"commissioner"),
    ("secretary", r"secretary"),
]
ROLE_RX = [(k, re.compile(p, re.I)) for k, p in ROLE_PATTERNS]
GENERIC = {"council_generic": {"executive_council", "legislative_council", "privy_council"},
           "judge": {"puisne_judge"},
           "secretary": {"chief_secretary"},
           "magistrate": {"resident_magistrate"},
           "governor": {"governor_general"}}
SENIOR = {"governor", "governor_general", "lieutenant_governor", "chief_justice", "bishop", "high_commissioner"}


# v2.2: 'Member of the Council of the Governor', 'Private Secretary to the Governor', 'Aide-de-Camp to the
# Commander-in-Chief': the complement names someone else's office, not this one
COMPLEMENT = re.compile(r"\b(?:of|to)\s+(?:the\s+|h\.?\s*e\.?\s+(?:the\s+)?|his excellency\s+(?:the\s+)?)?"
                        r"(?:viceroy|gov(?:ernor|r)?\.?|commander|high commissioner|chief justice|colonial secretary|col\.?\s*sec\.?|"
                        r"resident|administrator|lieutenant[- ]governor|lieut\.?[- ]gov\.?)(?:[- ]general|[- ]in[- ]chief)?\b'?s?", re.I)
# v2.2: subordinate posts are their own roles ('Assistant Colonial Secretary' is not colonial secretary)
_SUB_BODY = (r"\W*(?:(?:acting|actg|temporary|temp|offg|officiating)\.?\s+)?(?:\d(?:st|nd|rd|th)\s+)?"
             r"(?P<head>assistant|asst|deputy|dep|sub[- ]|under[- ]|vice[- ](?!admiral|president)|second|third|chief clerk|clerk|"
             r"private secretary|pte\.?\s*sec|priv\.?\s*sec|aide[- ]de[- ]camp|a\.?\s?d\.?\s?c\b)\.?")
SUBORDINATE = re.compile(r"^" + _SUB_BODY, re.I)
# v2.3: also after "as" or a "|" (KG position | role label): 'sent on special service to the Gold Coast, as
# acting assistant colonial secretary'. Text before it keeps its own (non-subordinate) keys.
SUBORDINATE_ANY = re.compile(r"(?:^|\|\s*|\bas\s+)" + _SUB_BODY, re.I)
# v2.3: a dormant commission names other offices only as a condition ('to administer the Government in the event
# of the absence of the Governor and Colonial Secretary'); drop the clause up to the next "|"
CONDITIONAL = re.compile(r"\b(?:in the event of|in (?:the )?(?:case of )?the absence of|during the (?:absence|illness|incapacity|leave)\b|"
                         r"pending the (?:arrival|appointment)\b|until the arrival\b)[^|]*", re.I)


def _plain_keys(s):
    keys = set()
    for k, rx in ROLE_RX:
        if rx.search(s):
            keys.add(k)
            s = rx.sub(" ", s)
    return keys


def role_keys(s):
    s = (s or "").lower().replace("’", "'")
    s = CONDITIONAL.sub(" ", s)
    s = COMPLEMENT.sub(" ", s)
    sub = SUBORDINATE_ANY.search(s)
    if not sub: return _plain_keys(s)
    keys = _plain_keys(s[:sub.start()])
    sk = _plain_keys(s[sub.end():])
    if sk: return keys | {"sub_" + k for k in sk}
    head = re.sub(r"[^a-z]+", "_", sub.group("head")).strip("_")
    return keys | {"sub_" + {"pte_sec": "private_secretary", "priv_sec": "private_secretary", "a_d_c": "aide_de_camp"}.get(head, head)}


def roles_compatible(a, b):
    if a & b: return True
    for g, specs in GENERIC.items():
        if (g in a and b & specs) or (g in b and a & specs): return True
    return False


def norm_sur(s):
    return re.sub(r"[^A-Z]", "", (s or "").upper().replace("Ü", "U").replace("É", "E"))


def deaccent(s):
    return "".join(ch for ch in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(ch))


def name_tokens(s):
    s = deaccent(s)
    return [t for t in re.split(r"[\s.\-]+", re.sub(r"[,()]", " ", s or "")) if t]


def not_title(t):
    # v2.3: an upper-case "A" is an initial; only a lower-case "a" (from "à Beckett", "a Court") is dropped
    return t.upper() not in TITLES and t != "a"


def split_gazette_name(name):
    toks = [t for t in name_tokens(name) if not_title(t)]
    while toks and toks[-1].upper() in SUFFIXES: toks.pop()
    if not toks: return None, []
    sur = toks[-1]
    i = len(toks) - 2
    while i >= 0 and toks[i].upper() in PARTICLES:
        sur = toks[i] + sur; i -= 1
    return norm_sur(sur), [t.upper() for t in toks[:i + 1]]


def fore_tokens(given):
    return [t.upper() for t in name_tokens(given) if not_title(t)]


def tok_eq(a, b):
    a, b = ABBR.get(a, a), ABBR.get(b, b)
    if a == b: return True
    return len(a) >= 4 and len(b) >= 4 and a[:2] == b[:2] and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def compatible(g, k):
    """Position-by-position forename check. Returns (ok, n_full_matches, n_positions_compared)."""
    if not g or not k:
        return True, 0, 0
    full = 0
    for a, b in zip(g, k):
        if a[0] != b[0]:
            return False, 0, 0
        if len(a) > 1 and len(b) > 1:
            if not tok_eq(a, b): return False, 0, 0
            full += 1
    return True, full, min(len(g), len(k))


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
            text = (e.get("position_raw") or "") + " | " + (e.get("role_label") or "")
            events[e["person_id"]].append({"year": e.get("year_start"), "colony": e.get("colony_label"),
                                           "seq": e.get("seq"), "text": text, "roles": role_keys(text)})
    for pid, p in persons.items():
        ys = [e["year"] for e in events[pid] if e["year"]] + list(p.get("editions") or [])
        p["span"] = (min(ys), max(ys)) if ys else None
        ev_ys = [e["year"] for e in events[pid] if e["year"]]
        # a birth year the person's own career contradicts (an event before age 15) is not used as a filter
        p["birth_ok"] = bool(p.get("birth_year")) and not (ev_ys and min(ev_ys) < p["birth_year"] + 15)
        p["colonies"] = {e["colony"] for e in events[pid] if e["colony"]}
    return persons, events, by_sur


def rec_year(rec):
    when = rec.get("dateline_date") or ""
    return int(when[:4]) if when else int(re.findall(r"\d{4}", rec.get("pub_date") or "0000")[-1])


def nearest(evs, year):
    evs = [e for e in evs if e["year"]]
    return min(evs, key=lambda e: abs(e["year"] - year)) if evs else None


def gazette_context(rec):
    """Territory (falling back to one named in the office text) and the prior post's territories and roles."""
    colony = rec.get("territory_norm")
    if not colony:
        hits = find_territories(rec.get("office") or "")
        colony = hits[0][2] if hits else None
    prior = rec["appointee"].get("prior_post") or ""
    prior_t = {h[2] for h in find_territories(prior)} if prior else set()
    return colony, prior_t, role_keys(prior)


def candidates(rec, persons, events, by_sur):
    sur, fore = split_gazette_name(rec["appointee"]["name"])
    if not sur: return []
    year = rec_year(rec)
    colony, prior_t, prior_r = gazette_context(rec)
    groles = role_keys(rec.get("office"))
    dy = lambda e: abs(e["year"] - year) if e and e["year"] else 99
    out = []
    for pid in by_sur.get(sur, []):
        p = persons[pid]
        kf = fore_tokens(p["given_names"])
        ok, nfull, npos = compatible(fore, kf)
        if not ok: continue
        if p["birth_ok"]:
            age = year - p["birth_year"]
            if not (18 <= age <= 85) or (groles & SENIOR and age < 25): continue
        if p["span"]:
            early = 20 if colony in p["colonies"] else 5
            if year < p["span"][0] - early or year > p["span"][1] + 10: continue
        evs = events[pid]
        here = [e for e in evs if colony and e["colony"] == colony]
        post_here_all = [e for e in here if groles and roles_compatible(groles, e["roles"])]
        post_here = nearest(post_here_all, year)
        colony_near = nearest([e for e in here if e["year"] and abs(e["year"] - year) <= 2], year)
        role_any = nearest([e for e in evs if groles and roles_compatible(groles, e["roles"])], year)
        # the notice's prior post, found in the KG career shortly before the appointment
        prior = nearest([e for e in evs if e["colony"] in prior_t and e["year"] and year - 12 <= e["year"] <= year + 1
                         and (not prior_r or roles_compatible(prior_r, e["roles"]))], year) if prior_t else None
        full = nfull > 0
        strong_name = nfull >= 2 or (npos >= 3 and len(fore) >= 3)
        ev = []
        if post_here: ev.append(f"same post here {post_here['year']}: {post_here['text'][:60]}")
        elif post_here_all: ev.append(f"same post here, undated: {post_here_all[0]['text'][:60]}")
        elif colony_near: ev.append(f"in {colony} {colony_near['year']}: {colony_near['text'][:60]}")
        elif here: ev.append(f"in {colony} at other dates")
        if prior: ev.append(f"prior post in KG {prior['year']}: {prior['text'][:50]}")
        if role_any and role_any is not post_here: ev.append(f"same role {role_any['year']} {role_any['colony']}")
        if full: ev.append(f"{nfull} full forename(s) agree")
        elif strong_name: ev.append(f"{npos} initials agree")
        if (post_here and dy(post_here) <= 3) or prior or (colony_near and (full or dy(role_any) <= 3)):
            tier, rank = "strong", (3 if (post_here and dy(post_here) <= 3) or prior else 2) * 10 + nfull
        elif (strong_name and (role_any or here or (post_here_all and full))
              and not (p["span"] and year < p["span"][0] - 5)
              and not (p.get("birth_year") and not (18 <= year - p["birth_year"] <= 85))):
            tier, rank = "strong_name", 15 + nfull      # promoted to strong in decide() only if unique
        elif colony_near or post_here or post_here_all or (here and full) or (full and dy(role_any) <= 2) or strong_name or here:
            tier, rank = "possible", 10 + nfull
        else:
            continue
        best = post_here or prior or colony_near or role_any
        out.append({"person_id": pid, "corpus": p["corpus"], "kg_name": f"{p['given_names']} {p['surname']}",
                    "birth_year": p.get("birth_year"), "tier": tier, "rank": rank, "evidence": ev,
                    "here_any": bool(here),
                    "kg_event_year": best["year"] if best else None, "kg_event_seq": best["seq"] if best else None,
                    "kg_event": best["text"][:90] if best else None,
                    "same_post_year": post_here["year"] if post_here else None,
                    "same_post_seq": post_here["seq"] if post_here else None,
                    "same_post_event": post_here["text"][:90] if post_here else None,
                    "undated_post_seq": post_here_all[0]["seq"] if (not post_here and post_here_all) else None,
                    "undated_post_event": post_here_all[0]["text"][:90] if (not post_here and post_here_all) else None})
    out.sort(key=lambda x: -x["rank"])
    # a strong full-name match counts as strong only if no other candidate has as good a name
    sn = [c for c in out if c["tier"] == "strong_name"]
    for c in sn:
        c["tier"] = "strong" if len(sn) == 1 and not any(o["tier"] == "strong" for o in out) else "possible"
    # a bare same-territory match counts only if it is the sole candidate
    if len(out) > 1:
        out = [c for c in out if not (c["tier"] == "possible" and c["rank"] == 10 and not c["evidence"][1:] and c["evidence"][:1] == [f"in {colony} at other dates"])] or out
    return out


def looks_like_kg_duplicate(a, b, persons, events, colony):
    pa, pb = persons[a["person_id"]], persons[b["person_id"]]
    ok, _, _ = compatible(fore_tokens(pa["given_names"]), fore_tokens(pb["given_names"]))
    if not ok: return False
    ba, bb = pa.get("birth_year"), pb.get("birth_year")
    if ba and bb and abs(ba - bb) > 2: return False
    ca = {e["colony"] for e in events[a["person_id"]]}; cb = {e["colony"] for e in events[b["person_id"]]}
    if not (colony in ca and colony in cb): return False
    # v2.2: a person entered twice has the same career: overlapping spans and at least one shared event
    # (same territory, year within 1, compatible role). Father and son, or uncle and nephew, do not.
    sa, sb = pa.get("span"), pb.get("span")
    if sa and sb and (sa[0] > sb[1] + 2 or sb[0] > sa[1] + 2): return False
    return any(x["colony"] and x["colony"] == y["colony"] and x["year"] and y["year"] and abs(x["year"] - y["year"]) <= 1
               and x["roles"] and roles_compatible(x["roles"], y["roles"])
               for x in events[a["person_id"]] for y in events[b["person_id"]])


def decide(rec, cands, persons, events):
    strong = [c for c in cands if c["tier"] == "strong"]
    if not strong:
        return ("possible" if cands else "unlinked"), cands[:3], []
    top = [c for c in strong if c["rank"] == strong[0]["rank"]]
    if len(top) == 1:
        return "strong", [top[0]] + [c for c in cands if c is not top[0]][:2], []
    if all(looks_like_kg_duplicate(top[0], c, persons, events, rec.get("territory_norm")) for c in top[1:]):
        return "strong-kgdup", top, [(top[0]["person_id"], c["person_id"]) for c in top[1:]]
    return "strong-ambiguous", top[:3], []


if __name__ == "__main__":
    persons, events, by_sur = load_kg()
    recs = [json.loads(l) for l in open(OUT + "/colonial_appointments.jsonl")]
    stats = collections.Counter(); datec = collections.Counter(); dups = collections.Counter(); dup_ex = {}
    with open(OUT + "/ickg_links.jsonl", "w") as fo, open(OUT + "/review_date_check.csv", "w", newline="") as fc:
        w = csv.writer(fc)
        w.writerow(["record_id", "gazette_date", "appointee", "office", "territory", "kg_person", "kg_name",
                    "kg_year", "kg_event", "diff_years", "status"])
        for r in recs:
            if r["subtype"] != "imperial": continue
            status, links, dup = decide(r, candidates(r, persons, events, by_sur), persons, events)
            stats[status] += 1
            for pr in dup:
                key = tuple(sorted(pr)); dups[key] += 1; dup_ex.setdefault(key, r["record_id"])
            fo.write(json.dumps({"record_id": r["record_id"], "linker_version": VERSION, "status": status, "links": links}, ensure_ascii=False) + "\n")
            if status in ("strong", "strong-kgdup") and r["dateline_date"]:
                k = links[0]
                if k["same_post_year"]:
                    d = int(r["dateline_date"][:4]) - k["same_post_year"]
                    st = "same year" if d == 0 else "within 1 year" if abs(d) == 1 else "same post, year differs"
                    row = [k["same_post_year"], k["same_post_event"], d, st]
                else:
                    st = "post not in KG (Gazette adds it)"; row = ["", "", "", st]
                datec[st] += 1
                w.writerow([r["record_id"], r["dateline_date"], r["appointee"]["name"], r["office"], r["territory_norm"],
                            k["person_id"], k["kg_name"]] + row)
    with open(OUT + "/review_kg_duplicates.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["person_a", "name_a", "person_b", "name_b", "n_gazette_records", "example_record"])
        for (a, b), n in dups.most_common():
            w.writerow([a, f"{persons[a]['given_names']} {persons[a]['surname']}", b,
                        f"{persons[b]['given_names']} {persons[b]['surname']}", n, dup_ex[(a, b)]])
    print("link status (imperial records):", dict(stats))
    print("date check:", dict(datec))
    print("KG duplicate pairs:", len(dups))
