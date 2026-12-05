import copy
import json
from pathlib import Path
from string import Template

from blocks import Context, is_small_sample, kpi_delta, label_of, render_block, sample_warning
from meaning import blocks_with_paths
from parts import esc
from texts import language, text_for
from theme import load_theme, theme_css

ROOT = Path(__file__).parent.parent
ECHARTS_URL = "https://cdn.jsdelivr.net/npm/echarts@6.1.0/dist/echarts.min.js"
ECHARTS_SRI = "sha384-C2iskrW/uPW46KzOjrvJIQo4YkV8lkD+QS0CrDN18IIPIpT/g2USu8bTP3nvmIAD"
THEME_CHOICES = ("auto", "light", "dark")
TOC_FROM = 4
ARROWS = {"prev": "←", "next": "→"}
GENERATOR = '<meta name="generator" content="reportify">'


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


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
    shown = [block for block in blocks if block is not tldr and block is not kpis]
    sections = [render_block(block, ctx, number) for number, block in enumerate(shown, 1)]
    return Template(read("templates/page.html")).substitute(
        lang=lang,
        generator=GENERATOR,
        title=esc(tldr["headline"]),
        theme_name=esc(theme_name),
        theme_css=theme_css(load_theme(theme_name)),
        css=read("templates/report.css"),
        boot=read("templates/boot.js"),
        topbar=topbar(report, ctx, nav or {}),
        theme_label=ctx.t("theme.label"),
        theme_buttons=theme_buttons(ctx),
        hero=hero(report, tldr, kpis, ctx),
        toc=toc(shown, ctx),
        sections="\n".join(sections),
        footer=ctx.t("footer"),
        data=script_json({
            "lang": lang,
            "chartFailed": ctx.text["chart_failed"],
            "customFailed": ctx.text["custom_failed"],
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


def toc(blocks, ctx):
    if len(blocks) < TOC_FROM:
        return ""
    links = "".join(f'<a href="#s-{n}">{n} · {label_of(block, ctx)}</a>' for n, block in enumerate(blocks, 1))
    return f'<nav class="toc" aria-label="{ctx.t("toc")}">{links}</nav>'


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
