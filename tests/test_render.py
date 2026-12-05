import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fmt import decimals_of, number, signed, with_unit
from meaning import blocks_with_paths
from page import render
from texts import text_for
from validate import validate

EXAMPLE = json.loads((ROOT / "examples" / "ds-experiment.json").read_text(encoding="utf-8"))


def copy_of_example():
    return json.loads(json.dumps(EXAMPLE))


def charts_in(report):
    for block in report["blocks"]:
        for inner in [block, *block.get("blocks", [])]:
            if inner["type"] == "chart":
                yield inner


class NumberFormatTest(unittest.TestCase):
    def test_spanish_uses_decimal_comma_and_groups_from_five_digits(self):
        self.assertEqual(number(0.861, "es"), "0,861")
        self.assertEqual(number(3420, "es"), "3420")
        self.assertEqual(number(12345.5, "es", 1), "12.345,5")

    def test_english_uses_decimal_point(self):
        self.assertEqual(number(12345.5, "en", 1), "12,345.5")

    def test_signs(self):
        self.assertEqual(signed(0.05, "es", 2), "+0,05")
        self.assertEqual(signed(-0.061, "es", 3), "−0,061")
        self.assertEqual(signed(0.001, "es", 2), "0,00")

    def test_small_numbers_keep_their_decimals(self):
        self.assertEqual(decimals_of(0.0004, 0.0002), 4)
        self.assertEqual(number(1e-05, "es"), "0,00001")
        self.assertEqual(decimals_of(0.1 + 0.2), 1)

    def test_halves_round_up_like_the_browser(self):
        self.assertEqual(number(40.5, "es", 0), "41")
        self.assertEqual(number(-40.5, "es", 0), "\u221241")

    def test_units(self):
        self.assertEqual(with_unit("58", "s", "es"), "58 s")
        self.assertEqual(with_unit("98,9", "%", "es"), "98,9 %")
        self.assertEqual(with_unit("98.9", "%", "en"), "98.9%")


class RenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = render(EXAMPLE)

    def test_headline_is_the_title_and_the_h1(self):
        headline = EXAMPLE["blocks"][0]["headline"]
        self.assertIn(f"<title>{headline}</title>", self.html)
        self.assertIn(f"<h1>{headline}</h1>", self.html)

    def test_every_chart_has_a_box_and_its_data_table(self):
        charts = list(charts_in(EXAMPLE))
        self.assertGreater(len(charts), 0)
        self.assertEqual(self.html.count('class="chart"'), len(charts))
        self.assertEqual(self.html.count('<details class="data">'), len(charts))

    def test_theme_colors_come_from_the_theme_only(self):
        for name in ("report.css", "report.js", "page.html"):
            source = (ROOT / "templates" / name).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,6}\b|rgba?\(", source), name)
        self.assertIn("--page:#f9f9f7", self.html)
        self.assertIn('[data-theme="dark"]', self.html)

    def test_embedded_data_cannot_close_the_script(self):
        report = copy_of_example()
        next(charts_in(report))["series"][0]["name"] = "</script><b>"
        html = render(report)
        data = html.split('id="report-data">')[1].split("</script>")[0]
        self.assertNotIn("<", data)

    def test_null_chart_values_show_a_dash(self):
        report = copy_of_example()
        next(charts_in(report))["series"][0]["values"][1] = None
        self.assertIn("<td class=\"n\">—</td>", render(report))

    def test_small_kpi_change_is_not_reported_as_equal(self):
        kpi = {"label": "p", "before": 0.0004, "after": 0.0002, "better": "lower"}
        report = {**EXAMPLE, "blocks": [EXAMPLE["blocks"][0], {"type": "kpi-delta", "items": [kpi]}]}
        html = render(report)
        self.assertIn("\u22120,0002 · mejora", html)

    def test_table_column_shares_its_decimals(self):
        rows = [{"f1": 0.8}, {"f1": 0.86}]
        block = {"type": "table", "columns": [{"key": "f1", "label": "F1"}], "rows": rows}
        html = render({**EXAMPLE, "blocks": [EXAMPLE["blocks"][0], block]})
        self.assertIn("<td class=\"n\">0,80</td>", html)

    def test_no_dangling_separator_without_date(self):
        report = {key: value for key, value in EXAMPLE.items() if key != "date"}
        self.assertIn('<span class="where"><b>Informe</b></span>', render(report))

    def test_print_uses_light_colors(self):
        self.assertIn("@media print", self.html)

    def test_english_labels(self):
        report = {**EXAMPLE, "lang": "en"}
        html = render(report)
        self.assertIn("Show the data", html)
        self.assertIn('lang="en"', html)


class ExamplesTest(unittest.TestCase):
    def examples(self):
        for path in sorted((ROOT / "examples").glob("*.json")):
            yield path.name, json.loads(path.read_text(encoding="utf-8"))

    def test_every_example_is_valid_and_renders(self):
        for name, report in self.examples():
            with self.subTest(example=name):
                self.assertEqual(validate(report, text_for(report["lang"])), [])
                self.assertIn("<h1>", render(report))

    def test_tool_evaluation_shows_every_piece(self):
        report = dict(self.examples())["eval-herramientas.json"]
        blocks = [block for _, block in blocks_with_paths(report["blocks"])]
        kinds = {block["type"] for block in blocks}
        charts = {block["chart"] for block in blocks if block["type"] == "chart"}
        custom = {form for block in blocks if block["type"] == "custom" for form in ("option", "html") if form in block}
        self.assertLessEqual({"matrix", "steps", "checks", "code", "views"}, kinds)
        self.assertLessEqual({"dots", "hbar", "before-after", "heatmap"}, charts)
        self.assertEqual(custom, {"option", "html"})
        self.assertEqual(len(report["gaps"]), 2)


if __name__ == "__main__":
    unittest.main()
