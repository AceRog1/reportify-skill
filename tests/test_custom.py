import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from test_blocks import PageTest
from test_validate import ENGLISH, SPANISH, ProblemAssertions, report_with, says, section, suggests
from test_versions import ProjectCase
from validate import validate

WANTED = "El reparto de las facturas entre etapas"
REASON = "Ningún bloque dibuja un flujo entre etapas"
SANKEY = {"series": [{"type": "sankey", "data": [{"name": "a"}, {"name": "b"}], "links": []}]}
BOXES = '<div style="color:var(--ink2)"><b>Entrada</b> → Lector</div>'


def custom(**fields):
    if "option" not in fields and "html" not in fields:
        fields["option"] = SANKEY
    return {"type": "custom", "wanted": WANTED, "reason": REASON, **fields}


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
    def test_html_is_placed_as_written(self):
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


class CustomProblemsTest(ProblemAssertions):
    def assertCustomProblem(self, path, error, text=SPANISH, **fields):
        values = fields.pop("values", {})
        report = report_with(custom(**fields), lang="en" if text is ENGLISH else "es")
        self.assertExactProblem(report, says(f"blocks[1]{path}", error, text, **values), text)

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

    def test_theme_color_in_option_passes(self):
        option = {"title": {"text": "Lote #2024"}, "series": [{"type": "pie", "itemStyle": {"color": "var(--s2)"}}]}
        self.assertEqual(validate(report_with(custom(option=option)), SPANISH), [])

    def test_fixed_color_in_html(self):
        html = '<p style="color: rgb(200, 0, 0)">Falla</p>'
        self.assertCustomProblem(".html", "fixed_color", html=html, values={"value": "rgb(200, 0, 0)"})

    def test_fixed_color_in_svg(self):
        html = '<svg viewBox="0 0 9 9"><circle r="4" fill="#fff"/></svg>'
        self.assertCustomProblem(".html", "fixed_color", html=html, values={"value": "#fff"})

    def test_text_that_looks_like_a_color_passes(self):
        html = '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="url(#abc)"/></svg><p>Incidencia #2024</p>'
        self.assertEqual(validate(report_with(custom(html=html)), SPANISH), [])

    def test_script_is_refused(self):
        self.assertCustomProblem(".html", "html_tag", html="<p>a</p><script>alert(1)</script>", values={"tag": "script"})

    def test_style_tag_is_refused(self):
        self.assertCustomProblem(".html", "html_tag", html="<style>p{margin:0}</style><p>a</p>", values={"tag": "style"})

    def test_unclosed_tag_is_refused(self):
        self.assertCustomProblem(".html", "html_unclosed", html="<div><p>a</p>", values={"tag": "div"})

    def test_tag_closed_out_of_order(self):
        self.assertCustomProblem(".html", "html_unclosed", html="<div><b>a</div>", values={"tag": "b"})

    def test_closing_tag_without_opening(self):
        self.assertCustomProblem(".html", "html_stray", html="<p>a</p></div>", values={"tag": "div"})

    def test_tags_without_content_need_no_closing(self):
        html = '<p>a<br>b</p><hr><svg viewBox="0 0 9 9"><circle r="4"/></svg>'
        self.assertEqual(validate(report_with(custom(html=html)), SPANISH), [])

    def test_handler_is_refused(self):
        self.assertCustomProblem(".html", "html_handler", html='<p onclick="go()">a</p>', values={"name": "onclick"})

    def test_outside_address_is_refused(self):
        html = '<img src="https://example.com/a.png" alt="a">'
        self.assertCustomProblem(".html", "html_external", html=html, values={"name": "src"})

    def test_embedded_image_passes(self):
        html = '<img alt="a" src="data:image/png;base64,iVBORw0KGgo//8=">'
        self.assertEqual(validate(report_with(custom(html=html)), SPANISH), [])

    def test_english_message(self):
        self.assertCustomProblem(".html", "html_tag", ENGLISH, html="<iframe></iframe>", values={"tag": "iframe"})

    def test_checks_go_inside_sections(self):
        block = section(custom(html="<script></script>"))
        expected = says("blocks[1].blocks[0].html", "html_tag", tag="script")
        self.assertExactProblem(report_with(block), expected)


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
