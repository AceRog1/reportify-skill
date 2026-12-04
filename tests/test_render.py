import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fmt import number, signed, with_unit
from reportify import render

EXAMPLE = json.loads((ROOT / "examples" / "ds-experiment.json").read_text())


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
        charts = [b for b in EXAMPLE["blocks"] if b["type"] == "chart"]
        self.assertEqual(self.html.count('class="chart"'), len(charts))
        self.assertEqual(self.html.count('<details class="data">'), len(charts))

    def test_theme_colors_come_from_the_theme_only(self):
        for name in ("report.css", "report.js", "page.html"):
            source = (ROOT / "templates" / name).read_text()
            self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,6}\b|rgba?\(", source), name)
        self.assertIn("--page:#f9f9f7", self.html)
        self.assertIn('[data-theme="dark"]', self.html)

    def test_embedded_data_cannot_close_the_script(self):
        report = json.loads(json.dumps(EXAMPLE))
        report["blocks"][2]["series"][0]["name"] = "</script><b>"
        html = render(report)
        data = html.split('id="report-data">')[1].split("</script>")[0]
        self.assertNotIn("<", data)

    def test_english_labels(self):
        report = {**EXAMPLE, "lang": "en"}
        html = render(report)
        self.assertIn("Show the data", html)
        self.assertIn('lang="en"', html)


if __name__ == "__main__":
    unittest.main()
