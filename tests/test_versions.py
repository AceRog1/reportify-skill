import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from reportify import publish
from versions import Archive, find_project, slugify

CLI = ROOT / "scripts" / "reportify.py"
SPANISH = json.loads((ROOT / "examples" / "ds-experiment.json").read_text(encoding="utf-8"))
ENGLISH = json.loads((ROOT / "examples" / "swe-backend.json").read_text(encoding="utf-8"))


def minimal(headline, **fields):
    return {**fields, "blocks": [{"type": "tldr", "headline": headline}]}


class ProjectCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.archive = Archive(self.root)

    def make_git_repo(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)

    def publish(self, report, in_git=False, **options):
        return publish(report, self.root, in_git, **options)

    def html_of(self, entry):
        return (self.archive.folder_of(entry) / "report.html").read_text(encoding="utf-8")

    def root_html(self):
        return (self.root / "REPORT.html").read_text(encoding="utf-8")


class PublishTest(ProjectCase):
    def test_first_version_creates_the_archive(self):
        entry, _ = self.publish(SPANISH)
        self.assertEqual(entry["n"], 1)
        self.assertTrue((self.root / "REPORT.html").exists())
        self.assertTrue((self.archive.folder_of(entry) / "report.json").exists())
        self.assertTrue((self.archive.folder_of(entry) / "report.html").exists())
        self.assertEqual(self.archive.config()["theme"], "reportify")
        self.assertEqual(len(self.archive.entries()), 1)

    def test_folder_name_has_number_date_and_slug(self):
        entry, _ = self.publish(minimal("Caché de productos", date="2026-12-04"))
        self.assertEqual(entry["id"], "0001-2026-12-04-cache-de-productos")

    def test_explicit_slug_wins(self):
        entry, _ = self.publish(minimal("Algo largo", date="2026-12-04", slug="tuning-lr"))
        self.assertEqual(entry["id"], "0001-2026-12-04-tuning-lr")

    def test_missing_date_and_language_are_filled_in(self):
        entry, _ = self.publish(minimal("Sin fecha"))
        saved = self.archive.load_report(entry)
        self.assertEqual(saved["date"], date.today().isoformat())
        self.assertEqual(saved["lang"], "es")

    def test_ledger_describes_each_version(self):
        self.publish(SPANISH)
        entry = self.archive.entries()[0]
        self.assertEqual(entry["headline"], SPANISH["blocks"][0]["headline"])
        self.assertEqual(entry["project"], "modelo-churn")
        self.assertEqual(entry["theme"], "reportify")


class NavigatorTest(ProjectCase):
    def test_root_report_links_back_to_the_previous_version(self):
        first, _ = self.publish(SPANISH)
        self.publish(ENGLISH)
        self.assertIn(f'href=".reportify/reports/{first["id"]}/report.html"', self.root_html())
        self.assertIn('class="version next" aria-disabled="true"', self.root_html())

    def test_previous_version_gets_a_link_to_the_new_one(self):
        first, _ = self.publish(SPANISH)
        second, _ = self.publish(ENGLISH)
        self.assertIn(f'href="../{second["id"]}/report.html"', self.html_of(first))
        self.assertIn(f'href="../{first["id"]}/report.html"', self.html_of(second))

    def test_version_label_is_shown(self):
        self.publish(SPANISH)
        self.publish(ENGLISH)
        self.assertIn("v0002", self.root_html())

    def test_an_old_report_that_no_longer_validates_is_left_alone(self):
        first, _ = self.publish(SPANISH)
        before = self.html_of(first)
        (self.archive.folder_of(first) / "report.json").write_text('{"blocks": []}', encoding="utf-8")
        self.publish(ENGLISH)
        self.assertEqual(self.html_of(first), before)


class ReplaceTest(ProjectCase):
    def test_replace_keeps_the_number(self):
        self.publish(SPANISH)
        entry, _ = self.publish(ENGLISH, replace=True)
        self.assertEqual(entry["n"], 1)
        self.assertEqual(len(self.archive.entries()), 1)

    def test_replace_renames_the_folder_and_updates_the_link(self):
        first, _ = self.publish(minimal("Uno", date="2026-12-04"))
        old, _ = self.publish(minimal("Dos", date="2026-12-04"))
        new, _ = self.publish(minimal("Dos corregido", date="2026-12-04"), replace=True)
        self.assertFalse(self.archive.folder_of(old).exists())
        self.assertTrue(self.archive.folder_of(new).exists())
        self.assertIn(f'href="../{new["id"]}/report.html"', self.html_of(first))

    def test_replace_without_versions_creates_the_first(self):
        entry, _ = self.publish(SPANISH, replace=True)
        self.assertEqual(entry["n"], 1)


class GitignoreTest(ProjectCase):
    def test_git_projects_ignore_the_reports(self):
        self.make_git_repo()
        _, ignored = self.publish(SPANISH, in_git=True)
        self.assertEqual(ignored, ["REPORT.html", "HISTORY.html", ".reportify/"])
        self.assertIn(".reportify/", (self.root / ".gitignore").read_text(encoding="utf-8").splitlines())

    def test_existing_rules_are_kept_and_nothing_is_repeated(self):
        self.make_git_repo()
        (self.root / ".gitignore").write_text("node_modules/", encoding="utf-8")
        self.publish(SPANISH, in_git=True)
        _, ignored = self.publish(ENGLISH, in_git=True)
        lines = (self.root / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertEqual(ignored, [])
        self.assertEqual(lines[0], "node_modules/")
        self.assertEqual(lines.count(".reportify/"), 1)

    def test_projects_without_git_get_no_gitignore(self):
        _, ignored = self.publish(SPANISH, in_git=False)
        self.assertEqual(ignored, [])
        self.assertFalse((self.root / ".gitignore").exists())

    def test_track_keeps_reports_in_git(self):
        self.make_git_repo()
        self.archive.init()
        self.archive.config_path.write_text('{"track": true}', encoding="utf-8")
        _, ignored = self.publish(SPANISH, in_git=True)
        self.assertEqual(ignored, [])


class ProjectRootTest(ProjectCase):
    def test_a_subfolder_of_a_git_repo_publishes_at_the_top(self):
        self.make_git_repo()
        inner = self.root / "src" / "app"
        inner.mkdir(parents=True)
        self.assertEqual(find_project(inner), (self.root, True))

    def test_outside_git_the_folder_itself_is_the_project(self):
        self.assertEqual(find_project(self.root), (self.root, False))


class SlugTest(unittest.TestCase):
    def test_accents_and_symbols_are_dropped(self):
        self.assertEqual(slugify("Caché: ¡p95 baja a 120 ms!"), "cache-p95-baja-a-120-ms")

    def test_long_headlines_are_cut_at_a_word(self):
        slug = slugify("uno dos tres cuatro cinco seis siete ocho nueve diez once")
        self.assertLessEqual(len(slug), 40)
        self.assertFalse(slug.endswith("-"))

    def test_empty_slug_has_a_fallback(self):
        self.assertEqual(slugify("¡¿?!"), "report")


class CliPublishTest(ProjectCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True)

    def write(self, report):
        path = self.root / "report.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        return path

    def test_render_publishes_into_the_project(self):
        result = self.run_cli("render", self.write(SPANISH), "--project", self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("v0001", result.stdout)
        self.assertTrue((self.root / "REPORT.html").exists())

    def test_invalid_report_creates_nothing(self):
        result = self.run_cli("render", self.write({"blocks": []}), "--project", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertFalse((self.root / ".reportify").exists())

    def test_unknown_theme_is_refused(self):
        result = self.run_cli("render", self.write(SPANISH), "--project", self.root, "--theme", "nope")
        self.assertEqual(result.returncode, 1)
        self.assertIn("reportify", result.stderr)
        self.assertFalse((self.root / "REPORT.html").exists())

    def test_init_prepares_the_archive(self):
        result = self.run_cli("init", "--project", self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / ".reportify" / "config.json").exists())


if __name__ == "__main__":
    unittest.main()
