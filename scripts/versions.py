import json
import os
import re
import subprocess
import unicodedata
from datetime import datetime
from pathlib import Path

from texts import LANGS
from theme import available_themes

FOLDER = ".reportify"
GITIGNORE_HEADER = "# reportify"
IGNORED = ("/REPORT.html", "/HISTORY.html", "/.reportify/")
DEFAULT_CONFIG = {"lang": "es", "theme": "reportify", "track": False}
LEDGER_FORMAT = 1
SLUG_LIMIT = 40
NUMBERED_FOLDER = re.compile(r"(\d{4,})-")


OWN_PATHS = ("REPORT.html", "HISTORY.html", FOLDER, ".gitignore")


class ArchiveError(Exception):
    def __init__(self, key, **values):
        super().__init__(key)
        self.key = key
        self.values = values


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def write_atomic(path, text):
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(text, encoding="utf-8", errors="replace")
        os.replace(temporary, path)
    except OSError as error:
        raise OSError(error.errno, error.strerror, str(path)) from error


def run_git(folder, *args):
    try:
        result = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True)
    except OSError:
        return None
    return result.stdout.rstrip("\n") if result.returncode == 0 else None


def find_project(start, explicit=False):
    start = Path(start).resolve()
    if not start.is_dir():
        raise ArchiveError("bad_project", path=start)
    top = run_git(start, "rev-parse", "--show-toplevel")
    in_git = top is not None
    if explicit or not in_git:
        return start, in_git
    top = Path(top)
    for folder in (start, *start.parents):
        if folder != Path.home() and (folder / FOLDER).is_dir():
            return folder, True
        if folder == top:
            break
    return (start if top == Path.home() else top), True


def git_state(root):
    commit = run_git(root, "rev-parse", "HEAD")
    branch = run_git(root, "rev-parse", "--abbrev-ref", "HEAD")
    exclusions = [f":(exclude){path}" for path in OWN_PATHS]
    changes = run_git(root, "status", "--porcelain", "--", ".", *exclusions)
    return {"commit": commit, "branch": branch, "dirty": bool(changes)}


def slugify(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = ""
    for word in re.findall(r"[a-z0-9]+", plain.lower()):
        longer = f"{slug}-{word}" if slug else word
        if len(longer) > SLUG_LIMIT:
            break
        slug = longer
    return slug or "report"


def version_label(entry):
    return f"v{entry['n']:04d}"


def href(entry, from_root):
    if from_root:
        return f"{FOLDER}/reports/{entry['id']}/report.html"
    return f"../{entry['id']}/report.html"


def nav_for(entries, index, from_root):
    def link(entry):
        return {"label": version_label(entry), "href": href(entry, from_root)}

    previous = link(entries[index - 1]) if index > 0 else None
    following = link(entries[index + 1]) if index + 1 < len(entries) else None
    return {"version": version_label(entries[index]), "prev": previous, "next": following}


def covers(line, entry):
    rule = line.strip().lstrip("/")
    wanted = entry.lstrip("/")
    return rule == wanted or (wanted.endswith("/") and rule == wanted.rstrip("/"))


def ensure_gitignore(root, in_git, track):
    if track or not in_git:
        return []
    path = root / ".gitignore"
    content = path.read_bytes() if path.exists() else b""
    lines = [line.strip() for line in content.decode("utf-8", errors="replace").splitlines()]
    if GITIGNORE_HEADER in lines:
        return []
    missing = [entry for entry in IGNORED if not any(covers(line, entry) for line in lines)]
    if not missing:
        return []
    separator = b"\n" if content and not content.endswith(b"\n") else b""
    spacer = b"\n" if content else b""
    block = "\n".join([GITIGNORE_HEADER, *missing]) + "\n"
    with path.open("ab") as file:
        file.write(separator + spacer + block.encode("utf-8"))
    return missing


def is_entry(value):
    return isinstance(value, dict) and isinstance(value.get("n"), int) and isinstance(value.get("id"), str)


class Archive:
    def __init__(self, root):
        self.root = Path(root)
        self.folder = self.root / FOLDER
        self.reports = self.folder / "reports"
        self.ledger = self.folder / "ledger.jsonl"
        self.config_path = self.folder / "config.json"

    def init(self, lang=None):
        self.reports.mkdir(parents=True, exist_ok=True)
        if not self.config_path.exists():
            config = {**DEFAULT_CONFIG, "lang": lang if lang in LANGS else DEFAULT_CONFIG["lang"]}
            write_atomic(self.config_path, json.dumps(config, indent=2) + "\n")

    def config(self):
        if not self.config_path.exists():
            return dict(DEFAULT_CONFIG)
        try:
            saved = json.loads(self.config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ArchiveError("bad_config_json", path=self.config_path, line=error.lineno)
        except UnicodeDecodeError:
            raise ArchiveError("not_utf8", path=self.config_path)
        if not isinstance(saved, dict):
            raise ArchiveError("bad_config_object", path=self.config_path)
        config = {**DEFAULT_CONFIG, **saved}
        self.check_config(config)
        return config

    def check_config(self, config):
        themes = available_themes()
        if config["lang"] not in LANGS:
            raise ArchiveError("bad_config_lang", path=self.config_path, value=config["lang"])
        if config["theme"] not in themes:
            options = ", ".join(themes)
            raise ArchiveError("bad_config_theme", path=self.config_path, value=config["theme"], options=options)
        if not isinstance(config["track"], bool):
            raise ArchiveError("bad_config_track", path=self.config_path)

    def entries(self):
        if not self.ledger.exists():
            return []
        entries = []
        for number, line in enumerate(self.ledger.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                entry = None
            if not is_entry(entry):
                raise ArchiveError("bad_ledger", path=self.ledger, line=number)
            entries.append(entry)
        return entries

    def save_entries(self, entries):
        lines = [json.dumps(entry, ensure_ascii=False) for entry in entries]
        write_atomic(self.ledger, "\n".join(lines) + "\n")

    def next_number(self, entries):
        numbers = [entry["n"] for entry in entries]
        if self.reports.is_dir():
            for folder in self.reports.iterdir():
                match = NUMBERED_FOLDER.match(folder.name)
                if match:
                    numbers.append(int(match.group(1)))
        return max(numbers, default=0) + 1

    def new_entry(self, n, report, theme, git, replaced=None):
        headline = next(block["headline"] for block in report["blocks"] if block["type"] == "tldr")
        slug = slugify(report.get("slug") or headline)
        entry = {
            "format": LEDGER_FORMAT,
            "n": n,
            "id": f"{n:04d}-{report['date']}-{slug}",
            "date": report["date"],
            "created": (replaced or {}).get("created") or now(),
            "headline": headline,
            "project": report.get("project"),
            "kind": report.get("kind", "change"),
            "lang": report["lang"],
            "theme": theme,
            "git": git,
        }
        if replaced:
            entry["updated"] = now()
        return entry

    def folder_of(self, entry):
        return self.reports / entry["id"]

    def move(self, old, new):
        if old["id"] == new["id"]:
            return
        if self.folder_of(new).exists():
            raise ArchiveError("folder_taken", path=self.folder_of(new))
        if self.folder_of(old).exists():
            self.folder_of(old).rename(self.folder_of(new))

    def save_report(self, entry, report, html):
        folder = self.folder_of(entry)
        folder.mkdir(parents=True, exist_ok=True)
        write_atomic(folder / "report.json", json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        write_atomic(folder / "report.html", html)

    def save_html(self, entry, html):
        write_atomic(self.folder_of(entry) / "report.html", html)

    def load_report(self, entry):
        path = self.folder_of(entry) / "report.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
