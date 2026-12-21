"""Render one issue's OCR Markdown (Chandra 2, from ocr_11) as safe HTML."""
import re
from html import escape
from html.parser import HTMLParser

import markdown

ALLOWED = frozenset(
    "table thead tbody tr th td br b i u sup sub p hr ol ul li del small span div "
    "h1 h2 h3 h4 h5 h6 em strong code pre blockquote".split()
)
VOID = frozenset({"br", "hr"})
ATTRS = frozenset({"colspan", "rowspan"})

# The issue page has its own h1 (the date); the OCR's headings sit one level below it.
_DEMOTE = {"h1": "h2", "h2": "h3", "h3": "h4", "h4": "h5", "h5": "h6"}
_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.stack = []

    def _start(self, tag, attrs):
        tag = _DEMOTE.get(tag, tag)
        if tag == "math":
            return
        if tag not in ALLOWED:
            self.out.append(escape(self.get_starttag_text(), quote=False))
            return
        kept = "".join(
            f' {k}="{v}"' for k, v in attrs if k in ATTRS and v and v.isdigit()
        )
        self.out.append(f"<{tag}{kept}>")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_starttag(self, tag, attrs):
        self._start(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        if tag in ALLOWED and tag not in VOID:
            self._start(tag, attrs)
            self.handle_endtag(tag)
        else:
            self._start(tag, attrs)

    def handle_endtag(self, tag):
        tag = _DEMOTE.get(tag, tag)
        if tag == "math":
            return
        if tag not in ALLOWED:
            self.out.append(escape(f"</{tag}>", quote=False))
            return
        if tag in VOID or tag not in self.stack:
            return  # stray end tag
        while self.stack:
            top = self.stack.pop()
            self.out.append(f"</{top}>")
            if top == tag:
                break

    def handle_data(self, data):
        self.out.append(escape(data, quote=False))

    def handle_entityref(self, name):
        self.out.append(f"&{name};")

    def handle_charref(self, name):
        self.out.append(f"&#{name};")

    def handle_comment(self, data):
        pass

    def handle_decl(self, decl):
        self.out.append(escape(f"<!{decl}>", quote=False))

    def unknown_decl(self, data):
        self.out.append(escape(f"<![{data}]>", quote=False))

    def handle_pi(self, data):
        self.out.append(escape(f"<?{data}>", quote=False))

    def result(self):
        self.close()
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


def sanitize(html: str) -> str:
    p = _Sanitizer()
    p.feed(html)
    return p.result()


def _image(m):
    alt = m.group(1).strip()
    return f"*[Image: {alt}]*" if alt else "*[Image]*"


# OCR runs of numbers or bullets ("1893. 10. 11. 12. ...", "- - 1. ...") read as lists nested one inside the
# next, and Python-Markdown recurses once per level. Escape a list marker that is followed straight away by
# another, so the run stays one line of text.
_CHAINED_MARKER = re.compile(r"^(\s*)(\d+)\.(?=[ \t]+(?:\d+\.|[-*+])(?:[ \t]|$))|^(\s*)([-*+])(?=[ \t]+\d+\.(?:[ \t]|$))",
                             re.M)
_ANY_MARKER = re.compile(r"^(\s*)(?:(\d+)\.|([-*+]))(?=[ \t])", re.M)


def _unchain(m):
    if m.group(2) is not None:
        return f"{m.group(1)}{m.group(2)}\\."
    return f"{m.group(3)}\\{m.group(4)}"


def _convert(text):
    return sanitize(markdown.Markdown(extensions=["tables"]).convert(text))


def markdown_to_html(text: str) -> str:
    text = _IMAGE.sub(_image, text)
    text = _CHAINED_MARKER.sub(_unchain, text)
    try:
        return _convert(text)
    except RecursionError:
        pass
    # Still too deep: give up on lists altogether for this issue, then on Markdown.
    flat = _ANY_MARKER.sub(lambda m: m.group(1) + (f"{m.group(2)}\\." if m.group(2) else f"\\{m.group(3)}"), text)
    try:
        return _convert(flat)
    except RecursionError:
        return "".join(f"<p>{escape(p, quote=False)}</p>" for p in text.split("\n\n") if p.strip())
