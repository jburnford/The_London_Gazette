from reading.render import markdown_to_html, sanitize


def test_allowed_tags_survive():
    html = "<table><thead><tr><th>A</th></tr></thead><tbody><tr><td>1<br>2</td></tr></tbody></table>"
    assert sanitize(html) == html
    assert sanitize("<b>x</b><i>y</i><sup>1</sup><sub>2</sub><del>d</del>") == "<b>x</b><i>y</i><sup>1</sup><sub>2</sub><del>d</del>"


def test_attributes_filtered():
    out = sanitize('<td colspan="2" style="x" onclick="y">c</td>')
    assert out == '<td colspan="2">c</td>'


def test_non_digit_span_dropped():
    assert sanitize('<td colspan="2x" rowspan="3">c</td>') == '<td rowspan="3">c</td>'


def test_disallowed_tags_escaped():
    for src in ['<script>alert(1)</script>', '<img src="x">', '<a href="http://e">l</a>', '<iframe src="x"></iframe>']:
        out = sanitize(src)
        assert "<script" not in out and "<img" not in out and "<a " not in out and "<iframe" not in out
        assert "&lt;" in out
    assert sanitize("<a href=\"u\">l</a>") == '&lt;a href="u"&gt;l&lt;/a&gt;'


def test_script_and_style_contents_inert():
    out = sanitize("<style>body{display:none}</style><script>alert(1)</script>")
    assert "<style" not in out and "<script" not in out
    assert out == "&lt;style&gt;body{display:none}&lt;/style&gt;&lt;script&gt;alert(1)&lt;/script&gt;"


def test_unbalanced_tags_closed_and_stray_dropped():
    assert sanitize("<b>x<i>y") == "<b>x<i>y</i></b>"
    assert sanitize("x</b>y</td>") == "xy"


def test_image_substitution():
    assert "<em>[Image: Royal Arms]</em>" in markdown_to_html("![Royal Arms](x.webp)")
    assert "<em>[Image]</em>" in markdown_to_html("![](x.webp)")
    assert "<img" not in markdown_to_html("![a](x.webp)")


def test_math_text_kept():
    assert sanitize("<math>x^2 &lt; 1</math>") == "x^2 &lt; 1"
    assert sanitize("<math>a<b</math>") .startswith("a")
    assert "<math" not in markdown_to_html("<math>x^2</math>")
    assert "x^2" in markdown_to_html("<math>x^2</math>")


def test_markdown_basics():
    out = markdown_to_html("# Title\n\nSome *emph* and **strong**.\n\nSecond para.")
    assert "<h2>Title</h2>" in out  # demoted below the page h1
    assert "<em>emph</em>" in out and "<strong>strong</strong>" in out
    assert out.count("<p>") == 2


def test_html_table_in_markdown_keeps_rows():
    out = markdown_to_html("Intro\n\n<table><tr><td>a</td></tr><tr><td>b</td></tr></table>\n\nOutro")
    assert out.count("<tr>") == 2 and "<td>a</td>" in out and "<td>b</td>" in out


def test_markdown_pipe_table():
    out = markdown_to_html("| a | b |\n|---|---|\n| 1 | 2 |\n")
    assert "<table>" in out and "<td>1</td>" in out


def test_entities_kept():
    assert "&amp;" in markdown_to_html("Smith &amp; Sons")
    assert sanitize("a &amp; b &#8212; c") == "a &amp; b &#8212; c"


def test_script_in_markdown_escaped():
    out = markdown_to_html("<script>alert(1)</script>")
    assert "<script" not in out


def test_chained_numbers_do_not_recurse():
    # issue 26457 (1893): a long OCR run of numbers reads as hundreds of nested lists
    line = "1893. " + " ".join(f"{n}." for n in range(10, 1200))
    out = markdown_to_html(line)
    assert "<ol>" not in out and "1893. 10. 11." in out and "1199." in out


def test_ordinary_lists_still_render():
    assert markdown_to_html("1. first\n2. second").count("<li>") == 2
    assert "<ul>" in markdown_to_html("- a\n- b") and "<ol>" in markdown_to_html("10. ten\n11. eleven")


def test_falls_back_when_still_too_deep(monkeypatch):
    import reading.render as R
    calls = []
    def boom(text):
        calls.append(text)
        raise RecursionError
    monkeypatch.setattr(R, "_convert", boom)
    out = R.markdown_to_html("a <b>&\n\nb")
    assert len(calls) == 2 and out == "<p>a &lt;b&gt;&amp;</p><p>b</p>"


def test_ocr_headings_sit_below_the_page_h1():
    out = markdown_to_html("# The London Gazette.\n\n## Whitehall\n\ntext\n\n<h1>x</h1><h6>y</h6>")
    assert "<h1>" not in out and "<h2>The London Gazette.</h2>" in out and "<h3>Whitehall</h3>" in out
    assert "<h2>x</h2>" in out and "<h6>y</h6>" in out
