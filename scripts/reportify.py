import argparse
import copy
import json
import sys
from pathlib import Path
from string import Template

from blocks import Context, esc, is_small_sample, kpi_delta, render_block, sample_warning
from theme import load_theme, theme_css
from validate import blocks_with_paths, validate

ROOT = Path(__file__).parent.parent
ECHARTS_URL = "https://cdn.jsdelivr.net/npm/echarts@6.1.0/dist/echarts.min.js"
ECHARTS_SRI = "sha384-C2iskrW/uPW46KzOjrvJIQo4YkV8lkD+QS0CrDN18IIPIpT/g2USu8bTP3nvmIAD"
THEME_CHOICES = ("auto", "light", "dark")
ARROWS = {"prev": "◂", "next": "▸"}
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


def main():
    parser = argparse.ArgumentParser(prog="reportify")
    commands = parser.add_subparsers(dest="command", required=True)
    render_command = commands.add_parser("render", help="valida un report.json y lo convierte en HTML")
    render_command.add_argument("report", type=Path)
    render_command.add_argument("-o", "--out", type=Path, default=Path("REPORT.html"))
    render_command.add_argument("--theme", default="reportify")
    check_command = commands.add_parser("check", help="solo valida un report.json")
    check_command.add_argument("report", type=Path)
    args = parser.parse_args()

    report = load_report(args.report)
    text = text_for(language(report))
    if args.command == "check":
        stop_if_invalid(report, args.report, text)
        print(text["cli"]["valid"].format(path=args.report))
        return
    stop_if_invalid(report, args.report, text, text["cli"]["not_written"])
    args.out.write_text(render(report, args.theme), encoding="utf-8", errors="replace")
    print(text["cli"]["ok"].format(path=args.out))


if __name__ == "__main__":
    main()
