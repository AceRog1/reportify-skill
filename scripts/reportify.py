import argparse
import copy
import json
import sys
from datetime import date
from pathlib import Path
from string import Template

from blocks import Context, esc, is_small_sample, kpi_delta, render_block, sample_warning
from theme import available_themes, load_theme, theme_css
from validate import blocks_with_paths, validate
from versions import Archive, ensure_gitignore, find_project, nav_for, version_label

ROOT = Path(__file__).parent.parent
ECHARTS_URL = "https://cdn.jsdelivr.net/npm/echarts@6.1.0/dist/echarts.min.js"
ECHARTS_SRI = "sha384-C2iskrW/uPW46KzOjrvJIQo4YkV8lkD+QS0CrDN18IIPIpT/g2USu8bTP3nvmIAD"
THEME_CHOICES = ("auto", "light", "dark")
ARROWS = {"prev": "←", "next": "→"}
LANGS = ("es", "en")


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def text_for(lang):
    return json.loads(read(f"i18n/{lang}.json"))


def language(report):
    lang = report.get("lang", "es") if isinstance(report, dict) else "es"
    return lang if lang in LANGS else "es"


def first(blocks, kind):
    return next((b for b in blocks if b["type"] == kind), None)


def every_block(blocks):
    return [block for _, block in blocks_with_paths(blocks)]


def visible_blocks(blocks):
    for block in blocks:
        if block.get("detail"):
            continue
        yield block
        yield from (inner for inner in block.get("blocks", []) if not inner.get("detail"))


def with_sample_caveats(blocks, ctx):
    notes = [
        ctx.text["small_sample"].format(**block["sample"])
        for block in every_block(blocks)
        if is_small_sample(block)
    ]
    if not notes:
        return blocks
    blocks = copy.deepcopy(blocks)
    existing = first(visible_blocks(blocks), "caveats")
    if existing is None:
        return [*blocks, {"type": "caveats", "items": notes}]
    existing["items"] += notes
    return blocks


def script_json(data):
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def render(report, theme_name="reportify", nav=None):
    lang = language(report)
    ctx = Context(lang, text_for(lang))
    blocks = with_sample_caveats(report["blocks"], ctx)
    tldr = first(blocks, "tldr")
    kpis = first(blocks, "kpi-delta")
    sections = [render_block(block, ctx) for block in blocks if block is not tldr and block is not kpis]
    return Template(read("templates/page.html")).substitute(
        lang=lang,
        title=esc(tldr["headline"]),
        theme_name=esc(theme_name),
        theme_css=theme_css(load_theme(theme_name)),
        css=read("templates/report.css"),
        boot=read("templates/boot.js"),
        topbar=topbar(report, ctx, nav or {}),
        theme_label=ctx.t("theme.label"),
        theme_buttons=theme_buttons(ctx),
        hero=hero(report, tldr, kpis, ctx),
        sections="\n".join(sections),
        footer=ctx.t("footer"),
        data=script_json({
            "lang": lang,
            "chartFailed": ctx.text["chart_failed"],
            "charts": ctx.charts,
        }),
        echarts_url=ECHARTS_URL,
        echarts_sri=ECHARTS_SRI,
        js=read("templates/report.js"),
    )


def topbar(report, ctx, nav):
    parts = [f'<b>{ctx.t("nav.report")}</b>']
    parts += [esc(part) for part in (nav.get("version"), report.get("date")) if part]
    return (
        version_link("prev", nav.get("prev"), ctx)
        + f'<span class="where">{" · ".join(parts)}</span>'
        + version_link("next", nav.get("next"), ctx)
    )


def version_link(direction, target, ctx):
    title = ctx.t(f"nav.{direction}")
    arrow = f'<span class="arrow">{ARROWS[direction]}</span>'
    if not target:
        return f'<span class="version {direction}" aria-disabled="true" title="{title}">{arrow}</span>'
    pieces = [arrow, esc(target["label"])]
    text = " ".join(pieces if direction == "prev" else reversed(pieces))
    return f'<a class="version {direction}" href="{esc(target["href"])}" title="{title}">{text}</a>'


def theme_buttons(ctx):
    return "".join(
        f'<button type="button" data-choice-button="{choice}">{ctx.t("theme." + choice)}</button>'
        for choice in THEME_CHOICES
    )


def hero(report, tldr, kpis, ctx):
    over = f'<p class="over">{esc(report["project"])}</p>' if report.get("project") else ""
    lines = "".join(f"<li>{esc(line)}</li>" for line in tldr.get("lines", []))
    summary = f'<ul class="tldr">{lines}</ul>' if lines else ""
    figures = sample_warning(kpis, ctx) + kpi_delta(kpis, ctx) if kpis else ""
    return f"{over}<h1>{esc(tldr['headline'])}</h1>{summary}{figures}"


class NotFinite(ValueError):
    pass


def finite_float(text):
    value = float(text)
    if value in (float("inf"), float("-inf")):
        raise NotFinite(text)
    return value


def refuse_constant(name):
    raise NotFinite(name)


def load_report(path):
    messages = text_for("es")["cli"]
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        sys.exit(messages["unreadable"].format(path=path, reason=error))
    try:
        return json.loads(source, parse_float=finite_float, parse_constant=refuse_constant)
    except json.JSONDecodeError as error:
        sys.exit(messages["bad_json"].format(path=path, line=error.lineno, column=error.colno, reason=error.msg))
    except NotFinite as error:
        sys.exit(messages["bad_number"].format(path=path, value=error))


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


def write_html(path, html):
    path.write_text(html, encoding="utf-8", errors="replace")


def refresh_version(archive, entries, index):
    entry = entries[index]
    report = archive.load_report(entry)
    if validate(report, text_for(language(report))):
        return
    html = render(report, entry["theme"], nav_for(entries, index, from_root=False))
    write_html(archive.folder_of(entry) / "report.html", html)


def publish(report, root, in_git, theme=None, replace=False):
    archive = Archive(root)
    archive.init()
    config = archive.config()
    report = {"lang": config["lang"], "date": date.today().isoformat(), **report}
    theme = theme or config["theme"]
    entries = archive.entries()
    if replace and entries:
        replaced = entries[-1]
        entries[-1] = archive.entry(replaced["n"], report, theme)
        archive.move(replaced, entries[-1])
    else:
        n = max((entry["n"] for entry in entries), default=0) + 1
        entries.append(archive.entry(n, report, theme))
    index = len(entries) - 1
    archive.save_report(entries[index], report)
    refresh_version(archive, entries, index)
    if index > 0:
        refresh_version(archive, entries, index - 1)
    write_html(root / "REPORT.html", render(report, theme, nav_for(entries, index, from_root=True)))
    archive.save_entries(entries)
    return entries[index], ensure_gitignore(root, in_git, config["track"])


def announce_gitignore(text, ignored):
    if ignored:
        print(text["cli"]["gitignore"].format(entries=", ".join(ignored)))


def initialize(start):
    root, in_git = find_project(start)
    archive = Archive(root)
    archive.init()
    config = archive.config()
    text = text_for(config["lang"] if config["lang"] in LANGS else "es")
    print(text["cli"]["initialized"].format(path=archive.folder))
    announce_gitignore(text, ensure_gitignore(root, in_git, config["track"]))


def stop_if_unknown_theme(name, text):
    themes = available_themes()
    if name is not None and name not in themes:
        sys.exit(text["cli"]["unknown_theme"].format(name=name, options=", ".join(themes)))


def parse_args():
    parser = argparse.ArgumentParser(prog="reportify")
    commands = parser.add_subparsers(dest="command", required=True)
    render_command = commands.add_parser("render", help="valida un report.json y publica una versión nueva")
    render_command.add_argument("report", type=Path)
    render_command.add_argument("-o", "--out", type=Path, help="escribe un HTML suelto, sin versionar")
    render_command.add_argument("--theme")
    render_command.add_argument("--replace", action="store_true", help="reemplaza la última versión")
    render_command.add_argument("--project", type=Path, default=Path.cwd())
    check_command = commands.add_parser("check", help="solo valida un report.json")
    check_command.add_argument("report", type=Path)
    init_command = commands.add_parser("init", help="prepara .reportify/ en el proyecto")
    init_command.add_argument("--project", type=Path, default=Path.cwd())
    return parser.parse_args()


def main():
    args = parse_args()
    if args.command == "init":
        initialize(args.project)
        return

    report = load_report(args.report)
    text = text_for(language(report))
    if args.command == "check":
        stop_if_invalid(report, args.report, text)
        print(text["cli"]["valid"].format(path=args.report))
        return

    stop_if_invalid(report, args.report, text, text["cli"]["not_written"])
    stop_if_unknown_theme(args.theme, text)
    if args.out:
        write_html(args.out, render(report, args.theme or "reportify"))
        print(text["cli"]["ok"].format(path=args.out))
        return
    root, in_git = find_project(args.project)
    entry, ignored = publish(report, root, in_git, args.theme, args.replace)
    print(text["cli"]["published"].format(path=root / "REPORT.html", version=version_label(entry)))
    announce_gitignore(text, ignored)


if __name__ == "__main__":
    main()
