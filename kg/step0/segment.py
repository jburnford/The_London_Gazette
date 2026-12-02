"""Split a London Gazette issue (Chandra 2 markdown) into notices.

A notice starts at:
  - a markdown heading (also updates the running section context)
  - a paragraph whose first word is set in capitals/bold, the Gazette's convention for a notice opening
    ("NOTICE is hereby given", "WHEREAS a Commission", "**T**HE Creditors", "THE Bankruptcy Act")
  - an italic dateline / office line ("*Whitehall, May 3.*", "*Hamburg, July 14.* Our last Letters ...")
  - a numbered record line in list notices ("No. 88. COURIAN, W. E., 165, Fenchurch-street ...")
  - an HTML table (its own segment)
Everything else (continuation paragraphs, "And notice is hereby given ...", field lines such as
"Court—HIGH COURT OF JUSTICE.", signatures such as "R. BREMNER, Registrar.") is attached to the
current notice. Page furniture (mastheads, running heads, page numbers, printer lines) is split out.

Each notice keeps (issue, seq, char start/end in the original md) for provenance.
"""
import re
from dataclasses import dataclass, field

RUNNING_HEAD = re.compile(
    r"(?:[A-Z]?\s?\d{1,5}\s*)?THE\s+LONDON\s+GAZETTE,?\s+(?:[A-Z]+DAY,?\s+)?\d{0,2}(?:ST|ND|RD|TH)?\s*[A-Z]+\.?,?\s*\d{0,2},?\s*\d{4}\.?\s*\d{0,5}", re.I)
PAGE_NO = re.compile(r"^\s*\[?\s*\d{1,5}\s*\]?\s*$")
FURNITURE = re.compile(
    r"^(?:#+\s*)?(?:\*\*)?(?:The\s+London\s+Gazett?e?\.?|Published\s+by\s+Authority\.?|(?:[NQR]u[mo]?m?b\.?|Number)\s*\d+\.?\s*(?:\*\*)?$|!\[[^\]]*\]\([^)]*\)\s*$|No\.\s*\d{3,5}\.?$|"
    r"Printed\s+(?:by|and\s+Published)|This\s+page\s+has\s+been|For\s+(?:Table\s+of\s+)?Contents\s+see|Registered\s+as\s+a\s+Newspaper|(?:\\\*\s*){2,}$|"
    r"(?:MON|TUES|WEDNES|THURS|FRI|SATUR|SUN)DAY,?\s+\d{1,2}(?:ST|ND|RD|TH)?\s+[A-Z]+,?\s+\d{4}|"
    r"From\s+(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day,?\s+.{0,40}to\s+(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day)",
    re.I)
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
# first word in capitals (>=2 letters) followed by lower-case or more capitals, optionally bold / drop-cap
CAPS_OPEN = re.compile(r"^(?:\*\*)?(?:[A-Z]\*\*)?(?:[A-Z]{2,}|[A-Z]\*\*[A-Z]+)(?:\*\*)?[\s,.]")
DROP_CAP = re.compile(r"^\*\*[A-Z]{1,}\*\*")
ITALIC_LINE = re.compile(r"^\*[^*\n]{3,120}\*\s*$")
ITALIC_PARA = re.compile(r"^\*[^*]{3,600}\*\s*$", re.S)
ITALIC_DATELINE_LEAD = re.compile(r"^\*[A-Z][^*\n]{1,60}?,\s*(?:\d{1,2}(?:st|nd|rd|th|d)?\s+)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{0,2}[^*\n]{0,20}\*")
PLAIN_DATELINE = re.compile(r"^(?:\*\*)?[A-Z][A-Za-z'.\- ]{2,40},\s*(?:\d{1,2}(?:st|nd|rd|th|d)?\s+)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{0,2}\.?,?\s*(?:\d{4})?\.?\s*(?:\*\*)?$")
BOLD_DATELINE_LEAD = re.compile(r"^\*\*[A-Z][A-Za-z'.\- ]{2,40},\s*(?:\d{1,2}(?:st|nd|rd|th|d)?\s+)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{1,2}\.?\*\*")
BOLD_CAPTION = re.compile(r"^\*\*[^*\n]{3,120}\*\*\.?\s*$")
COUNCIL_CAPTION = re.compile(r"^[A-Z][A-Z ,&'’()\-]{5,90}\*[^*\n]{5,250}\*\s*$")
PAREN_LINE = re.compile(r"^\([^()]{3,300}\)\.?\s*$", re.S)
ITALIC_PLACE_DATE = re.compile(r"^\*[A-Z][^*\n]{1,40}\*,?\s*(?:\d{1,2}(?:st|nd|rd|th|d)?\s+)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{1,2}")
MONTHISH = re.compile(r"\d|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Office|House|Hall|Street|Palace|Whitehall|Court|Camp|Board|Admiralty", re.I)
ITALIC_SIG = re.compile(r"^\*[A-Z][A-Za-z.'’\- ]{1,45}(?:,\s*[A-Za-z .'’\-]{2,40})?\.?\*\.?\s*$")
ITALIC_SIG_BLOCK = re.compile(r"^\*(?:[A-Z][A-Za-z.'’\- ,]{1,45}\s*\n?){1,6}\*\s*$")
SALUTATION = re.compile(r"Sovereign|Majesty|May it please|My Lords?\b|Sir,|Gentlemen", re.I)
NOTICE_VERB = re.compile(r"notice is hereby given|hereby gives? notice|are (?:hereby )?required|will be held|is hereby|hereby certify|was dissolved", re.I)
NOTE_LINE = re.compile(r"^(?:\*\*)?(?:NOTE\.?\s*[—-]|N\.\s?B\.|Note\.?\s*[—-])")
COMPANY_CAPTION = re.compile(r"^(?:\*\*)?(?:In the Matter of (?:the )?)?(?:The |THE )?[A-Z0-9][A-Z0-9 &.,'’()\-]{2,90}\s(?:LIMITED|Limited|LTD\.?|Ltd\.?|PLC|COMPANY)\.?(?:\*\*)?\s*$|^\((?:In|in) (?:Voluntary )?Liquidation\.?\)\s*$|^\((?:Members|Creditors)['’] Voluntary")
LEAD_OPENER = re.compile(r"^(?:\*\*)?(?:To (?:the|his|her) (?:King|Queen)'?s? most Excellent Majesty|To (?:his|her) (?:most )?(?:Excellent|Sacred|Royal)|The (?:humble|dutiful|loyal)[^.\n]{0,40}Address|To all (?:Mayors|Sheriffs|Justices)|At a (?:Court|Meeting|General Meeting|Quarter Sessions)|\(?No\.\s*\d+\.?\)?\s*[—-]|Re\s+(?:the\s+)?[A-Z][^\n]{2,80}(?:Limited|LIMITED|Ltd)|\[Extract from|In the (?:Matter|County Court|High Court|London Bankruptcy|Court)|In Parliament|In Chancery|The (?:Vice-Chancellor|Master of the Rolls|Lord Chancellor|Lords? Justices?)[^.\n]{0,60}(?:Chambers|Court)|Pursuant to\b|(?i:at the court at)|The (?:Bankruptcy|Companies|Trustee|Deeds of Arrangement|Law of Property) Acts?|PRESENT|By the King|By the Queen|At the Court at|The Bankruptcy Act)")
RECORD = re.compile(r"^No\.\s*\d{1,5}\.\s+[A-Z][A-Za-z'’\-]+,")
OPENERS = re.compile(
    r"^(?:\*\*)?(?:NOTICE|Notice is hereby|WHEREAS|Whereas|Pursuant to|PURSUANT|In the (?:Matter|County Court|High Court|London Bankruptcy|Court)|"
    r"The (?:Bankruptcy|Companies|Trustee|Deeds of Arrangement) Act|AT an Extraordinary|At an Extraordinary|ALL persons|All persons having|"
    r"TO be (?:sold|lett?|peremptorily)|These are to give|By the King|By the Queen|At the Court at|PRESENT|The King has been|The Queen has been|"
    r"His Majesty has been|Her Majesty has been|The KING has been|The QUEEN has been)")
CONTINUATION = re.compile(r"^(?:\*\*)?(?:And\b|AND\b|Dated\b|DATED\b|Court—|Date of|No\. of|Whether|Act of Bankruptcy|Name of|Address|Trustee|Last Day|First or Final|Amount|By whom|Nature of)")
CAPTION = re.compile(r"^(?:\*\*)?(?:Re\.?\s+|In the Estate of\s+|In re\s+)?(?:\*\*)?(?:Mr\.|Mrs\.|Miss|Lady|Sir|Dr\.|The Rev(?:erend|d)?\.?|Rev\.)?\s*[A-Z][A-Za-z .,'’\-]{2,90}?(?:\*\*)?,?\s*(?:Deceased|deceased|Dec'd)\.?\s*(?:\*\*)?\s*$")
SOLICITOR = re.compile(r"Solicitors?\s+(?:for|to)\b|Solicitors?\.?\s*$|Agents? for\b|Parliamentary Agents?|Attorneys?(?:\s+(?:for|at Law))?\.?\s*$|Attorney for\b|Trustees?\.?\s*$|Liquidators?\.?\s*$|Official (?:Assignee|Receiver)\.?\s*$|Clerk of the (?:Council|Peace)|Town Clerk|Secretary\.?\s*$|Registrar\.?\s*$", re.I)
SIGNATURE = re.compile(r"^[A-Z][A-Z.\-'’ ,&]{2,80}(?:,\s*[A-Za-z .]{2,40})?\.?\s*$")


@dataclass
class Notice:
    issue: int
    seq: int
    start: int
    end: int
    section: str
    kind: str              # "notice" | "table" | "furniture"
    text: str = ""
    cue: str = ""          # which rule opened it (for diagnostics)
    has_body: bool = False # has any non-italic, non-heading paragraph


def _paragraphs(md):
    """Yield (start, end, text) for blank-line separated paragraphs, keeping tables whole (even when a
    page number is glued in front of them) and splitting paragraphs at internal headings, record lines,
    captions and short italic lead lines."""
    pos = 0
    for tm in list(re.finditer(r"<table.*?</table>", md, re.S)) + [None]:
        seg_end = tm.start() if tm else len(md)
        yield from _blocks(md, pos, seg_end)
        if tm:
            yield tm.start(), tm.end(), tm.group(0)
            pos = tm.end()


def _blocks(md, a, b):
    for m in re.finditer(r"(?:[^\n]*\S[^\n]*\n?)+", md[a:b]):
        block, base = m.group(0), a + m.start()
        lines = block.splitlines(keepends=True)
        cur, cur_start, off = [], base, base
        for ln in lines:
            s = ln.strip()
            split_here = cur and (HEADING.match(s) or RECORD.match(s) or CAPTION.match(s) or COMPANY_CAPTION.match(s) or BOLD_DATELINE_LEAD.match(s)
                                  or (ITALIC_LINE.match(s) and len(s) < 90 and not ITALIC_SIG.match(s))
                                  or (OPENERS.match(s) and not CONTINUATION.match(s) and cur[-1].rstrip().endswith((".", ":", "—"))))
            if split_here:
                yield cur_start, off, "".join(cur)
                cur, cur_start = [], off
            cur.append(ln); off += len(ln)
        if cur:
            yield cur_start, off, "".join(cur)


def _clean(t):
    t = RUNNING_HEAD.sub(" ", t)
    return t.strip()


def opens_notice(t):
    """Return the cue name if paragraph text t starts a new notice, else ''.
    Cues ending in 'lead' are short lead lines (dateline, office line, caption, 'In the Matter of ...',
    'PRESENT, ...') that are merged with the paragraph(s) that follow them."""
    t = re.sub(r"^\*\*([A-Z])\*\*", r"\1", t)        # drop-cap "**A**T the Court" -> "AT the Court"
    first = t.split("\n", 1)[0].strip()
    if CONTINUATION.match(t) or NOTE_LINE.match(t):
        return ""
    if len(t) < 320 and SOLICITOR.search(t) and not CAPTION.match(first):
        return ""
    if (ITALIC_SIG.match(first) or ITALIC_SIG_BLOCK.match(t)) and not MONTHISH.search(t) and not SALUTATION.search(t) and len(t) < 200:
        return ""                                   # "*Thomas Cole.*" signature of the notice above
    joined = re.sub(r"\s*\n\s*", " ", t) if len(t) < 160 else first
    if CAPTION.match(first) or COMPANY_CAPTION.match(first) or COMPANY_CAPTION.match(joined) or COUNCIL_CAPTION.match(first) or (BOLD_CAPTION.match(t) and len(t) < 130):
        return "caption-lead"
    if RECORD.match(t):
        return "record"
    if (ITALIC_PARA.match(t) or PLAIN_DATELINE.match(t)) and len(t) < 600:
        return "italic-lead"
    if ITALIC_DATELINE_LEAD.match(t) or ITALIC_PLACE_DATE.match(t) or BOLD_DATELINE_LEAD.match(t):
        return "italic"                             # dateline with its body on the same line
    if LEAD_OPENER.match(t) and (len(t) < 300 or (len(t) < 900 and not NOTICE_VERB.search(t))):
        return "opener-lead"
    if OPENERS.match(t):
        return "opener"
    if DROP_CAP.match(t):
        return "dropcap"
    if CAPS_OPEN.match(t) and not SIGNATURE.match(first) and len(t) > 60:
        return "caps"
    return ""


def segment(md, issue=0):
    notices, section, cur = [], "", None
    seq = 0

    last = None

    def close():
        nonlocal cur, last
        if cur and cur.text.strip():
            if all(HEADING.match(p.strip()) for p in cur.text.split("\n\n") if p.strip()):
                cur.kind = "heading"
            notices.append(cur)
            if cur.kind == "notice":
                last = cur
        cur = None

    for start, end, raw in _paragraphs(md):
        t = _clean(raw)
        if not t:
            continue
        if raw.lstrip().startswith("<table"):
            close(); seq += 1
            notices.append(Notice(issue, seq, start, end, section, "table", raw, "table"))
            continue   # (last stays the notice before the table)
        first = t.split("\n", 1)[0].strip()
        if FURNITURE.match(first) or PAGE_NO.match(t) or len(t) < 4:
            # furniture paragraphs are recorded but do not break a running notice
            notices.append(Notice(issue, -1, start, end, section, "furniture", t, "furniture"))
            continue
        h = HEADING.match(first)
        if h:
            close(); seq += 1
            htxt = h.group(2).strip(" *#")
            if len(htxt) < 120:
                section = htxt
            cur = Notice(issue, seq, start, end, section, "notice", t, "heading")
            cur.has_body = len(t) - len(first) > 200   # heading plus its own text
            continue
        cue = opens_notice(t)
        # a short italic dateline/office line or a per-notice heading ("The Bankruptcy Act, 1869.")
        # followed by its notice: keep them together (but list records never merge into a heading)
        lead_only = cur and not cur.has_body and len(cur.text) < 700 and cue != "record"
        if cue and not lead_only:
            close(); seq += 1
            cur = Notice(issue, seq, start, end, section, "notice", t, cue)
            cur.has_body = not cue.endswith("lead")
        elif cur is None and not cue and last is not None and last.kind == "notice":
            cur = last                                   # text after a table belongs to the notice before it
            notices.remove(last)
            cur.text += "\n\n" + t; cur.end = end
        elif cur is None:
            seq += 1
            cur = Notice(issue, seq, start, end, section, "notice", t, "orphan")
        else:
            cur.text += "\n\n" + t
            cur.end = end
            court_header = cur.cue.split("+")[0] in ("opener-lead", "caption-lead")
            short_ok = PAREN_LINE.match(t) or (court_header and len(t) < 120) or len(t) < 25
            if not cue.endswith("lead") and not short_ok:
                cur.has_body = True
            if cue and cur.cue.count("+") < 2:
                cur.cue = cur.cue + "+" + cue
    close()
    notices.sort(key=lambda n: n.start)
    return notices
