import json
import re
import unittest
from pathlib import Path

THEME = Path(__file__).parent.parent / "themes" / "reportify" / "theme.json"

BASE_TOKENS = {
    "page", "surface", "wash", "ink", "ink2", "muted",
    "grid", "axis", "ring", "edge",
    "s1", "s2", "oth", "heat",
    "good", "warn", "bad", "oktext", "warntext", "badtext",
}
STAGES = {"demo", "measured", "discarded", "pending"}
COLOR = re.compile(r"^(#[0-9a-f]{6}|rgba\(\d{1,3},\d{1,3},\d{1,3},(0|1|0?\.\d+)\))$")


def colors_in(mode):
    for name, value in mode.items():
        if isinstance(value, str):
            yield name, value
        else:
            for group, swatch in value.items():
                for color in swatch:
                    yield f"{name}.{group}", color


class ReportifyThemeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.theme = json.loads(THEME.read_text())

    def test_both_modes_have_every_base_token(self):
        for mode in ("light", "dark"):
            missing = BASE_TOKENS - self.theme[mode].keys()
            self.assertFalse(missing, f"{mode} sin {sorted(missing)}")

    def test_light_and_dark_define_the_same_tokens(self):
        light, dark = self.theme["light"], self.theme["dark"]
        self.assertEqual(light.keys(), dark.keys())
        for group in ("categories", "stages"):
            self.assertEqual(light[group].keys(), dark[group].keys())

    def test_every_value_is_a_color(self):
        for mode in ("light", "dark"):
            for name, color in colors_in(self.theme[mode]):
                self.assertRegex(color, COLOR, f"{mode}.{name}")

    def test_categories_are_pairs_and_stages_are_triples(self):
        for mode in ("light", "dark"):
            for swatch in self.theme[mode]["categories"].values():
                self.assertEqual(len(swatch), 2)
            self.assertEqual(self.theme[mode]["stages"].keys(), STAGES)
            for swatch in self.theme[mode]["stages"].values():
                self.assertEqual(len(swatch), 3)

    def test_series_stop_at_six(self):
        for mode in ("light", "dark"):
            series = {k for k in self.theme[mode] if re.fullmatch(r"s\d+", k)}
            self.assertEqual(series, {f"s{i}" for i in range(1, 7)})

    def test_shared_font_and_radius(self):
        self.assertEqual(self.theme["font"].keys(), {"body", "mono"})
        self.assertEqual(self.theme["radius"]["tag"], "4px")


if __name__ == "__main__":
    unittest.main()
