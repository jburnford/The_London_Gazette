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

_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.stack = []

    def _start(self, tag, attrs):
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


def markdown_to_html(text: str) -> str:
    text = _IMAGE.sub(_image, text)
    md = markdown.Markdown(extensions=["tables"])
    return sanitize(md.convert(text))
