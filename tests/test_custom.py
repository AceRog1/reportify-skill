import json
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from custom import ATTRIBUTES, HTML_TAGS, SVG_TAGS, TEXT_ATTRIBUTES, static_html
from page import render
from test_blocks import PageTest
from test_validate import ENGLISH, SPANISH, ProblemAssertions, report_with, says, section, suggests
from test_versions import ProjectCase
from validate import validate

WANTED = "El reparto de las facturas entre etapas"
REASON = "Ningún bloque dibuja un flujo entre etapas"
SANKEY = {"series": [{"type": "sankey", "data": [{"name": "a"}, {"name": "b"}], "links": []}]}
BOXES = '<div style="color:var(--ink2)"><b>Entrada</b> → Lector</div>'
TAGS = ", ".join(HTML_TAGS + SVG_TAGS)
PAYLOAD = "document.title='x'"
HOST = "http://127.0.0.1:9/x"
RAW_TEXT_TAGS = ("xmp", "noscript", "noembed", "noframes", "textarea", "title")
SCRIPT_CASES = {
    **{tag: f'<{tag}><b title="</{tag}><script>{PAYLOAD}</script>"></b></{tag}>' for tag in RAW_TEXT_TAGS},
    "comment closed by >": f"<!--><script>{PAYLOAD}</script>-->",
    "comment closed by ->": f"<!---><script>{PAYLOAD}</script>-->",
    "comment closed by --!>": f"<!-- a --!><script>{PAYLOAD}</script>-->",
    "cdata with script": f"<![CDATA[><script>{PAYLOAD}</script>]]>",
    "cdata with handler": f'<![CDATA[><img src="data:," onerror="{PAYLOAD}">]]>',
}
DANGLING_QUOTE = f'<img src="data:," onerror="{PAYLOAD}" x=\'>'
OUTSIDE_CASES = {
    "tab inside the scheme": '<img src="ht\ttp://127.0.0.1:9/x">',
    "entity tab inside the scheme": '<img src="ht&Tab;tp://127.0.0.1:9/x">',
    "svg image": f'<svg><image href="{HOST}"/></svg>',
    "video poster": f'<video poster="{HOST}"></video>',
    "css escape before the address": '<div style="background:url(\\68ttp://127.0.0.1:9/x)">a</div>',
    "css escape inside the scheme": '<div style="background:url(ht\\74p://127.0.0.1:9/x)">a</div>',
    "javascript with a tab": f'<a href="java\tscript:{PAYLOAD}">a</a>',
    "javascript with an entity tab": f'<a href="java&Tab;script:{PAYLOAD}">a</a>',
    "javascript with an entity newline": f'<a href="java&NewLine;script:{PAYLOAD}">a</a>',
    "form action": f'<form action="{HOST}"><input type="submit"></form>',
    "srcset": '<img srcset="//127.0.0.1:9/x 2x" alt="a">',
    "image-set": "<div style=\"background:image-set('//127.0.0.1:9/x' 1x)\">a</div>",
    "backslash host": '<img src="\\\\127.0.0.1\\x">',
    "slash and backslash host": '<img src="/\\127.0.0.1/x">',
    "ping": '<a href="#fig-a" ping="//127.0.0.1:9/x">a</a>',
    "svg paint from outside": f'<svg><rect fill="url({HOST}#a)"/></svg>',
    "svg image as data": '<img alt="a" src="data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=">',
    "id of the page data": '<div id="report-data">{}</div>',
}
OPTION_CASES = {
    "symbol image": {"series": [{"type": "scatter", "symbol": f"image://{HOST}", "data": [[1, 1]]}]},
    "graphic image": {"graphic": [{"type": "image", "style": {"image": HOST}}]},
    "background image": {"backgroundColor": {"image": HOST}},
    "rich text image": {"series": [{"type": "pie", "label": {"rich": {"x": {"backgroundColor": {"image": HOST}}}}}]},
    "scheme without slashes": {"graphic": [{"type": "image", "style": {"image": "https:127.0.0.1/x"}}]},
    "tab inside the scheme": {"graphic": [{"type": "image", "style": {"image": "ht\ttp://127.0.0.1:9/x"}}]},
    "address without scheme": {"graphic": [{"type": "image", "style": {"image": " //127.0.0.1:9/x"}}]},
    "backslash host": {"graphic": [{"type": "image", "style": {"image": "\\\\127.0.0.1\\x"}}]},
    "shared folder": {"graphic": [{"type": "image", "style": {"image": "file://///127.0.0.1/x"}}]},
    "tooltip with a handler": {"tooltip": {"formatter": f'<img src="data:," onerror="{PAYLOAD}">'}},
    "tooltip with a closing tag": {"tooltip": {"formatter": "</div><b>x</b>"}},
    "tooltip css": {"tooltip": {"extraCssText": "background:url(//127.0.0.1:9/x)"}},
    "title link": {"title": {"text": "a", "link": "javascript:void(0)"}},
    "title sublink": {"title": {"text": "a", "sublink": "//127.0.0.1:9/x"}},
    "javascript split by a newline": {"title": {"text": "java\nscript:alert(1)"}},
}
SURVIVORS = {
    "unquoted attributes": "<table><tr><td colspan=2 class=n>a</td></tr></table>",
    "entities": "<p>a &amp; b &lt; c&nbsp;d</p>",
    "tags without content": '<p>a<br>b</p><hr><img alt="a" src="data:image/png;base64,iVBORw0KGgo//8=">',
    "self-closed svg": '<svg viewBox="0 0 9 9"><rect width="4" height="4"/><circle r="2"/></svg>',
    "gradient and clip": (
        '<svg viewBox="0 0 9 9"><defs><linearGradient id="fig-g" gradientUnits="userSpaceOnUse">'
        '<stop offset="0" stop-color="var(--s1)"/></linearGradient><clipPath id="fig-c"><rect width="4" height="4"/>'
        '</clipPath></defs><rect fill="url(#fig-g)" clip-path="url(#fig-c)" width="9" height="9"/></svg>'
    ),
}


def custom(**fields):
    if "option" not in fields and "html" not in fields:
        fields["option"] = SANKEY
    return {"type": "custom", "wanted": WANTED, "reason": REASON, **fields}


class Events(HTMLParser):
    def __init__(self):
        super().__init__()
        self.seen = []

    def handle_starttag(self, tag, attrs):
        self.seen.append((tag, attrs))

    def handle_endtag(self, tag):
        self.seen.append(f"/{tag}")

    def handle_data(self, data):
        self.seen.append(data)


def events(html):
    parser = Events()
    parser.feed(html)
    parser.close()
    return parser.seen


def example_figures():
    for name in ("eval-herramientas", "tool-evaluation"):
        report = json.loads((ROOT / "examples" / f"{name}.json").read_text(encoding="utf-8"))
        yield name, next(block["html"] for block in report["blocks"] if "html" in block)


def gap(**fields):
    return {"wanted": WANTED, "reason": REASON, **fields}


class CustomChartTest(PageTest):
    def block(self, **fields):
        return self.only_block(self.page(custom(**fields)), "custom")

    def test_option_goes_to_the_page_data_untouched(self):
        html = self.page(custom())
        data = json.loads(html.split('id="report-data">')[1].split("</script>")[0])
        self.assertEqual(data["charts"], [{"id": "chart-1", "option": SANKEY}])
        self.assertIn('<div class="chart" id="chart-1"', html)

    def test_no_data_table(self):
        self.assertNotIn('<details class="data">', self.block())

    def test_height_sets_the_box(self):
        self.assertIn('style="height:420px"', self.block(height=420))

    def test_notes_for_later_are_not_drawn(self):
        block = self.block(title="Flujo de facturas")
        self.assertNotIn(WANTED, block)
        self.assertNotIn(REASON, block)

    def test_without_a_title_the_chart_is_described_by_what_it_shows(self):
        self.assertIn(f'aria-label="{WANTED}"', self.block())

    def test_caption_and_source(self):
        block = self.block(caption="Datos de noviembre.", source="flujo.csv")
        self.assertIn("Datos de noviembre.", block)
        self.assertIn("<code>flujo.csv</code>", block)

    def test_default_label(self):
        self.assertIn(SPANISH["labels"]["custom"], self.block())


class CustomHtmlTest(PageTest):
    def test_plain_html_comes_out_as_written(self):
        block = self.only_block(self.page(custom(html=BOXES)), "custom")
        self.assertIn(f'<div class="custom">{BOXES}</div>', block)
        self.assertNotIn('class="chart"', block)

    def test_inside_a_section_it_gets_a_frame(self):
        html = self.page(section(custom(html=BOXES)))
        self.assertIn('<div class="sub frame" data-block="custom">', html)

    def test_inside_views(self):
        views = [{"label": name, "block": custom(title=name)} for name in ("PDF", "Escaneadas")]
        html = self.page({"type": "views", "views": views})
        self.assertEqual(html.count('<div class="chart" id="chart-'), 2)


class RewrittenHtmlTest(ProblemAssertions):
    def assertSurvives(self, html):
        self.assertEqual(validate(report_with(custom(html=html)), SPANISH), [])
        self.assertEqual(events(static_html(html)), events(html))

    def test_valid_html_keeps_its_tags_attributes_and_text(self):
        for name, html in SURVIVORS.items():
            with self.subTest(case=name):
                self.assertSurvives(html)

    def test_example_figures_survive(self):
        for name, html in example_figures():
            with self.subTest(example=name):
                self.assertSurvives(html)

    def test_svg_names_keep_their_capitals(self):
        written = static_html(SURVIVORS["gradient and clip"])
        for name in ('viewBox="0 0 9 9"', "<linearGradient ", "</linearGradient>", "<clipPath ", "gradientUnits="):
            self.assertIn(name, written)

    def test_text_and_values_are_escaped_again(self):
        written = static_html("<p title='\"><b>'>1 &lt; 2 &amp; <i>x</i></p>")
        self.assertEqual(written, '<p title="&quot;&gt;&lt;b&gt;">1 &lt; 2 &amp; <i>x</i></p>')

    def test_what_is_not_allowed_is_left_out(self):
        written = static_html('<div onclick="a()" data-x="1" style="color:var(--ink)"><script>a()</script><a href="b">c</a>')
        self.assertEqual(written, '<div style="color:var(--ink)">a()c</div>')

    def test_writing_twice_changes_nothing(self):
        for html in [*SURVIVORS.values(), *SCRIPT_CASES.values(), *OUTSIDE_CASES.values(), DANGLING_QUOTE]:
            written = static_html(html)
            self.assertEqual(static_html(written), written)


class HtmlAttackTest(ProblemAssertions):
    def assertOnlyAllowed(self, written):
        allowed = {name.lower() for name in ATTRIBUTES} | TEXT_ATTRIBUTES
        for event in events(written):
            if isinstance(event, tuple):
                tag, attrs = event
                self.assertIn(tag, [name.lower() for name in HTML_TAGS + SVG_TAGS])
                self.assertLessEqual({name for name, _ in attrs}, allowed)

    def assertRefusedAndHarmless(self, html):
        self.assertNotEqual(validate(report_with(custom(html=html)), SPANISH), [])
        self.assertOnlyAllowed(static_html(html))

    def test_script_cases_are_refused(self):
        for name, html in SCRIPT_CASES.items():
            with self.subTest(case=name):
                self.assertRefusedAndHarmless(html)
                self.assertNotIn("<script", static_html(html))

    def test_outside_cases_are_refused(self):
        for name, html in OUTSIDE_CASES.items():
            with self.subTest(case=name):
                self.assertRefusedAndHarmless(html)
                self.assertNotIn("127.0.0.1", static_html(html))

    def test_a_tag_that_never_ends_comes_out_as_text(self):
        written = static_html(DANGLING_QUOTE)
        self.assertNotIn("<", written)
        self.assertIn("&lt;img", written)

    def test_the_page_never_gets_the_original_text(self):
        report = {"blocks": [{"type": "tldr", "headline": "x"}, *(custom(html=html) for html in SCRIPT_CASES.values())]}
        self.assertNotIn(f"<script>{PAYLOAD}", render(report))


class OptionAttackTest(ProblemAssertions):
    def test_option_cases_are_refused(self):
        for name, option in OPTION_CASES.items():
            with self.subTest(case=name):
                self.assertNotEqual(validate(report_with(custom(option=option)), SPANISH), [])

    def test_outside_address_names_what_it_found(self):
        expected = says("blocks[1].option.backgroundColor.image", "option_outside", found="http:")
        self.assertExactProblem(report_with(custom(option=OPTION_CASES["background image"])), expected)

    def test_markup_names_what_it_found(self):
        expected = says("blocks[1].option.tooltip.formatter", "option_markup", found="</")
        self.assertExactProblem(report_with(custom(option=OPTION_CASES["tooltip with a closing tag"])), expected)

    def test_link_keys_are_refused(self):
        expected = says("blocks[1].option.title.link", "option_key", key="link")
        self.assertExactProblem(report_with(custom(option=OPTION_CASES["title link"])), expected)

    def test_line_breaks_and_embedded_images_pass(self):
        option = {
            "tooltip": {"formatter": "{b}<br>{c}<br/>"},
            "series": [{"type": "scatter", "symbol": "image://data:image/png;base64,iVBORw0KGgo=", "data": [[1, 2]]}],
        }
        self.assertEqual(validate(report_with(custom(option=option)), SPANISH), [])


class CustomProblemsTest(ProblemAssertions):
    def assertCustomProblem(self, path, error, text=SPANISH, **fields):
        values = fields.pop("values", {})
        report = report_with(custom(**fields), lang="en" if text is ENGLISH else "es")
        self.assertExactProblem(report, says(f"blocks[1]{path}", error, text, **values), text)

    def assertHtmlProblem(self, html, error, **values):
        self.assertCustomProblem(".html", error, html=html, values=values)

    def test_both_forms_pass(self):
        self.assertEqual(validate(report_with(custom(), custom(html=BOXES)), SPANISH), [])

    def test_needs_one_form(self):
        block = {"type": "custom", "wanted": WANTED, "reason": REASON}
        self.assertExactProblem(report_with(block), says("blocks[1]", "custom_form"))

    def test_refuses_both_forms(self):
        self.assertCustomProblem("", "custom_form", option=SANKEY, html=BOXES)

    def test_needs_what_it_wanted_to_show(self):
        block = {"type": "custom", "reason": REASON, "option": SANKEY}
        self.assertExactProblem(report_with(block), says("blocks[1]", "required", key="wanted"))

    def test_a_reason_of_two_words_is_too_short(self):
        self.assertCustomProblem(".reason", "too_short", reason="no había", values={"n": 4})

    def test_height_is_for_charts(self):
        self.assertCustomProblem(".height", "custom_height", html=BOXES, height=300)

    def test_fixed_color_in_option(self):
        option = {"series": [{"type": "pie", "itemStyle": {"color": "#2a78d6"}}]}
        path = ".option.series[0].itemStyle.color"
        self.assertCustomProblem(path, "fixed_color", option=option, values={"value": "#2a78d6"})

    def test_fixed_color_inside_a_longer_value(self):
        option = {"color": ["var(--s1)", {"type": "linear", "colorStops": [{"offset": 0, "color": "0 0 #fff"}]}]}
        path = ".option.color[1].colorStops[0].color"
        self.assertCustomProblem(path, "fixed_color", option=option, values={"value": "#fff"})

    def test_theme_color_in_option_passes(self):
        option = {"title": {"text": "Lote #2024"}, "series": [{"type": "pie", "itemStyle": {"color": "var(--s2)"}}]}
        self.assertEqual(validate(report_with(custom(option=option)), SPANISH), [])

    def test_fixed_color_in_html(self):
        self.assertHtmlProblem('<p style="color: rgb(200, 0, 0)">Falla</p>', "fixed_color", value="rgb(200, 0, 0)")

    def test_fixed_color_in_svg(self):
        self.assertHtmlProblem('<svg viewBox="0 0 9 9"><circle r="4" fill="#fff"/></svg>', "fixed_color", value="#fff")

    def test_text_that_looks_like_a_color_passes(self):
        html = '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="url(#abc)"/></svg><p>Incidencia #2024</p>'
        self.assertEqual(validate(report_with(custom(html=html)), SPANISH), [])

    def test_script_is_refused(self):
        self.assertHtmlProblem("<p>a</p><script>alert(1)</script>", "html_tag", tag="script", options=TAGS)

    def test_style_tag_is_refused(self):
        self.assertHtmlProblem("<style>p{margin:0}</style><p>a</p>", "html_tag", tag="style", options=TAGS)

    def test_link_is_refused(self):
        self.assertHtmlProblem('<a href="#fig-a">a</a>', "html_tag", tag="a", options=TAGS)

    def test_comment_is_refused(self):
        self.assertHtmlProblem("<p>a</p><!-- nota -->", "html_comment")

    def test_svg_shape_outside_svg(self):
        self.assertHtmlProblem('<rect width="4" height="4"/>', "svg_outside", tag="rect")

    def test_html_tag_inside_svg(self):
        self.assertHtmlProblem('<svg viewBox="0 0 9 9"><div>a</div></svg>', "html_in_svg", tag="div")

    def test_unknown_attribute_is_refused(self):
        self.assertHtmlProblem('<div data-x="1">a</div>', "html_attribute", name="data-x", tag="div")

    def test_handler_is_refused(self):
        self.assertHtmlProblem('<p onclick="go()">a</p>', "html_handler", name="onclick")

    def test_outside_image_is_refused(self):
        self.assertHtmlProblem('<img src="https://example.com/a.png" alt="a">', "html_src")

    def test_src_is_for_images(self):
        self.assertHtmlProblem('<div src="data:image/png;base64,iVBORw0KGgo=">a</div>', "html_src")

    def test_embedded_image_passes(self):
        html = '<img alt="a" src="data:image/png;base64,iVBORw0KGgo//8=">'
        self.assertEqual(validate(report_with(custom(html=html)), SPANISH), [])

    def test_id_needs_its_prefix(self):
        self.assertHtmlProblem('<div id="chart-1">a</div>', "html_id", value="chart-1", prefix="fig-")

    def test_address_in_style_is_refused(self):
        self.assertHtmlProblem('<div style="background:URL(a.png)">a</div>', "html_css", name="style", found="URL(")

    def test_local_reference_in_style_is_refused(self):
        self.assertHtmlProblem('<div style="fill:url(#fig-g)">a</div>', "html_css", name="style", found="url(")

    def test_escape_in_svg_paint_is_refused(self):
        self.assertHtmlProblem('<svg><rect fill="u\\72l(a)"/></svg>', "html_css", name="fill", found="\\")

    def test_unclosed_tag_is_refused(self):
        self.assertHtmlProblem("<div><p>a</p>", "html_unclosed", tag="div")

    def test_tag_closed_out_of_order(self):
        self.assertHtmlProblem("<div><b>a</div>", "html_unclosed", tag="b")

    def test_closing_tag_without_opening(self):
        self.assertHtmlProblem("<p>a</p></div>", "html_stray", tag="div")

    def test_english_message(self):
        values = {"tag": "iframe", "options": TAGS}
        self.assertCustomProblem(".html", "html_tag", ENGLISH, html="<iframe></iframe>", values=values)

    def test_checks_go_inside_sections(self):
        block = section(custom(html="<p>a</p><!-- nota -->"))
        self.assertExactProblem(report_with(block), says("blocks[1].blocks[0].html", "html_comment"))


class GapsTest(ProblemAssertions):
    def test_gaps_pass(self):
        self.assertEqual(validate(report_with(gaps=[gap(), gap(used="table")]), SPANISH), [])

    def test_needs_a_reason(self):
        report = report_with(gaps=[{"wanted": WANTED}])
        self.assertExactProblem(report, says("gaps[0]", "required", key="reason"))

    def test_used_must_be_a_block(self):
        problems = validate(report_with(gaps=[gap(used="tabla")]), SPANISH)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("gaps[0].used: "))
        self.assertTrue(problems[0].endswith(suggests("table")))

    def test_a_wish_of_one_word_is_too_short(self):
        report = report_with(gaps=[gap(wanted="mapa")])
        self.assertExactProblem(report, says("gaps[0].wanted", "too_short", n=4))

    def test_gaps_that_are_not_a_list(self):
        problems = validate(report_with(gaps="ninguno"), SPANISH)
        self.assertEqual(len(problems), 1)


class GapsArchiveTest(ProjectCase, PageTest):
    def test_gaps_are_not_drawn(self):
        self.assertNotIn(WANTED, self.page(gaps=[gap()]))

    def test_gaps_stay_in_the_archived_report(self):
        entry = self.publish(report_with(custom(), gaps=[gap(used="table")])).entry
        saved = json.loads((self.archive.folder_of(entry) / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["gaps"], [gap(used="table")])
        self.assertEqual(saved["blocks"][1]["reason"], REASON)


if __name__ == "__main__":
    unittest.main()
