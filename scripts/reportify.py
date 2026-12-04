import argparse
import json
import sys
from pathlib import Path

from page import render
from publish import publish
from texts import language, text_for
from theme import available_themes
from validate import validate
from versions import Archive, ArchiveError, ensure_gitignore, find_project, version_label, write_atomic


class NotFinite(ValueError):
    pass


def finite_float(text):
    value = float(text)
    if value in (float("inf"), float("-inf")):
        raise NotFinite(text)
    return value


def refuse_constant(name):
    raise NotFinite(name)


def fail(text, message, **values):
    sys.exit(text["cli"][message].format(**values))


def load_report(path):
    text = text_for("es")
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        fail(text, "unreadable", path=path, reason=error)
    try:
        return json.loads(source, parse_float=finite_float, parse_constant=refuse_constant)
    except json.JSONDecodeError as error:
        fail(text, "bad_json", path=path, line=error.lineno, column=error.colno, reason=error.msg)
    except NotFinite as error:
        fail(text, "bad_number", path=path, value=error)


def stop_if_invalid(report, path, text, footer=""):
    problems = validate(report, text)
    if not problems:
        return
    print(text["cli"]["problems"].format(path=path, count=len(problems)), file=sys.stderr)
    for problem in problems:
        print("  " + problem, file=sys.stderr)
    if footer:
        print(footer, file=sys.stderr)
    sys.exit(1)


def stop_if_unknown_theme(name, text):
    themes = available_themes()
    if name is not None and name not in themes:
        fail(text, "unknown_theme", name=name, options=", ".join(themes))


def say(text, message, **values):
    print(text["cli"][message].format(**values))


def announce(text, ignored, notices=()):
    if ignored:
        say(text, "gitignore", entries=", ".join(ignored))
    for message, values in notices:
        say(text, message, **values)


def check(args):
    report = load_report(args.report)
    text = text_for(language(report))
    stop_if_invalid(report, args.report, text)
    say(text, "valid", path=args.report)


def render_alone(args, report, text):
    if args.replace or args.project:
        fail(text, "out_alone")
    stop_if_invalid(report, args.report, text, text["cli"]["not_written"])
    stop_if_unknown_theme(args.theme, text)
    write_atomic(args.out, render(report, args.theme or "reportify"))
    say(text, "ok", path=args.out)


def render_and_publish(args, report, text):
    root, in_git = find_project(args.project or Path.cwd(), explicit=args.project is not None)
    text = text_for(language(report, Archive(root).config()["lang"]))
    stop_if_invalid(report, args.report, text, text["cli"]["not_written"])
    stop_if_unknown_theme(args.theme, text)
    publication = publish(report, root, in_git, args.theme, args.replace)
    say(text, "published", path=root / "REPORT.html", version=version_label(publication.entry))
    announce(text, publication.ignored, publication.notices)


def initialize(args, text):
    root, in_git = find_project(args.project or Path.cwd(), explicit=args.project is not None)
    archive = Archive(root)
    text = text_for(archive.config()["lang"])
    archive.init()
    say(text, "initialized", path=archive.folder)
    announce(text, ensure_gitignore(root, in_git, archive.config()["track"]))


def parse_args():
    parser = argparse.ArgumentParser(prog="reportify")
    commands = parser.add_subparsers(dest="command", required=True)
    render_command = commands.add_parser("render", help="valida un report.json y publica una versión nueva")
    render_command.add_argument("report", type=Path)
    render_command.add_argument("-o", "--out", type=Path, help="escribe un HTML suelto, sin versionar")
    render_command.add_argument("--theme")
    render_command.add_argument("--replace", action="store_true", help="reemplaza la última versión")
    render_command.add_argument("--project", type=Path, help="carpeta del proyecto (por defecto, la actual)")
    check_command = commands.add_parser("check", help="solo valida un report.json")
    check_command.add_argument("report", type=Path)
    init_command = commands.add_parser("init", help="prepara .reportify/ en el proyecto")
    init_command.add_argument("--project", type=Path)
    return parser.parse_args()


def main():
    args = parse_args()
    if args.command == "check":
        check(args)
        return
    report = load_report(args.report) if args.command == "render" else None
    text = text_for(language(report))
    try:
        if args.command == "init":
            initialize(args, text)
        elif args.out:
            render_alone(args, report, text)
        else:
            render_and_publish(args, report, text)
    except ArchiveError as error:
        fail(text, error.message, **error.values)
    except OSError as error:
        fail(text, "io_error", path=error.filename or "?", reason=error.strerror or error)


if __name__ == "__main__":
    main()
