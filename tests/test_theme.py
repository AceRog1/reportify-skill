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
OPTIONAL_TOKENS = {"s3", "s4", "s5", "s6", "group", "categories", "stages"}
CATEGORIES = {"neutral", "teal", "violet", "amber", "green", "blue", "orange", "pink"}
STAGES = {"demo", "measured", "discarded", "pending"}
COLOR = re.compile(r"#[0-9a-f]{6}|rgba\(\d{1,3},\d{1,3},\d{1,3},(0|1|0?\.\d+)\)")


def colors_in(mode):
    for name, value in mode.items():
        if isinstance(value, str):
            yield name, value
        else:
            for kind, swatch in value.items():
                for color in swatch:
                    yield f"{name}.{kind}", color


class ReportifyThemeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.theme = json.loads(THEME.read_text(encoding="utf-8"))
        cls.modes = {"light": cls.theme["light"], "dark": cls.theme["dark"]}

    def test_both_modes_have_every_base_token(self):
        for name, mode in self.modes.items():
            missing = BASE_TOKENS - mode.keys()
            self.assertFalse(missing, f"{name} sin {sorted(missing)}")

    def test_modes_only_use_known_tokens(self):
        for name, mode in self.modes.items():
            unknown = mode.keys() - BASE_TOKENS - OPTIONAL_TOKENS
            self.assertFalse(unknown, f"{name} con {sorted(unknown)}")

    def test_light_and_dark_define_the_same_tokens(self):
        light, dark = self.modes["light"], self.modes["dark"]
        self.assertEqual(light.keys(), dark.keys())

    def test_every_value_is_a_color(self):
        for name, mode in self.modes.items():
            for token, color in colors_in(mode):
                self.assertTrue(COLOR.fullmatch(color), f"{name}.{token} = {color!r}")

    def test_categories_are_pairs_and_stages_are_triples(self):
        for mode in self.modes.values():
            self.assertEqual(mode["categories"].keys(), CATEGORIES)
            self.assertEqual(mode["stages"].keys(), STAGES)
            for swatch in mode["categories"].values():
                self.assertEqual(len(swatch), 2)
            for swatch in mode["stages"].values():
                self.assertEqual(len(swatch), 3)

    def test_series_stop_at_six(self):
        for mode in self.modes.values():
            series = {k for k in mode if re.fullmatch(r"s\d+", k)}
            self.assertEqual(series, {f"s{i}" for i in range(1, 7)})

    def test_status_fills_are_the_same_in_both_modes(self):
        light, dark = self.modes["light"], self.modes["dark"]
        for token in ("good", "warn", "bad"):
            self.assertEqual(light[token], dark[token], token)

    def test_shared_font_and_radius(self):
        self.assertEqual(self.theme["name"], "reportify")
        self.assertEqual(self.theme["font"].keys(), {"body", "mono"})
        self.assertEqual(self.theme["radius"]["tag"], "4px")


if __name__ == "__main__":
    unittest.main()
