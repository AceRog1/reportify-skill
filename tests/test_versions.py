import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from publish import publish
from versions import Archive, ArchiveError, find_project, slugify

CLI = ROOT / "scripts" / "reportify.py"
SPANISH = json.loads((ROOT / "examples" / "ds-experiment.json").read_text(encoding="utf-8"))
ENGLISH = json.loads((ROOT / "examples" / "swe-backend.json").read_text(encoding="utf-8"))
ANCHORED = ["/REPORT.html", "/HISTORY.html", "/.reportify/"]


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

    def gitignore_lines(self):
        return (self.root / ".gitignore").read_text(encoding="utf-8").splitlines()

    def write_config(self, text):
        self.archive.init()
        self.archive.config_path.write_text(text, encoding="utf-8")


class PublishTest(ProjectCase):
    def test_first_version_creates_the_archive(self):
        entry = self.publish(SPANISH).entry
        self.assertEqual(entry["n"], 1)
        self.assertTrue((self.root / "REPORT.html").exists())
        self.assertTrue((self.archive.folder_of(entry) / "report.json").exists())
        self.assertTrue((self.archive.folder_of(entry) / "report.html").exists())
        self.assertEqual(len(self.archive.entries()), 1)

    def test_folder_name_has_number_date_and_slug(self):
        entry = self.publish(minimal("Caché de productos", date="2026-12-04")).entry
        self.assertEqual(entry["id"], "0001-2026-12-04-cache-de-productos")

    def test_explicit_slug_wins(self):
        entry = self.publish(minimal("Algo largo", date="2026-12-04", slug="tuning-lr")).entry
        self.assertEqual(entry["id"], "0001-2026-12-04-tuning-lr")

    def test_missing_date_and_language_are_filled_in(self):
        entry = self.publish(minimal("Sin fecha")).entry
        saved = self.archive.load_report(entry)
        self.assertEqual(saved["date"], date.today().isoformat())
        self.assertEqual(saved["lang"], "es")

    def test_the_first_report_sets_the_project_language(self):
        self.publish(ENGLISH)
        self.assertEqual(self.archive.config()["lang"], "en")

    def test_ledger_describes_each_version(self):
        entry = self.publish(SPANISH).entry
        self.assertEqual(entry["format"], 1)
        self.assertEqual(entry["headline"], SPANISH["blocks"][0]["headline"])
        self.assertEqual(entry["project"], "modelo-churn")
        self.assertEqual(entry["theme"], "reportify")
        self.assertIsNone(entry["git"])

    def test_git_projects_record_the_commit(self):
        self.make_git_repo()
        entry = self.publish(SPANISH, in_git=True).entry
        self.assertEqual(set(entry["git"]), {"commit", "branch", "dirty"})

    def test_reportify_files_do_not_make_the_tree_dirty(self):
        self.make_git_repo()
        self.publish(SPANISH, in_git=True)
        self.assertFalse(self.publish(ENGLISH, in_git=True).entry["git"]["dirty"])

    def test_other_changes_make_the_tree_dirty(self):
        self.make_git_repo()
        (self.root / "model.py").write_text("x = 1\n", encoding="utf-8")
        self.assertTrue(self.publish(SPANISH, in_git=True).entry["git"]["dirty"])

    def test_publishing_the_same_report_twice_is_noticed(self):
        self.publish(SPANISH)
        notices = self.publish(SPANISH).notices
        self.assertIn(("same_as_last", {"version": "v0001"}), notices)


class NavigatorTest(ProjectCase):
    def test_root_report_links_back_to_the_previous_version(self):
        first = self.publish(SPANISH).entry
        self.publish(ENGLISH)
        self.assertIn(f'href=".reportify/reports/{first["id"]}/report.html"', self.root_html())
        self.assertIn('class="version next" aria-disabled="true"', self.root_html())

    def test_previous_version_gets_a_link_to_the_new_one(self):
        first = self.publish(SPANISH).entry
        second = self.publish(ENGLISH).entry
        self.assertIn(f'href="../{second["id"]}/report.html"', self.html_of(first))
        self.assertIn(f'href="../{first["id"]}/report.html"', self.html_of(second))

    def test_version_label_is_shown(self):
        self.publish(SPANISH)
        self.publish(ENGLISH)
        self.assertIn("v0002", self.root_html())

    def test_an_old_report_that_no_longer_validates_is_left_alone(self):
        first = self.publish(SPANISH).entry
        before = self.html_of(first)
        (self.archive.folder_of(first) / "report.json").write_text('{"blocks": []}', encoding="utf-8")
        notices = self.publish(ENGLISH).notices
        self.assertEqual(self.html_of(first), before)
        self.assertIn(("stale_link", {"version": "v0001"}), notices)


class DamagedArchiveTest(ProjectCase):
    def test_a_deleted_ledger_does_not_overwrite_old_versions(self):
        first = self.publish(minimal("Uno", date="2026-12-04")).entry
        self.archive.ledger.unlink()
        second = self.publish(minimal("Uno", date="2026-12-04")).entry
        self.assertEqual(second["n"], 2)
        self.assertTrue(self.archive.folder_of(first).exists())

    def test_a_deleted_version_folder_does_not_block_publishing(self):
        first = self.publish(SPANISH).entry
        for path in self.archive.folder_of(first).iterdir():
            path.unlink()
        self.archive.folder_of(first).rmdir()
        publication = self.publish(ENGLISH)
        self.assertEqual(publication.entry["n"], 2)
        self.assertIn(("stale_link", {"version": "v0001"}), publication.notices)

    def test_a_broken_ledger_line_is_reported(self):
        self.publish(SPANISH)
        with self.archive.ledger.open("a", encoding="utf-8") as ledger:
            ledger.write("{roto\n")
        with self.assertRaises(ArchiveError) as caught:
            self.publish(ENGLISH)
        self.assertEqual(caught.exception.key, "bad_ledger")
        self.assertEqual(caught.exception.values["line"], 2)

    def test_blank_ledger_lines_are_ignored(self):
        self.publish(SPANISH)
        with self.archive.ledger.open("a", encoding="utf-8") as ledger:
            ledger.write("\n\n")
        self.assertEqual(self.publish(ENGLISH).entry["n"], 2)

    def test_a_ledger_line_that_is_not_an_entry_is_reported(self):
        for line in ("null", "{}", '{"n": "1", "id": "x"}'):
            with self.subTest(line=line):
                self.archive.init()
                self.archive.ledger.write_text(line + "\n", encoding="utf-8")
                with self.assertRaises(ArchiveError) as caught:
                    self.publish(SPANISH)
                self.assertEqual(caught.exception.key, "bad_ledger")


class ConfigTest(ProjectCase):
    def assertRefused(self, config, message):
        self.write_config(config)
        with self.assertRaises(ArchiveError) as caught:
            self.publish(minimal("Uno"))
        self.assertEqual(caught.exception.key, message)
        self.assertFalse((self.root / "REPORT.html").exists())

    def test_broken_json(self):
        self.assertRefused('{"lang": "es",}', "bad_config_json")

    def test_not_an_object(self):
        self.assertRefused("[]", "bad_config_object")

    def test_unknown_language(self):
        self.assertRefused('{"lang": "fr"}', "bad_config_lang")

    def test_unknown_theme(self):
        self.assertRefused('{"theme": "nope"}', "bad_config_theme")

    def test_track_as_text(self):
        self.assertRefused('{"track": "false"}', "bad_config_track")

    def test_config_in_another_encoding(self):
        self.archive.init()
        self.archive.config_path.write_bytes('{"lang": "año"}'.encode("latin-1"))
        with self.assertRaises(ArchiveError) as caught:
            self.publish(minimal("Uno"))
        self.assertEqual(caught.exception.key, "not_utf8")

    def test_config_language_fills_reports_without_one(self):
        self.write_config('{"lang": "en"}')
        entry = self.publish(minimal("One")).entry
        self.assertEqual(self.archive.load_report(entry)["lang"], "en")


class ReplaceTest(ProjectCase):
    def test_replace_keeps_the_number_and_the_creation_time(self):
        first = self.publish(SPANISH).entry
        entry = self.publish(ENGLISH, replace=True).entry
        self.assertEqual(entry["n"], 1)
        self.assertEqual(entry["created"], first["created"])
        self.assertIn("updated", entry)
        self.assertEqual(len(self.archive.entries()), 1)

    def test_replace_renames_the_folder_and_updates_the_link(self):
        first = self.publish(minimal("Uno", date="2026-12-04")).entry
        old = self.publish(minimal("Dos", date="2026-12-04")).entry
        new = self.publish(minimal("Dos corregido", date="2026-12-04"), replace=True).entry
        self.assertFalse(self.archive.folder_of(old).exists())
        self.assertTrue(self.archive.folder_of(new).exists())
        self.assertIn(f'href="../{new["id"]}/report.html"', self.html_of(first))

    def test_replace_refuses_to_merge_into_another_folder(self):
        self.publish(minimal("Uno", date="2026-12-04"))
        (self.archive.reports / "0001-2026-12-04-otro").mkdir()
        (self.archive.reports / "0001-2026-12-04-otro" / "nota.txt").write_text("x", encoding="utf-8")
        with self.assertRaises(ArchiveError) as caught:
            self.publish(minimal("Otro", date="2026-12-04"), replace=True)
        self.assertEqual(caught.exception.key, "folder_taken")

    def test_replace_without_versions_creates_the_first(self):
        self.assertEqual(self.publish(SPANISH, replace=True).entry["n"], 1)


class RootReportTest(ProjectCase):
    def test_a_report_html_that_reportify_did_not_write_is_kept(self):
        (self.root / "REPORT.html").write_text("<h1>Mío</h1>", encoding="utf-8")
        with self.assertRaises(ArchiveError) as caught:
            self.publish(SPANISH)
        self.assertEqual(caught.exception.key, "foreign_report")
        self.assertEqual((self.root / "REPORT.html").read_text(encoding="utf-8"), "<h1>Mío</h1>")

    def test_reportify_overwrites_its_own_report(self):
        self.publish(SPANISH)
        self.publish(ENGLISH)
        self.assertIn("Caching product lookups", self.root_html())


class GitignoreTest(ProjectCase):
    def test_git_projects_ignore_the_reports_at_the_root_only(self):
        self.make_git_repo()
        ignored = self.publish(SPANISH, in_git=True).ignored
        self.assertEqual(ignored, ANCHORED)
        self.assertEqual(self.gitignore_lines(), ["# reportify", *ANCHORED])

    def test_existing_rules_are_kept_and_nothing_is_repeated(self):
        self.make_git_repo()
        (self.root / ".gitignore").write_text("node_modules/", encoding="utf-8")
        self.publish(SPANISH, in_git=True)
        ignored = self.publish(ENGLISH, in_git=True).ignored
        self.assertEqual(ignored, [])
        self.assertEqual(self.gitignore_lines(), ["node_modules/", "", "# reportify", *ANCHORED])

    def test_equivalent_rules_count_as_present(self):
        self.make_git_repo()
        (self.root / ".gitignore").write_text("REPORT.html\n.reportify\n", encoding="utf-8")
        self.assertEqual(self.publish(SPANISH, in_git=True).ignored, ["/HISTORY.html"])

    def test_a_folder_only_rule_does_not_cover_a_file(self):
        self.make_git_repo()
        (self.root / ".gitignore").write_text("HISTORY.html/\n", encoding="utf-8")
        self.assertIn("/HISTORY.html", self.publish(SPANISH, in_git=True).ignored)

    def test_lines_the_user_removed_are_not_added_back(self):
        self.make_git_repo()
        self.publish(SPANISH, in_git=True)
        (self.root / ".gitignore").write_text("# reportify\n/.reportify/\n", encoding="utf-8")
        self.publish(ENGLISH, in_git=True)
        self.assertEqual(self.gitignore_lines(), ["# reportify", "/.reportify/"])

    def test_a_gitignore_in_another_encoding_is_kept_intact(self):
        self.make_git_repo()
        original = "año/\n".encode("latin-1")
        (self.root / ".gitignore").write_bytes(original)
        self.publish(SPANISH, in_git=True)
        self.assertTrue((self.root / ".gitignore").read_bytes().startswith(original))

    def test_projects_without_git_get_no_gitignore(self):
        self.assertEqual(self.publish(SPANISH, in_git=False).ignored, [])
        self.assertFalse((self.root / ".gitignore").exists())

    def test_track_keeps_reports_in_git(self):
        self.make_git_repo()
        self.write_config('{"track": true}')
        self.assertEqual(self.publish(SPANISH, in_git=True).ignored, [])


class ProjectRootTest(ProjectCase):
    def test_a_subfolder_of_a_git_repo_publishes_at_the_top(self):
        self.make_git_repo()
        inner = self.root / "src" / "app"
        inner.mkdir(parents=True)
        self.assertEqual(find_project(inner), (self.root, True))

    def test_an_existing_archive_below_the_top_wins(self):
        self.make_git_repo()
        package = self.root / "packages" / "a"
        (package / ".reportify").mkdir(parents=True)
        (package / "src").mkdir()
        self.assertEqual(find_project(package / "src"), (package, True))

    def test_an_explicit_project_is_used_as_given(self):
        self.make_git_repo()
        package = self.root / "packages" / "a"
        package.mkdir(parents=True)
        self.assertEqual(find_project(package, explicit=True), (package, True))

    def test_outside_git_the_folder_itself_is_the_project(self):
        self.assertEqual(find_project(self.root), (self.root, False))

    def test_outside_git_an_archive_higher_up_is_not_used(self):
        (self.root / ".reportify").mkdir()
        inner = self.root / "docs" / "proyecto"
        inner.mkdir(parents=True)
        self.assertEqual(find_project(inner), (inner, False))

    def test_a_missing_folder_is_refused(self):
        with self.assertRaises(ArchiveError) as caught:
            find_project(self.root / "no-existe")
        self.assertEqual(caught.exception.key, "bad_project")

    def test_a_folder_name_ending_in_a_space_is_kept(self):
        spaced = self.root / "proyecto "
        spaced.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=spaced, check=True)
        self.assertEqual(find_project(spaced), (spaced, True))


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

    def test_problems_are_explained_without_traceback(self):
        self.write_config("[]")
        result = self.run_cli("render", self.write(SPANISH), "--project", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("config.json", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_a_missing_project_folder_is_explained(self):
        result = self.run_cli("render", self.write(SPANISH), "--project", self.root / "proyeto")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse((self.root / "proyeto").exists())

    def test_standalone_output_cannot_be_mixed_with_versioning(self):
        result = self.run_cli("render", self.write(SPANISH), "-o", self.root / "x.html", "--replace")
        self.assertEqual(result.returncode, 1)
        self.assertFalse((self.root / "x.html").exists())

    def test_init_prepares_the_archive(self):
        result = self.run_cli("init", "--project", self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / ".reportify" / "config.json").exists())


if __name__ == "__main__":
    unittest.main()
