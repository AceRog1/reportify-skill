import json
import re
import subprocess
import unicodedata
from datetime import datetime
from pathlib import Path

FOLDER = ".reportify"
IGNORED = ("REPORT.html", "HISTORY.html", ".reportify/")
DEFAULT_CONFIG = {"lang": "es", "theme": "reportify", "track": False}
SLUG_LIMIT = 40


def find_project(start):
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=start, capture_output=True, text=True
        )
    except OSError:
        return Path(start).resolve(), False
    if result.returncode != 0:
        return Path(start).resolve(), False
    return Path(result.stdout.strip()), True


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


def ensure_gitignore(root, in_git, track):
    if track or not in_git:
        return []
    path = root / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    missing = [entry for entry in IGNORED if entry not in text.splitlines()]
    if not missing:
        return []
    if text and not text.endswith("\n"):
        text += "\n"
    if text:
        text += "\n"
    path.write_text(text + "# reportify\n" + "\n".join(missing) + "\n", encoding="utf-8")
    return missing


class Archive:
    def __init__(self, root):
        self.root = Path(root)
        self.folder = self.root / FOLDER
        self.reports = self.folder / "reports"
        self.ledger = self.folder / "ledger.jsonl"
        self.config_path = self.folder / "config.json"

    def init(self):
        self.reports.mkdir(parents=True, exist_ok=True)
        if not self.config_path.exists():
            self.config_path.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n", encoding="utf-8")

    def config(self):
        saved = json.loads(self.config_path.read_text(encoding="utf-8")) if self.config_path.exists() else {}
        return {**DEFAULT_CONFIG, **saved}

    def entries(self):
        if not self.ledger.exists():
            return []
        lines = self.ledger.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def save_entries(self, entries):
        lines = [json.dumps(entry, ensure_ascii=False) for entry in entries]
        self.ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def describe(self, report, theme):
        headline = next(block["headline"] for block in report["blocks"] if block["type"] == "tldr")
        return {
            "date": report["date"],
            "created": datetime.now().isoformat(timespec="seconds"),
            "headline": headline,
            "project": report.get("project"),
            "kind": report.get("kind", "change"),
            "lang": report["lang"],
            "theme": theme,
        }

    def entry(self, n, report, theme):
        details = self.describe(report, theme)
        slug = slugify(report.get("slug") or details["headline"])
        return {"n": n, "id": f"{n:04d}-{report['date']}-{slug}", **details}

    def move(self, old, new):
        if old["id"] != new["id"] and self.folder_of(old).exists():
            self.folder_of(old).rename(self.folder_of(new))

    def folder_of(self, entry):
        return self.reports / entry["id"]

    def save_report(self, entry, report):
        folder = self.folder_of(entry)
        folder.mkdir(parents=True, exist_ok=True)
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        (folder / "report.json").write_text(text, encoding="utf-8")

    def load_report(self, entry):
        return json.loads((self.folder_of(entry) / "report.json").read_text(encoding="utf-8"))


def nav_for(entries, index, from_root):
    def link(entry):
        if from_root:
            href = f"{FOLDER}/reports/{entry['id']}/report.html"
        else:
            href = f"../{entry['id']}/report.html"
        return {"label": version_label(entry), "href": href}

    previous = link(entries[index - 1]) if index > 0 else None
    following = link(entries[index + 1]) if index + 1 < len(entries) else None
    return {"version": version_label(entries[index]), "prev": previous, "next": following}
