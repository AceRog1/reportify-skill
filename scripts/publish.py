from dataclasses import dataclass, field
from datetime import date

from page import GENERATOR, render
from texts import language, text_for
from theme import available_themes
from validate import validate
from versions import Archive, ArchiveError, ensure_gitignore, git_state, nav_for, version_label, write_atomic


@dataclass
class Publication:
    entry: dict
    ignored: list = field(default_factory=list)
    notices: list = field(default_factory=list)


def stop_if_foreign_report(root):
    path = root / "REPORT.html"
    if path.exists() and GENERATOR not in path.read_text(encoding="utf-8", errors="replace"):
        raise ArchiveError("foreign_report", path=path)


def can_render(report, theme):
    if report is None or theme not in available_themes():
        return False
    return not validate(report, text_for(language(report)))


def refresh_version(archive, entries, index, notices):
    entry = entries[index]
    report = archive.load_report(entry)
    if not can_render(report, entry.get("theme")):
        notices.append(("stale_link", {"version": version_label(entry)}))
        return
    archive.save_html(entry, render(report, entry["theme"], nav_for(entries, index, from_root=False)))


def publish(report, root, in_git, theme=None, replace=False):
    archive = Archive(root)
    config = archive.config()
    stop_if_foreign_report(root)
    chosen_lang = report.get("lang")
    report = {"lang": config["lang"], "date": date.today().isoformat(), **report}
    theme = theme or config["theme"]
    git = git_state(root) if in_git else None
    entries = archive.entries()
    notices = []

    replaced = entries[-1] if replace and entries else None
    if replaced:
        entries[-1] = archive.new_entry(replaced["n"], report, theme, git, created=replaced.get("created"))
    else:
        if entries and archive.load_report(entries[-1]) == report:
            notices.append(("same_as_last", {"version": version_label(entries[-1])}))
        entries.append(archive.new_entry(archive.next_number(entries), report, theme, git))
    index = len(entries) - 1
    entry = entries[index]
    version_html = render(report, theme, nav_for(entries, index, from_root=False))
    root_html = render(report, theme, nav_for(entries, index, from_root=True))

    archive.init(chosen_lang)
    if replaced:
        archive.move(replaced, entry)
    archive.save_report(entry, report, version_html)
    archive.save_entries(entries)
    write_atomic(root / "REPORT.html", root_html)
    if index > 0:
        refresh_version(archive, entries, index - 1, notices)

    try:
        ignored = ensure_gitignore(root, in_git, config["track"])
    except OSError as error:
        ignored = []
        notices.append(("gitignore_failed", {"reason": error.strerror or error}))
    return Publication(entry, ignored, notices)
