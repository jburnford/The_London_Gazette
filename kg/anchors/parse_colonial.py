"""Colonial (and imperial) appointment parser for London Gazette notices.

parse_notice(notice_dict) -> list of appointment records (see SCHEMA.md, colonial_appointment), or [] if the
notice is not an imperial appointment notice. One record per appointee per office.
"""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from territories import find_territories
from resolve_territory import resolve as resolve_period

VERSION = "colonial-1.1"
MONTHS = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}
MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"

OFFICES_IMPERIAL = re.compile(r"Downing[\s-]*Street|Colonial[\s-]*Office|India[\s-]*Office|Dominions[\s-]*Office|Commonwealth Relations Office|Board of Control|East[\s-]*India[\s-]*House|Privy Council Office|Court at|Whitehall|Foreign[\s-]*Office|Crown Office", re.I)
DATELINE = re.compile(r"^\W*(?P<office>[A-Z][A-Za-z.'’&,\- ]{2,80}?)(?:,\s*|\s+)(?P<date>(?:\d{1,2}(?:st|nd|rd|th|d)?\s+" + MON + r",?\s*\d{4})|(?:" + MON + r"\s+\d{1,2}(?:st|nd|rd|th|d)?\.?,?\s*(?:\d{4})?))", re.M)
TRIGGER = re.compile(
    r"(?:(?:has|have|hath|having)(?:\s+(?:also|further|likewise|moreover))?\s+been\s+(?:further\s+|also\s+)?(?:graciously\s+)?pleas(?:ed|'d|’d)|is\s+(?:also\s+|further\s+)?pleas(?:ed|'d)|was\s+(?:also\s+)?pleas(?:ed|'d))"
    r"(?:,?\s*(?:by|under|through|on|upon|in)\b[^,]{0,160},)?\s*to\s+"
    r"(?P<verb>(?:name and |constitute and |nominate and )?appoint|nominate|constitute|approve(?: of)?(?: the)?(?: following)?(?: (?:re-?)?appointments?(?: of)?)?|give directions for (?:the following appointments?|the appointment of|the following|)|confirm(?: the appointment of)?|direct (?:Letters Patent|that)[^,]{0,80}?(?:appointing|constituting)?|recognise|grant(?: unto| to)?)"
    r"|approved? (?:of )?the (?:following )?appointments?(?: of)?|has (?:been )?appointed|have (?:been )?appointed"
    r"|(?:the )?following appointments? (?:has|have) been made(?: (?:to|in|on) the [A-Z][\w ]{2,40}?)?\s*:?\s*[—-]*",
    re.I)
TOBE = re.compile(r"\b(?:the Office (?:and Place )?of|to be(?:\s+ordained\s+and\s+consecrated)?|to act as|(?:is|was|has been) appointed|to(?=\s+(?:administer|superintend|exercise|perform|discharge)\b)|as)\b\s+", re.I)
PRED = re.compile(r",?\s*(?:vice|in the room of|in succession to|in (?:the )?place of)\s+(?P<pred>[^;.]+?)(?=[;.]|,\s*(?:who|resigned|deceased|promoted|retired|transferred)|$)", re.I)
HONOUR = re.compile(r"^(?:Esq(?:rs?)?\.?|Esquires?|Doctor (?:in|of) (?:Divinity|Medicine|Laws|Civil Law|Music)|(?:Master|Bachelor) of (?:Arts|Laws|Medicine|Science)|Barrister[- ]at[- ]Law|Bart\.?|Bt\.?|Knt\.?|Kt\.?|K\.?C\.?|Q\.?C\.?|[A-Z]{1,2}\.(?:[A-Z]{1,2}\.){1,5}|M\.?D\.?|LL\.?[BD]\.?|D\.?C\.?L\.?|M\.?A\.?|B\.?A\.?|F\.?R\.?S\.?|I\.?S\.?O\.?|V\.?C\.?|D\.?S\.?O\.?|R\.?N\.?|R\.?E\.?|R\.?A\.?|C\.?I\.?E\.?|E\.?D\.?|T\.?D\.?|J\.?P\.?)\s*$")
PRIOR_LEAD = re.compile(r"^(?:now|lately|late|formerly|at present|hitherto|until recently|recently|who has been|who is|the present)\b", re.I)
TITLE = re.compile(r"^(?:the\s+)?(?:[Hh](?:is|er)\s+Grace|Right\s+Hon(?:ou?rable|\.)(?:\s+the)?|Hon(?:ou?rable|\.)|Rev(?:erend|d\.|\.)|Reverend|Venerable|Very\s+Rev\.|Sir|Mr\.|Mrs\.|Miss|Dr\.|Doctor|Lord|Lady|Captain|Capt\.|Major(?:-General)?|Lieutenant(?:-General|-Colonel)?|Lt\.-?(?:Col|Gen)\.|Colonel|Col\.|General|Admiral|Vice-Admiral|Rear-Admiral|Commander|Brigadier(?:-General)?|Surgeon(?:-Major|-General)?|Signor|Señor(?:\s+Don)?|Senor(?:\s+Don)?|Señora|Senhor|Monsieur|Herr|Don|Kanwar|Rai\s+Bahadur|Khan\s+Bahadur|Sardar|Raja|Nawab)(?=[\s,]|$)\s*")
PLURAL_OFFICE = re.compile(r"^(?:\S+\s+){0,3}?(?:[A-Z][a-z]+-)?[A-Z][a-z]+(?<!s)(?<!His)(?<!Majesty)s\b")
HONOUR_ORDER = re.compile(r"Member of the (?:First|Second|Third|Fourth|Fifth) Class|Members of the (?:First|Second|Third) Class|Companions? of the|Knights? (?:Grand Cross|Commanders?)|Most Distinguished Order|Most Honourable Order|Most Exalted Order|Order of (?:the )?(?:Bath|Saint|St\.|Star|Indian Empire|British Empire)|Imperial Service Order", re.I)
DIPLOMATIC = re.compile(r"Minister Plenipotentiary|Envoy Extraordinary|Ambassador|Secretary (?:of|to) (?:the )?(?:Legation|Embassy)|Charg[ée] d'?Affaires|Minister Resident|Secretary of Embassy", re.I)
CONSULAR = re.compile(r"\bConsul|Vice-Consul|Consular|exequatur\b", re.I)
GENERIC_PLACE = r"\s*(?:\b(?:in and over|of|for|in|at|on)\b)?\s*(?:\b(?:Her|His) Majesty'?s\b)?\s*(?:\bthe\b)?\s*(?:\bsaid\b)?\s*(?:\b(?:Colony|Colonies|Island|Islands|Province|Provinces|Settlement|Settlements|Protectorate|Territory|Presidency|State|Dominion|Government)\b)?\s*(?:\b(?:of|and Protectorate of)\b)?\s*$"


# The same substitutions drive extraction and map the resulting character boundaries
# back to the original OCR notice. Only notices producing records need the offset map.
NORMALIZATION = (
    (re.compile("ſ"), "s"),
    (re.compile(r"<[^>]+>"), " "),
    (re.compile(r"\b(Esq|Esqrs|Bar|Bart|Knt|Kt|Gent|Junr|Jun)\s*;"), r"\1.,"),
    (re.compile(r"\*\*|\*|\\"), ""),
    (re.compile(r"[ \t]+"), " "),
)
LINE_BREAK = re.compile(r"\s*\n\s*")


def norm(text):
    for pattern, replacement in NORMALIZATION:
        text = pattern.sub(replacement, text)
    return text


def source_offsets(text):
    """Map boundaries in the flattened parser text to offsets in the input notice."""
    offsets = list(range(len(text) + 1))
    for pattern, replacement in (*NORMALIZATION, (LINE_BREAK, " ")):
        previous = 0
        mapped = []
        for m in pattern.finditer(text):
            mapped.extend(offsets[previous:m.start()])
            value = m.expand(replacement)
            mapped.extend([offsets[m.start()]] * len(value))
            previous = m.end()
        if previous:
            mapped.extend(offsets[previous:])
            offsets = mapped
            text = pattern.sub(replacement, text)
    return offsets


def parse_date(s, fallback_year):
    s = s.replace(",", " ")
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th|d)?\s+(" + MON + r")\s*(\d{4})?", s) or None
    if m:
        d, mon, y = int(m.group(1)), m.group(2), m.group(3)
    else:
        m = re.search(r"(" + MON + r")\s+(\d{1,2})(?:st|nd|rd|th|d)?\.?\s*(\d{4})?", s)
        if not m: return None
        mon, d, y = m.group(1), int(m.group(2)), m.group(3)
    mo = MONTHS.get(next((k for k in MONTHS if k.startswith(mon[:3].lower())), ""), None)
    y = int(y) if y else fallback_year
    if not mo or not 1 <= d <= 31: return None
    return f"{y:04d}-{mo:02d}-{d:02d}"


def split_who(who):
    """'Charles Alison, Esq., now Secretary to ... at Constantinople' -> (name, title, postnominals, prior)"""
    who = re.sub(r"^\W+|\s+$", "", who)
    paren = re.findall(r"\(([^()]{3,200})\)", who)
    who = re.sub(r"\s*\([^()]{3,200}\)", "", who)
    who = re.sub(r"\b(Esq(?:rs?)?\.?)\s+(?=[A-Z][a-z])", r"\1, ", who)
    who = re.sub(r"^(?:the following(?: gentlemen| persons)?|of|to|unto|the (?:re-?)?appointment of)\s*[:—-]*\s*", "", who, flags=re.I)
    who = re.sub(r",?\s+(jun\.?|junr\.?|sen\.?|the (?:younger|elder))(?=,|\s|$)", r" \1", who)
    parts = [p.strip() for p in re.split(r",\s*", who) if p.strip()]
    if not parts: return None
    name = parts[0]
    title = []
    while True:
        m = TITLE.match(name)
        if not m or m.end() == 0: break
        title.append(m.group(0).strip()); name = name[m.end():]
    pm_ = re.search(r"\s+(Bey|Pasha|Effendi)$", name)
    if pm_:
        title.append(pm_.group(1)); name = name[:pm_.start()]
    post, prior = [], []
    for p in parts[1:]:
        if not prior and all(HONOUR.match(tok) for tok in p.split()) and p:
            post.append(p)
        else:
            prior.append(p)
    prior_s = ", ".join(paren + prior).strip(" ,")
    return {"name": name.strip(" ,"), "title": " ".join(title) or None,
            "postnominals": ", ".join(post) or None, "prior_post": prior_s or None}


def singular_head(off):
    """'Members of the Executive Council' -> 'Member of the Executive Council'; 'Puisne Judges' -> 'Puisne Judge'."""
    def fix(w):
        if w.endswith("ies") and len(w) > 4: return w[:-3] + "y"
        if re.search(r"(?:ss|x|ch|sh)es$", w): return w[:-2]
        if w.endswith("s") and not w.endswith("ss"): return w[:-1]
        return w
    words = off.split(" ")
    for i, w in enumerate(words[:4]):
        if re.match(r"(?:[A-Z][a-z]+-)?[A-Z][a-z]+s$", w) and w not in ("His", "Majesty's"):
            words[i] = fix(w); break
    return " ".join(words)


_MASK = {";": "\ue000", ":": "\ue001", "—": "\ue002"}
_UNMASK = {v: k for k, v in _MASK.items()}


def mask_parens(t):
    out, depth = [], 0
    for ch in t:
        if ch == "(": depth += 1
        elif ch == ")": depth = max(0, depth - 1)
        out.append(_MASK.get(ch, ch) if depth else ch)
    return "".join(out)


def _paren_depths(t):
    depth = 0
    for ch in t:
        if ch == "(": depth += 1
        elif ch == ")": depth = max(0, depth - 1)
        yield ch, depth if ch != ")" else depth + 1


def unmask_parens(t):
    return "".join(_UNMASK.get(ch, ch) for ch in t)


# v1.0: a comma-separated part that is a post, a service, an order or a peerage style belongs to the
# preceding name (prior post / style), not a new appointee ("X, Indian Civil Service, to be one of the Judges")
OFFICEISH = re.compile(
    r"^(?:one of|commonly called|Knight(?:s)? (?:of|Grand|Commander)|Companion of|Member of|Principal|Chancellor|Secretary|"
    r"Under[- ]Secretary|Chief|Puisne|Attorney|Solicitor|Advocate|Director|Inspector|Superintendent|Collector|Commissioner|"
    r"Treasurer|Auditor|Registrar|Surveyor|Colonial|Assistant|Deputy|Acting|President|Clerk|Officer|Judge|Justice|"
    r"Magistrate|Resident|Agent|Consul|Postmaster|Accountant|Controller|Comptroller|Manager|Headmaster|Principal|Professor|"
    r"Bishop|Archdeacon|Dean|Chaplain|Lecturer|Barrister|Senior|Junior)\b"
    r"|\b(?:Service|Department|Office|Court|Council|Exchequer|Order of|Majesty's|Secretaries|Branch|Survey|Police|Works|"
    r"Treasury|Customs|Revenue|Railways?|Medical|Education|Agriculture|Observatory)\b")
PEERAGE_STYLE = re.compile(r"^(?:Baron|Viscount|Earl|Marquess|Marquis|Duke|Countess|Baroness)\s+(?:of\s+)?[A-Z][\w'-]+$")


def split_names(who):
    """'A, B, and C' -> [A, B, C] (only used when the office is plural)."""
    # v0.9: commas and 'and' inside a parenthetical prior post do not separate names
    who = mask_parens(who).replace("\ue003", "")
    who = "".join("\ue003" if ch == "," and d else ch for ch, d in _paren_depths(who))
    who = re.sub(r",?\s+and\s+(?![^(]*\))", ", ", who)
    out, cur = [], []
    pieces = []
    for p in [unmask_parens(p.strip()).replace("\ue003", ",") for p in who.split(",") if p.strip()]:
        mp = re.match(r"^(\([^()]*\))\s*(\S.*)$", p)
        pieces += [mp.group(1), mp.group(2)] if mp else [p]
    for p in pieces:
        if not cur and HONOUR.match(p):
            continue
        if cur and (HONOUR.match(p) or PRIOR_LEAD.match(p) or p.startswith("(") or HONOUR.match(re.sub(r"\s*\(.*$", "", p))
                    or OFFICEISH.search(p) or PEERAGE_STYLE.match(p)):
            cur.append(p); continue
        if cur: out.append(", ".join(cur))
        cur = [p]
    if cur: out.append(", ".join(cur))
    return out


TAIL = re.compile(r"\s+(?:in and over|of|for|in|at|to|on)\s+(?:the\s+|Her Majesty's\s+|His Majesty's\s+|Her Majesty’s\s+|His Majesty’s\s+)?(?:said\s+)?(?:provinces?|colon(?:y|ies)|islands?|settlements?|forts?|see|diocese|dependencies|protectorate|territory|presidency|government|state|dominion)\b.*$", re.I)
CLAUSE = re.compile(r",?\s+(?:to be established|under the Treaty|subject to|to reside|with jurisdiction|during (?:the|his)|until further|in the absence of|pending)\b.*$", re.I)
MILITARY = re.compile(r"^(?:Colonel|Lieutenant-Colonel|Major(?![- ]General and Governor)|Captain(?![- ]General)|Lieutenant(?![- ]Governor)|Ensign|Cornet|Brigadier|Surgeon's[- ]Mate|Quarter[- ]?Master|Adjutant|Paymaster)\b|Regiment|Rifles|Battalion|Corps\b|Brigade|General Staff", re.I)


def clean_office(o):
    if not o: return o
    o = CLAUSE.sub("", o)
    for _ in range(2):
        o = TAIL.sub("", o)
        o = re.sub(r"\s+(?:of|for|in|and|the|Upper|Lower|Islands?|Forts?)\s*$", "", o).strip(" ,.")
    o = re.sub(r"^(?:an?|the)\s+", "", o)
    return o.strip(" ,.;")


PEER_BEFORE = re.compile(r"(?:Earl|Viscount|Baron|Lord|Duke|Marquis|Marquess|Countess|Baroness|Bishop)\s+(?:of\s+)?$")


def terr_hits(text):
    """find_territories, minus places that are part of a peerage or see title ('Earl of St. Vincent')."""
    return [h for h in find_territories(text) if not PEER_BEFORE.search(text[max(0, h[0] - 25):h[0]])]


def office_territory(seg):
    seg = re.sub(r"Fort William,? in North Britain|in (?:North Britain|Scotland)\b.*$", " ", seg)
    """'Unofficial Member of the Legislative Council of the Straits Settlements' ->
       (office, territory_printed, label, qid)"""
    hits = terr_hits(seg)
    if not hits:
        return clean_office(seg.strip(" ,.")), None, None, None, []
    # v1.0: the first territory named is the post's own; later ones are containing or associated places
    # ('Governor of the State of New South Wales ... in the Commonwealth of Australia')
    s, e, label, qid, printed = hits[0]
    first = hits[0][0]
    office = seg[:first]
    for _ in range(3):
        office = re.sub(GENERIC_PLACE, "", office.rstrip(" ,")).strip(" ,.")
    # keep a territory-internal office tail like 'Colonial Secretary of Jamaica' -> 'Colonial Secretary'
    tail = seg[hits[-1][1]:].strip(" ,.")
    tail = re.sub(r"^(?:with (?:its|their) Dependencies|and (?:its|their) Dependencies)\b.*$", "", tail, flags=re.I).strip(" ,.")
    if tail and not re.match(r"^(?:and|with|in|on|from|during|until|for|vice|in the room)\b", tail, re.I) and len(tail) < 80:
        office = (office + " " + tail).strip()
    return clean_office(office) or None, printed, label, qid, [(h[2], h[3]) for h in hits]


def _pub_iso(d):
    """'22 May 1897' -> '1897-05-22'"""
    m = re.match(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", d or "")
    if not m: return None
    mo = MONTHS.get(m.group(2).lower())
    return f"{int(m.group(3)):04d}-{mo:02d}-{int(m.group(1)):02d}" if mo else None


def _dateline_of(line, year):
    mc = re.match(r"^\W*(?:AT|At) the Court (?:at|of) (?P<o>[^,]{3,60}),\s*(?:the\s+)?(?P<d>\d{1,2}(?:st|nd|rd|th|d)?\s+(?:day\s+)?(?:of\s+)?" + MON + r",?\s*\d{4})", line)
    if mc:
        return "Court at " + mc.group("o"), parse_date(re.sub(r"\b(?:day\s+)?of\s+", "", mc.group("d")), year)
    m = DATELINE.match(line)
    if m and (OFFICES_IMPERIAL.search(m.group("office")) or re.search(r"Office|Street|House|Hall|Palace|Court|Whitehall|Treasury|Admiralty|Chambers|James's", m.group("office"))):
        return m.group("office").strip(" ,"), parse_date(m.group("date"), year)
    return None


def find_dateline(t, year):
    ls = [l.strip(" *\t") for l in t.splitlines()[:10] if l.strip(" *\t")]
    cands = []
    for i, l in enumerate(ls[:6]):
        cands.append(l)
        if i + 1 < len(ls): cands.append(l.rstrip(" ,.") + ", " + ls[i + 1])   # office and date on separate lines
    for line in cands:
        d = _dateline_of(line, year)
        if d: return d
    m = OFFICES_IMPERIAL.search(t[:300])
    return (m.group(0) if m else None), None


def all_datelines(raw, flat, year):
    """v1.0: every dated office dateline in the notice, as (position in flat, office, iso date), so each
    appointment takes the nearest dateline above it rather than the notice's first."""
    out, pos = [], 0
    for line in raw.splitlines():
        l = line.strip(" *\t")
        if not l or len(l) > 120: continue
        d = _dateline_of(l, year)
        if d and d[1]:
            p = flat.find(l, pos)
            if p >= 0:
                out.append((p, d[0], d[1])); pos = p + len(l)
    return out


# v1.0: a second office in the same phrase ('Governor of Natal, and High Commissioner for South Eastern
# Africa'; 'a Member of the Executive Council and an Official Member of the Legislative Council of ...')
_HEAD = (r"(?:(?:Official|Unofficial|Nominated|Elected|Additional|Extraordinary|Temporary)\s+)?(?:High Commissioner|Commissioner|"
         r"Member|Puisne Judge|Judge|Chief Justice|Consul|Agent|Superintendent|Inspector|Director|Secretary|Colonial Secretary|"
         r"Treasurer|Registrar|Resident|President|Attorney|Solicitor|Governor|Lieutenant-Governor|Administrator)\b")
SECOND_OFFICE = re.compile(r"\s+and\s+(?:also\s+)?(?:to\s+be\s+)?(?:an?|the)\s+(?=" + _HEAD + r")"
                           r"|,\s+and\s+(?:also\s+)?(?:to\s+be\s+)?(?:an?\s+|the\s+)?(?=" + _HEAD + r")")


def split_offices(seg):
    parts = [p.strip(" ,") for p in SECOND_OFFICE.split(seg) if p and p.strip(" ,")]
    return parts if len(parts) > 1 and all(re.match(r"[A-Za-z]", p) and len(p) > 6 for p in parts) else [seg]


# v0.9: clause fragments read as offices, purely domestic posts, and sentence openers read as names
JUNK_OFFICE = re.compile(r"^(?:aforesaid|to them may|may be there|taken by|appointed factory doctor)"
                         r"|deputy lieutenant of the county|lord high admiral|receipt of (?:his|her) majesty's (?:excise|customs|stamps|taxes)"
                         r"|chaplains? in ordinary|aide-de-camp general|^a\.?d\.?c\.?$|^major$|^tempy\.?$|factor(?:y|ies) acts?|inspector of (?:mines|factor)|workshops? act|mines regulation|^(?:held|holden|follows|stated|placed on|purchased|expedient|it is hereby|combatant)\b|next-of-kin", re.I)
JUNK_NAME = re.compile(r"^(?:And|It|That|Which|Whereas|His Majesty|Her Majesty|The Lords?|Lords|Knights?|Companions?|Order|Members?|Judges?|Honorary)\b"
                       r"|^(?:In the mean|Bart\.?\s|Under\b|the Roll Court|Granted\b|Imperial Service Cadets?|Rules of|Her Privy|Secretary\s)|\bAct\b|Department$|retires from|^(?:[A-Z]{2,}[\s.]+){2,}|\b(?:pleased|ordered|Commissioners of|Governor in Chief|Provinces?|Order of)\b|[()]")


IMPERIAL_OFFICE = re.compile(r"Downing|Colonial|India|Dominions|Commonwealth|Board of Control|East[\s-]*India", re.I)
COLONIAL_POST = re.compile(r"Council|Governor|Colonial|Executive|Legislative|Chief Justice|Puisne|Attorney|Solicitor-General|Treasurer|Administrator|Resident|Secretary|Commissioner|Auditor|Bishop|Chaplain")
# a place named in the item that the gazetteer does not know: never borrow another item's territory then
UNKNOWN_PLACE = re.compile(r"\b(?:Island|Islands|Colony|Province|Settlement|Presidency|Protectorate|State|Territory|Dominion|Government) of (?:the )?[A-Z]"
                           r"|\b(?:at|in) (?!the\b|His\b|Her\b|Council\b|Chief\b|Ordinary\b|Extraordinary\b)[A-Z][a-z]{3,}")
ABBR_STOP = r"(?<!\bSt)(?<!\bSte)(?<!\bMt)(?<!\bFt)(?<!\bNo)(?<!\b[A-Z])"
ITEM_SEP = re.compile(r";\s*(?:and\s+)?|\s+—\s+|:\s*[—-]?\s*(?=[A-Z])|(?<=\d{4})\.\s+(?=[A-Z])")
AND_NEXT = re.compile(r",\s+and\s+(?=(?:the\s+)?(?:[A-Z][a-z.'’]+\s+){1,5}[A-Z][a-z'’\-]+(?:,?\s+(?:Esq|Esquire)\.?,?)?\s+to\s+be\b)")


def split_items(body):
    """Items separated by ';', dashes or colons; ', and B to be Y' starts a new item only when the text
    before it already has its own 'to be' (v1.0: '..., William Dundas, Esquire, and George Canning,
    Esquire, to be Commissioners' is one item)."""
    out = []
    for piece in ITEM_SEP.split(mask_parens(body)):
        sub = AND_NEXT.split(piece)
        acc = ""
        for k, x in enumerate(sub):
            acc = acc + (", and " if acc else "") + x
            if TOBE.search(acc) and (k == len(sub) - 1 or TOBE.search(x)):
                out.append(acc); acc = ""
        if acc: out.append(acc)
    return [unmask_parens(it) for it in out if TOBE.search(it)]


def parse_notice(n):
    raw = norm(n["text"])
    year = n.get("year") or int(str(n.get("date", "0000"))[-4:])
    office, ddate = find_dateline(raw, year)
    flat = LINE_BREAK.sub(" ", raw)
    dls = all_datelines(raw, flat, year)
    imperial_notice = bool(office and IMPERIAL_OFFICE.search(office))
    _nt = terr_hits(flat[:1500])
    notice_terr = _nt if len({h[2] for h in _nt}) == 1 else []
    recs = []
    for tm in TRIGGER.finditer(flat):
        # v1.0: the nearest dateline above this trigger (else the notice's first)
        above = [d for d in dls if d[0] <= tm.start()]
        t_office, t_date = (above[-1][1], above[-1][2]) if above else (office, ddate)
        # body: from trigger to the next trigger or end of sentence block
        nxt = TRIGGER.search(flat, tm.end())
        body = flat[tm.end(): nxt.start() if nxt else len(flat)]
        body = re.split(r"(?<=[a-z0-9)])\.\s+(?=(?:The|His|Her|Whitehall|Downing|Colonial|India|Foreign|At the|By|Notice)\b)", body)[0]
        body_end = tm.end() + len(body)
        item_cursor = tm.end()
        body = re.sub(r"\b(viz|namely)\.?\s*[:,;.]*\s*[—-]*\s*", r"\1. ", body)
        verb = (tm.group("verb") or tm.group(0)).lower()
        kind = "approve" if "approve" in verb else "confirm" if "confirm" in verb else "recognise_title" if "recognis" in verb else "appoint"
        # v1.0: 'direct letters patent ..., appointing X, Her Majesty's Commissioner for ...' (apposition, no 'to be')
        mlp = re.match(r"\s*(?:to be (?:passed|issued|prepared|made out)\b[^.]{0,160}?,?\s*)?(?:appointing|constituting)\s+(?P<rest>.*)$", body)
        if mlp and not TOBE.search(mlp.group("rest").split(". ")[0]):
            body = re.sub(r"^((?:the\s+)?(?:Right\s+)?(?:Hon\w*\.?\s+)?[^,]+?(?:,\s*(?:Esq\.?|Bart\.?|Knt\.?))?),\s*", r"\1 to be ", mlp.group("rest"), 1)
        elif mlp:
            body = mlp.group("rest")
        items = split_items(body)
        # 'the under-mentioned gentlemen to be Members of ..., viz.: A, Esq. B, Esq. and C' -> one item per listed name
        listed = []
        for it in items:
            mm = re.match(r"\s*(?:the\s+)?(?:under-?mentioned|following)(?:\s+(?:gentlemen|persons|officers|ladies))?\s+(?:to be|as)\s+(?P<off>.+?),?\s*(?:viz\.?|namely)\s*[,:;.—-]*\s*(?P<names>.+)$", it, re.I)
            if mm:
                names = [x.strip(" ,.") for x in re.split(r"(?<=Esq\.)\s+|(?<=Esq)\s+|,\s+and\s+|\s+and\s+(?=[A-Z])|(?<=[a-z])\.\s+(?=(?:Dr|Mr|Sir|Captain|Major|Colonel|Lieutenant|[A-Z][a-z]+)\b)", mm.group("names")) if x.strip(" ,.")]
                off1 = singular_head(re.sub(r"^(?:an?|the)\s+", "", mm.group("off")))
                listed += [f"{nm} to be {off1}" for nm in names if re.match(r"(?:Dr\.|Mr\.|Sir|[A-Z])", nm)]
            else:
                listed.append(it)
        items = listed
        # shared tail: 'A to be Commissioner, B to be Arbitrator, ... to the Mixed Commission at the Cape' -> later territory flows back
        tail_terr = None
        if len(items) > 1:
            th = terr_hits(items[-1])
            tail_terr = (th[0][4], th[0][2], th[0][3]) if th else None
        for it in items:
            # List expansion and letters-patent wording can synthesize an item. In
            # that case cite the original clause containing the heading and names.
            item_text = it.strip()
            pos = flat.find(item_text, item_cursor, body_end)
            span = (tm.start(), body_end)
            if pos >= 0:
                item_cursor = pos + len(item_text)
                span = (pos, item_cursor)
            m = TOBE.search(it)
            who, rest = it[:m.start()], it[m.end():]
            if "act as" in m.group(0).lower() or re.match(r"Acting\b", rest):
                kind_i = "acting"
            elif re.search(r"provisional", it, re.I):
                kind_i = "provisional"
            else:
                kind_i = kind
            pm = PRED.search(rest)
            pred = pm.group("pred").strip(" ,") if pm else None
            seg = rest[:pm.start()] if pm else rest
            seg = re.split(ABBR_STOP + r"[.;]\s|\.$|,\s*(?:with effect|from the|to date|dated|such appointment|the appointment|on the|during)", seg)[0]
            eff = re.search(r"with effect from (?:the )?([^.;,]+)", rest, re.I)
            parts = [list(office_territory(sg)) + [sg] for sg in split_offices(seg)]
            # a split-off first office without its own territory shares the next one's
            # ('a Member of the Executive Council and an Official Member of the Legislative Council of Seychelles')
            for k in range(len(parts) - 1):
                if not parts[k][2] and parts[k + 1][2]:
                    parts[k][1:4] = parts[k + 1][1:4]
            for off, tprinted, tlabel, tqid, tall, sg in parts:
                if off and CONSULAR.search(off):
                    cm = re.search(r"\s+(?:at|in|for the (?:Port|port|District|district) of|to reside at|with residence at)\s+(?P<pl>[A-Z].*)$", off)
                    if cm:
                        tprinted = tprinted or cm.group("pl").strip(" ,."); off = off[:cm.start()].strip(" ,")
                    off = re.sub(r"\b(Vice-Consul|Consul-General|Consul)s\b", r"\1", off)
                # v1.0: borrow a territory from elsewhere only in an imperial-office notice, for a colonial post,
                # when the item names no place of its own, and never for diplomatic posts
                may_borrow = (not tlabel and off and not DIPLOMATIC.search(off) and not UNKNOWN_PLACE.search(sg) and len(parts) == 1)
                if may_borrow and tail_terr:          # shared tail of the same list: any issuing office
                    tprinted, tlabel, tqid = tail_terr
                elif may_borrow and notice_terr and imperial_notice and COLONIAL_POST.search(off):
                    tprinted, tlabel, tqid = notice_terr[0][4], notice_terr[0][2], notice_terr[0][3]
                if not off or len(off) > 200 or MILITARY.search(off):
                    continue
                names = split_names(who) if PLURAL_OFFICE.search(off or "") else [who]
                valid = [w for w in names if (lambda p: p and re.match(r"[A-Z]", p["name"]) and len(p["name"].split()) >= 2)(split_who(w))]
                if len(valid) > 1:
                    names = valid
                    if not re.match(r"one of", off, re.I):
                        off = singular_head(off)
                for w in names:
                    p = split_who(w)
                    if p:
                        p["name"] = re.sub(r"^(?:(?:[A-Z]\.){2,5}\s+)+", "", p["name"]).strip()
                    if (not p or not re.match(r"[A-Z]", p["name"]) or not re.search(r"[A-Z][a-z]", p["name"]) or len(p["name"]) > 90
                            or len(p["name"].split()) < 2 and not p["title"] and not re.search(r"\b(?:Earl|Lord|Duke|Viscount|Marquis|Marquess|Baron) of\b", p["name"])
                            or re.match(r"(?:in succession|vice|the|said|following|such|whose|which|that)\b", p["name"], re.I)
                            or OFFICEISH.match(p["name"])):
                        continue
                    recs.append({
                        "anchor_type": "colonial_appointment",
                        "subtype": "honour_order" if HONOUR_ORDER.search(off) else "diplomatic" if DIPLOMATIC.search(off) else "foreign_consular" if CONSULAR.search(off) else "imperial",
                        "notice_id": n.get("id"), "issue": n.get("issue"), "pub_date": n.get("date"),
                        "issuing_office": t_office, "dateline_date": t_date,
                        "appointee": p, "office": off, "territory": tprinted,
                        "territory_norm": tlabel, "territory_qid": tqid,
                        "territories_all": [t[0] for t in tall] if len(tall) > 1 else None,
                        "appointment_kind": kind_i, "predecessor": pred,
                        "effective_date": eff.group(1).strip() if eff else None,
                        "_evidence_span": span, "parser_version": VERSION,
                    })
    if not recs and year < 1870:
        cursor = 0
        for it in re.split(r"(?<=[a-z.)])\.\s+(?=[A-Z])|;\s+(?=[A-Z])", flat):
            start = flat.index(it, cursor)
            cursor = start + len(it)
            span = (start, cursor)
            m = re.search(r"(?P<who>(?:[Tt]he )?(?:Right )?(?:Hon(?:ourable|\.)? )?(?:(?:Earl|Lord|Duke|Viscount|Marquis|Marquess|Baron) of [A-Z][a-z]+|(?:Sir |Col+\.? |Colonel |Captain |Capt\. |Major |Dr\. |Lieutenant[- ]General |Major[- ]General |Brigadier[- ]General )?[A-Z][a-z]+(?: [A-Z][a-z.]+){1,4}),?(?: Esq\.?,?| Bart\.?,?| Knt\.?,?)?)\s+(?:to be|(?:is|was) appointed)\s+(?P<rest>[^.;]{5,220})", it)
            if not m: continue
            off, tprinted, tlabel, tqid, tall = office_territory(m.group("rest"))
            if not tlabel or not off or len(off) > 160 or MILITARY.search(off) or re.search(r"Regiment|Battalion|half-pay|Purchase", m.group("rest")): continue
            p = split_who(m.group("who"))
            if not p or len(p["name"].split()) < 2: continue
            recs.append({"anchor_type": "colonial_appointment", "subtype": "imperial", "notice_id": n.get("id"), "issue": n.get("issue"),
                         "pub_date": n.get("date"), "issuing_office": office, "dateline_date": ddate, "appointee": p, "office": off,
                         "territory": tprinted, "territory_norm": tlabel, "territory_qid": tqid,
                         "territories_all": [t[0] for t in tall] if len(tall) > 1 else None, "appointment_kind": "appoint",
                         "predecessor": None, "effective_date": None, "_evidence_span": span, "parser_version": VERSION,
                         "implicit": True})
    # keep only imperial-context notices: a territory, an imperial issuing office, or a consular post
    if not recs:
        return []
    # v1.0: judged on each record's own issuing office (nearest dateline), not the notice's first
    imp = lambda r: bool(r["issuing_office"] and IMPERIAL_OFFICE.search(r["issuing_office"]))
    out = [r for r in recs if r["territory_norm"] or r["subtype"] == "foreign_consular" or imp(r)]
    for k, r in enumerate(out):
        r["record_id"] = f"{n.get('id')}#{k}"
        when = r["dateline_date"] or (_pub_iso(n.get("date")) if n.get("date") else None)
        # US state names in consular postings survive the lexical gazetteer.
        # The printed place is still evidence after the colonial period ends.
        if (r["territory_norm"] == "Georgia (colony)" and r["subtype"] == "foreign_consular"
                and year > 1783 and re.search(r"\bstates? of Georgia\b", flat[slice(*r["_evidence_span"])], re.I)):
            r["territory_norm"] = r["territory_qid"] = r["territory_period"] = None
            labels = [t for t in (r["territories_all"] or []) if t != "Georgia (colony)"]
            r["territories_all"] = labels or None
        else:
            r["territory_period"] = resolve_period(r["territory"], r["territory_norm"], r["territory_qid"], when)
    # Filter after numbering so record IDs stay stable.
    out = [r for r in out if not (JUNK_OFFICE.search(r["office"] or "") or JUNK_NAME.search(r["appointee"]["name"] or ""))]
    if out:
        offsets = source_offsets(n["text"])
        for r in out:
            start, end = r.pop("_evidence_span")
            r["evidence_start"], r["evidence_end"] = offsets[start], offsets[end]
            r["evidence"] = n["text"][offsets[start]:offsets[end]]
    return out


if __name__ == "__main__":
    import json
    for l in sys.stdin:
        for r in parse_notice(json.loads(l)):
            print(json.dumps(r, ensure_ascii=False))
