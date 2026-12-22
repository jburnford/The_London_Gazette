"""Companies read from the Gazette's company notices (winding-up, liquidators, meetings), to 1925.

The notices come from the kg_notices split (type company_winding_up), whose offsets index the ocr_11 issue text.
Each notice is given the company it names: in its own "In the Matter of ..." clause or caption, or else, when it
speaks only of "the above named Company", in the caption printed just before it. Notices that name the same
company (the same name, folded) within a few years of each other are one company.

    python3 -m reading.companies --kg /mnt/data/gazette/kg_notices --ocr ocr_11_full --out build/companies
"""
import argparse
import collections
import csv
import gzip
import json
import re
import sys
from pathlib import Path

from .sites import LAST_YEAR, load_manifest

FIRST_DECADE = 1840          # the Joint Stock Companies Winding-up Act is of 1848
GAP_YEARS = 8                # a name not seen for longer than this is taken to be another company
EXCERPT = 900                # characters of each notice kept for its company's page

_STRIP = re.compile(r"[*_#]+|<[^>]+>")
_RUNNING_HEAD = re.compile(r"\d*\s*THE LONDON GAZETTE,?\s+[A-Z]+\.?\s+\d{1,2},?\s+\d{4}\.?")
_TAIL = (r"(?:Limited|LIMITED|Ltd\.?|LTD\.?|Company|COMPANY|Co\.|CO\.|Corporation|CORPORATION|Society|SOCIETY|"
         r"Association|ASSOCIATION|Bank|BANK|Syndicate|SYNDICATE|Trust|TRUST|Club|CLUB)")
_CAP = r"[A-Z0-9“”\"'‘’(&][^\s,;]*"
_LOW = r"(?:and|of|the|de|la|le|du|des|del|in|on|for|upon|y|&|-)"
_NAME = (r"(?P<n>(?:(?:" + _CAP + r"|" + _LOW + r")[ ,]+){0,16}?" + _TAIL +
         r"(?:,? (?:\([^()]{1,40}\) )?(?:Limited|LIMITED|Ltd\.?|LTD\.?))?)(?=[\s.,;:)]|$)")
# "National Bank" + " of Wales Limited": a name runs on through "of", "and" or "for" to a later ending
_EXTEND = re.compile(r"(?:,? (?:of|in|for|and|&) (?:(?:" + _CAP + r"|" + _LOW + r")[ ,]+){0,5}?" + _TAIL +
                     r"(?:,? (?:\([^()]{1,40}\) )?(?:Limited|LIMITED|Ltd\.?|LTD\.?))?)(?=[\s.,;:)]|$)")
_ACTS = r"(?i:(?:Joint[- ]Stock\s+)?Compan(?:y|ies)\b[^.;]{0,80}?Acts?\b[^.;]{0,40}?)"
# where a company's name is printed, most trusted first; only the anchors are case-blind, the name is not
_ANCHORS = [
    ("acts", re.compile(_ACTS + r"(?i:(?:,|;)?\s*and\s+(?:(?:in\s+)?the\s+Matter\s+)?of\s+(?:the\s+)?)" + _NAME)),
    ("matter", re.compile(r"(?i:in\s+the\s+Matter\s+of\s+"
                          r"(?!the\s+(?:Joint[- ]Stock\s+)?Compan(?:y|ies)\b[^.]{0,80}Act)(?:the\s+)?)" + _NAME)),
    ("head", re.compile(r"^(?i:(?:(?:The\s+)?Companies\b[^.]{0,60}?Acts?\b[^.]{0,40}\.\s*)?(?:Re:?\s+)?(?:the\s+)?)"
                        + _NAME)),
    ("inline", re.compile(r"\b(?i:(?:creditors|Members|Shareholders|Partners|Proprietors|contributories|Meetings?|"
                          r"Liquidators?|Directors)"
                          r"\s+of\s+(?:the\s+)?)" + _NAME)),
]
_ROLE_PREFIX = re.compile(r"^(?:(?:creditors|Members|Shareholders|Partners|Proprietors|contributories|Liquidators?|"
                          r"Directors)\s+of\s+"
                          r"(?:the\s+)?)+", re.I)
_BAD_START = re.compile(r"^[\"“']?(?:above|said|undersigned|Company|Limited|Liquidator|NOTICE|Notice|Pursuant|PURSUANT|"
                        r"Board|In|AT|At|THAT|That|Name)\b")
_BAD_WORD = re.compile(r"\b(?:Solicitors?|Liquidators?|Accountants?|Attorneys?|Secretary|Registrar|Receiver|Official|"
                       r"Clerk|Court|hereby|Name of)\b")
# a signature ("DYSON and CO., 2, Laurence Pountney-hill, Solicitors"): the firm that signs is not the company
_SIGNER_AFTER = re.compile(r"^[^.]{0,250}?\b(?:Solicitors?|Agents?|Accountants?|Auditors?|Liquidators?|Secretary)\b")
# words that alone are no company's name
_GENERIC = {"the", "and", "of", "company", "companies", "limited", "bank", "banking", "society", "association",
            "syndicate", "trust", "club", "corporation", "new", "general", "national", "commercial", "co"}
_ABOVE = re.compile(r"above[- ]?named\s+Company|abovenamed\s+Company|said\s+Company", re.I)
BOARD_LIST = re.compile(r"notices to the above effect have been received", re.I)
PARLIAMENT = re.compile(r"^\W*In Parliament\b")      # a private bill's notice, not a company's winding-up

# what a notice is about, by rule; the first that matches
KINDS = [
    ("Petition", re.compile(r"petition for the winding[- ]up|petition .{0,80}wound up", re.I)),
    ("Release of liquidator", re.compile(r"release of (?:the )?liquidator|been released", re.I)),
    ("Dividend", re.compile(r"\bdividend\b", re.I)),
    ("Final meeting", re.compile(r"(?:section 142|section 195|general meeting of the members).{0,250}"
                                 r"(?:account|winding[- ]up has been conducted|disposed of)", re.I | re.S)),
    ("Resolution to wind up", re.compile(r"(?:special|extraordinary) resolution|wound up voluntarily", re.I)),
    ("Winding-up order", re.compile(r"order .{0,120}(?:be wound up|winding[- ]up of)|winding[- ]up order", re.I)),
    ("Creditors’ claims", re.compile(r"creditors .{0,120}(?:required|send|come in and prove)", re.I | re.S)),
    ("Creditors’ meeting", re.compile(r"meeting of (?:the )?creditors|creditors.{0,40}meeting", re.I)),
    ("Liquidator appointed", re.compile(r"appointed .{0,80}liquidator|liquidator .{0,40}appointed", re.I)),
    ("Meeting", re.compile(r"\bmeeting\b", re.I)),
]


def plain(text):
    """The notice text without Markdown emphasis, tags, running heads or broken capitals ("COM- PANY")."""
    t = _STRIP.sub("", text)
    t = _RUNNING_HEAD.sub("\n\n", t)
    t = re.sub(r"([A-Z])- ([A-Z])", r"\1\2", t)
    return re.sub(r"[ \t]+", " ", t)


def _clean(name):
    name = " ".join(name.split()).strip(" ,.;:")
    name = _ROLE_PREFIX.sub("", name)
    return re.sub(r"^(?:the|The|THE)\s+", "", name)


def _ok(name):
    if len(name) < 3 or _BAD_START.match(name) or _BAD_WORD.search(name):
        return False
    if not set(re.findall(r"[a-z]+", name.lower())) - _GENERIC:
        return False
    return not re.fullmatch(r"(?i)(?:the\s+)?(?:company|limited|co|ltd)\.?", name)


def find_name(text, kinds=("acts", "matter", "head", "inline")):
    """(name, how, start) for the first company named in text, or (None, None, None)."""
    t = plain(text)
    for kind, rx in _ANCHORS:
        if kind not in kinds:
            continue
        m = rx.match(t.strip()[:300]) if kind == "head" else rx.search(t[:700])
        if m:
            src = t.strip() if kind == "head" else t
            end = m.end("n")
            for _ in range(3):
                x = _EXTEND.match(src, end)
                if not x:
                    break
                end = x.end()
            name = _clean(src[m.start("n"):end])
            after = src[end:]
            if re.search(r"(?i)(?:and|&)\s+Co\.?$", name) and _SIGNER_AFTER.match(after):
                continue
            if _ok(name):
                return name, kind, (m.start("n") if kind != "head" else 0)
    return None, None, None


def name_for(notice_text, before):
    """The company a notice names, and how it was read: from the notice, or the caption printed before it."""
    name, how, start = find_name(notice_text)
    above = _ABOVE.search(plain(notice_text)[:700])
    if name and not (above and above.start() < start):
        return name, how
    paras = [p for p in plain(before).split("\n\n") if p.strip()][-2:]
    for p in reversed(paras):
        p = re.split(r"(?<=\.)(?=[A-Z“\"])", p.strip())[-1]      # "... Act, 1908.COOKE BROS. Limited"
        kinds = ("acts", "matter", "head") if len(p) < 250 else ("acts", "matter")
        bname, bhow, _ = find_name(p, kinds)
        if bname:
            return bname, "before-" + bhow
    return None, None


_NEXT_LEAD = re.compile(r"^(?:In the (?:Matter|High Court|County Court)|The Companies Acts?|Re:? )", re.I)


def excerpt(text):
    """The notice for its company's page: without the next notice's heading, which the split often leaves at its end."""
    paras = [p.strip() for p in plain(text).split("\n\n") if p.strip()]
    for _ in range(3):
        if len(paras) < 2:
            break
        last = paras[-1]
        if len(last) < 300 and (_NEXT_LEAD.match(last) or find_name(last, ("head",))[0]) and \
                not re.search(r"NOTICE|hereby|Liquidator", last):
            paras.pop()
        else:
            break
    return " ".join(" ".join(paras).split())[:EXCERPT]


def kind_of(text):
    t = plain(text)[:1500]
    for label, rx in KINDS:
        if rx.search(t):
            return label
    return "Notice"


def name_key(name):
    """Fold a printed name so that its variant printings meet: case, '&', 'Ltd', 'Co.', a trailing 'Limited'."""
    k = name.lower()
    k = re.sub(r"\(in (?:voluntary )?liquidation\.?\)", " ", k)
    k = k.replace("&", " and ")
    k = re.sub(r"\bltd\b\.?", "limited", k)
    k = re.sub(r"\bco\b\.?", "company", k)
    k = re.sub(r"[^a-z0-9 ]+", " ", k)
    k = " ".join(k.split())
    k = re.sub(r"^the ", "", k)
    return re.sub(r" limited$", "", k)


def display_case(name):
    """Capitals as printed in later notices ('HOLMES AND JORDAN COMPANY Limited') read in title case."""
    core = re.sub(r"\s*(?:Limited|Ltd\.?)$", "", name)
    if core.upper() != core:
        return name
    t = core.title()
    t = re.sub(r"\b(And|Of|The|De|La|In|On|For)\b", lambda m: m.group(1).lower(), t)
    t = re.sub(r"(['’])S\b", r"\1s", t)
    t = t[:1].upper() + t[1:]
    return t + name[len(core):]


def display_name(names):
    """The name the company's notices print most often; a printing with 'Limited' wins a tie."""
    c = collections.Counter(names)
    best = max(c, key=lambda n: (c[n], bool(re.search(r"Limited|Ltd", n)), n.upper() != n, -len(n)))
    return display_case(best)


def group(rows):
    """rows: dicts with key, year, notice_id, ... sorted or not. Returns {company_id: [rows]}, a company being one
    name whose notices fall no more than GAP_YEARS apart."""
    by_key = collections.defaultdict(list)
    for r in rows:
        by_key[r["key"]].append(r)
    out = {}
    for key, rs in by_key.items():
        rs.sort(key=lambda r: (r["iso"], r["notice_id"]))
        run = [rs[0]]
        for r in rs[1:]:
            if r["year"] - run[-1]["year"] > GAP_YEARS:
                out["co" + run[0]["notice_id"]] = run
                run = []
            run.append(r)
        out["co" + run[0]["notice_id"]] = run
    return out


def _iso(row):
    from .templates import iso_date
    return iso_date(row)


def extract(kg_dir, ocr_root, out_dir, last_year=LAST_YEAR):
    manifest = {r["issue"]: r for r in load_manifest(ocr_root)}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, stats = [], collections.Counter()
    cache = {}
    for decade in range(FIRST_DECADE, (last_year // 10) * 10 + 10, 10):
        path = Path(kg_dir) / f"notices_{decade}.jsonl.gz"
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r["type"] != "company_winding_up":
                    continue
                m = manifest.get(int(r["issue"]))
                if m is None:            # past LAST_YEAR, or not in ocr_11
                    stats["no issue"] += 1
                    continue
                if BOARD_LIST.search(r["text"][:800]):
                    stats["board of trade list"] += 1
                    continue
                if PARLIAMENT.match(plain(r["text"][:200])):
                    stats["parliamentary bill"] += 1
                    continue
                if m["issue"] not in cache:
                    if len(cache) > 64:
                        cache.clear()
                    p = Path(ocr_root) / m["text_path"]
                    with gzip.open(p, "rt", encoding="utf-8") as g:
                        cache[m["issue"]] = g.read()
                before = cache[m["issue"]][max(0, r["start"] - 400):r["start"]]
                name, how = name_for(r["text"], before)
                stats[how.split("-")[0] if how else "no name"] += 1
                if not name:
                    continue
                key = name_key(name)
                if len(key) < 3:
                    stats["no name"] += 1
                    continue
                rows.append({"notice_id": f"{m['issue']}-{r['start']}", "issue": m["issue"], "date": m["date"],
                             "iso": _iso(m), "year": m["year"], "site": m["site"], "kind": kind_of(r["text"]),
                             "name": name, "key": key, "how": how,
                             "text": excerpt(r["text"])})
    companies = group(rows)
    with gzip.open(out_dir / "company_notices.tsv.gz", "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        cols = ["notice_id", "company_id", "issue", "date", "iso", "year", "site", "kind", "name", "how", "text"]
        w.writerow(cols)
        for cid, rs in companies.items():
            for r in rs:
                w.writerow([r["notice_id"], cid] + [r[c] for c in cols[2:]])
    with gzip.open(out_dir / "companies.tsv.gz", "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["company_id", "name", "key", "n_notices", "first_year", "last_year", "kinds", "names"])
        for cid, rs in companies.items():
            names = [r["name"] for r in rs]
            kinds = collections.Counter(r["kind"] for r in rs)
            w.writerow([cid, display_name(names), rs[0]["key"], len(rs), rs[0]["year"], rs[-1]["year"],
                        "; ".join(f"{k} {n}" for k, n in kinds.most_common()),
                        " | ".join(f"{n} ({c})" for n, c in collections.Counter(names).most_common())])
    stats["notices kept"] = len(rows)
    stats["companies"] = len(companies)
    stats["companies, 2+ notices"] = sum(1 for rs in companies.values() if len(rs) > 1)
    (out_dir / "companies_stats.json").write_text(json.dumps(stats, indent=1, sort_keys=True))
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kg", required=True, help="the kg_notices directory (notices_<decade>.jsonl.gz)")
    ap.add_argument("--ocr", required=True, help="the ocr_11 checkout (manifest/issues.tsv, text/)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    stats = extract(a.kg, a.ocr, a.out)
    for k, v in sorted(stats.items()):
        print(f"{k}: {v:,}")


if __name__ == "__main__":
    sys.exit(main())
