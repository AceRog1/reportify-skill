import json
import re
import unittest
from pathlib import Path

from test_validate import SPANISH, report_with, section
from validate import validate

ROOT = Path(__file__).parent.parent
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
BLOCKS = (ROOT / "blocks.md").read_text(encoding="utf-8")
SCHEMA = json.loads((ROOT / "schema" / "report.schema.json").read_text(encoding="utf-8"))
JSON_FENCE = re.compile(r"```json\n(.*?)```", re.DOTALL)
LISTING_LIMIT = 1536
MAX_LINES = 500


def examples(text):
    return [json.loads(source) for source in JSON_FENCE.findall(text)]


def as_report(example):
    if "blocks" in example and "type" not in example:
        return example
    if "type" not in example:
        return report_with(**example)
    if example["type"] == "tldr":
        return {"blocks": [example]}
    if example["type"] == "section":
        return report_with(example)
    return report_with(section(example))


def frontmatter(text):
    head = text.split("---\n")[1]
    return dict(line.split(": ", 1) for line in head.splitlines())


def block_types():
    return [ref["$ref"].rsplit("/", 1)[1] for ref in SCHEMA["$defs"]["block"]["oneOf"]]


class Examples(unittest.TestCase):
    def test_every_example_in_the_docs_is_valid(self):
        for name, text in (("blocks.md", BLOCKS), ("SKILL.md", SKILL)):
            for example in examples(text):
                with self.subTest(file=name, example=json.dumps(example, ensure_ascii=False)[:80]):
                    self.assertEqual(validate(as_report(example), SPANISH), [])


class Coverage(unittest.TestCase):
    def test_every_block_type_has_an_example(self):
        shown = {example.get("type") for example in examples(BLOCKS)}
        self.assertEqual(set(block_types()) - shown, set())

    def test_every_chart_kind_has_an_example(self):
        shown = {example.get("chart") for example in examples(BLOCKS)}
        self.assertEqual(set(SCHEMA["$defs"]["chart"]["properties"]["chart"]["enum"]) - shown, set())

    def test_both_forms_of_custom_and_gaps_have_an_example(self):
        found = examples(BLOCKS)
        self.assertTrue(any("option" in example for example in found))
        self.assertTrue(any("html" in example for example in found))
        self.assertTrue(any("gaps" in example for example in found))

    def test_every_block_type_has_its_heading(self):
        for name in block_types():
            with self.subTest(block=name):
                self.assertIn(f"\n## {name}\n", BLOCKS)


class Skill(unittest.TestCase):
    def test_frontmatter_names_the_skill(self):
        self.assertEqual(frontmatter(SKILL)["name"], "reportify")

    def test_description_fits_in_the_listing(self):
        fields = frontmatter(SKILL)
        self.assertLessEqual(len(fields["description"]) + len(fields["when_to_use"]), LISTING_LIMIT)

    def test_skill_stays_short(self):
        self.assertLessEqual(len(SKILL.splitlines()), MAX_LINES)

    def test_files_named_in_the_skill_exist(self):
        for path in re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w./-]+)", SKILL):
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).exists())


if __name__ == "__main__":
    unittest.main()
