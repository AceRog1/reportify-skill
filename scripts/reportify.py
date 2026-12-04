import argparse
import json
from pathlib import Path
from string import Template

from blocks import BLOCKS, Context, esc, kpi_delta, section
from theme import load_theme, theme_css

ROOT = Path(__file__).parent.parent
ECHARTS_URL = "https://cdn.jsdelivr.net/npm/echarts@6.1.0/dist/echarts.min.js"
ECHARTS_SRI = "sha384-C2iskrW/uPW46KzOjrvJIQo4YkV8lkD+QS0CrDN18IIPIpT/g2USu8bTP3nvmIAD"
THEME_CHOICES = ("auto", "light", "dark")
ARROWS = {"prev": "◂", "next": "▸"}


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def first(blocks, kind):
    return next((b for b in blocks if b["type"] == kind), None)


def script_json(data):
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def render(report, theme_name="reportify", nav=None):
    lang = report.get("lang", "es")
    ctx = Context(lang, json.loads(read(f"i18n/{lang}.json")))
    blocks = report["blocks"]
    tldr = first(blocks, "tldr")
    kpis = first(blocks, "kpi-delta")
    sections = [
        section(block, ctx, BLOCKS[block["type"]](block, ctx))
        for block in blocks
        if block is not tldr and block is not kpis
    ]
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
    figures = kpi_delta(kpis, ctx) if kpis else ""
    return f"{over}<h1>{esc(tldr['headline'])}</h1>{summary}{figures}"


def main():
    parser = argparse.ArgumentParser(prog="reportify")
    commands = parser.add_subparsers(dest="command", required=True)
    render_command = commands.add_parser("render", help="convierte un report.json en HTML")
    render_command.add_argument("report", type=Path)
    render_command.add_argument("-o", "--out", type=Path, default=Path("REPORT.html"))
    render_command.add_argument("--theme", default="reportify")
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding="utf-8"))
    args.out.write_text(render(report, args.theme), encoding="utf-8")
    print(f"OK → {args.out}")


if __name__ == "__main__":
    main()
