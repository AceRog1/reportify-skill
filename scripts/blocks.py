from dataclasses import dataclass, field
from html import escape

from custom import static_html
from fmt import decimals_of, number, with_unit
from parts import SMALL_SAMPLE, STATES, change_mark, chips, data_table, esc, figure_notes, pill, state_pill, verdict
from plots import PLOTS
from tables import matrix, table

FRAMED = {"chart", "table", "matrix", "views", "custom"}
NOTE_SYMBOL = {"info": "ℹ\ufe0e", "good": "✓"}
KPI_VERDICT = {
    "pass": ("ok", "✓", "meets"),
    "doubt": ("unsure", "≈", "unsure"),
    "fail": ("bad", "✕", "misses"),
}
DIFF_LINE = {"+": "add", "-": "del", "@": "hunk"}
DECISION_STATUS = {
    "chosen": ("good", "✓"),
    "discarded": ("bad", "✕"),
    "pending": ("warn", "≈"),
}


@dataclass
class Context:
    lang: str
    text: dict
    charts: list = field(default_factory=list)

    def t(self, key, **values):
        text = self.text
        for part in key.split("."):
            text = text[part]
        return escape(text.format(**values) if values else text)

    def plain(self, value, decimals=None, unit=""):
        if value is None:
            return "—"
        return with_unit(number(value, self.lang, decimals), unit, self.lang)

    def num(self, value, decimals=None, unit=""):
        return escape(self.plain(value, decimals, unit))


def is_small_sample(block):
    return "sample" in block and block["sample"]["n"] < SMALL_SAMPLE


def label_of(block, ctx):
    return esc(block["label"]) if block.get("label") else ctx.t(f"labels.{block['type']}")


def render_block(block, ctx, number):
    head = f'<div class="num" id="s-{number}">{label_of(block, ctx)}</div>' + heading(block, "h2")
    return f'<section class="block" data-block="{block["type"]}">{head}{body_of(block, ctx)}</section>'


def render_subsection(block, ctx):
    css = "sub frame" if block["type"] in FRAMED else "sub"
    return f'<div class="{css}" data-block="{block["type"]}">{heading(block, "h3")}{body_of(block, ctx)}</div>'


def heading(block, tag):
    head = f"<{tag}>{esc(block['title'])}</{tag}>" if block.get("title") else ""
    head += chips(block.get("tags", []))
    if block.get("lead"):
        head += f'<p class="lead">{esc(block["lead"])}</p>'
    return head


def sample_warning(block, ctx):
    if not is_small_sample(block):
        return ""
    return f'<p class="warnbar">⚠ {ctx.t("small_sample", **block["sample"])}</p>'


def body_of(block, ctx):
    body = sample_warning(block, ctx) + BLOCKS[block["type"]](block, ctx)
    if block.get("detail"):
        body = f'<details class="detail"><summary>{ctx.t("detail")}</summary>{body}</details>'
    return body


def section(block, ctx):
    return "".join(render_subsection(inner, ctx) for inner in block["blocks"])


def kpi_delta(block, ctx):
    cards = "".join(kpi_card(item, ctx) for item in block["items"])
    return f'<div class="kpis">{cards}</div>'


def kpi_card(item, ctx):
    unit = item.get("unit", "")
    value = item.get("value", item.get("after"))
    decimals = item.get("decimals", decimals_of(item.get("before"), value))
    lines = ""
    if "before" in item:
        before = f'<span class="before">{ctx.t("kpi.before")} {ctx.num(item["before"], decimals, unit)}</span>'
        change = change_mark(item["before"], value, unit, item.get("better"), decimals, ctx)
        lines += f'<div class="s">{before} {change}</div>'
    if "range" in item:
        low, high = item["range"]
        margin = ctx.t("kpi.range", low=ctx.plain(low, decimals), high=ctx.plain(high, decimals, unit))
        lines += f'<div class="s">{margin}</div>'
    if "target" in item:
        lines += f'<div class="s">{kpi_target(item, value, ctx)}</div>'
    if item.get("note"):
        lines += f'<div class="s">{esc(item["note"])}</div>'
    return (
        '<div class="kpi">'
        f'<div class="l">{esc(item["label"])}</div>'
        f'<div class="v">{ctx.num(value, decimals, unit)}</div>'
        f"{lines}</div>"
    )


def kpi_target(item, value, ctx):
    target = ctx.plain(item["target"], item.get("decimals"), item.get("unit", ""))
    state = verdict(value, item["target"], item.get("better"), item.get("range", ()))
    css, symbol, words = KPI_VERDICT[state]
    return f'<span class="{css}">{symbol} {ctx.t("kpi." + words, target=target)}</span>'


def chart_values(block):
    values = []
    for series in block["series"]:
        for value in series["values"]:
            values.extend(value if isinstance(value, list) else [value])
    return values


def chart(block, ctx):
    box, data = PLOTS.get(block["chart"], echart)(block, ctx)
    details = f'<details class="data"><summary>{ctx.t("data")}</summary>{data}</details>'
    return box + figure_notes(block, ctx) + details


def echart(block, ctx):
    chart_id = f"chart-{len(ctx.charts) + 1}"
    decimals = block.get("decimals", decimals_of(*chart_values(block)))
    ctx.charts.append({
        "id": chart_id,
        "kind": block["chart"],
        "x": block.get("x", {}),
        "y": block.get("y", {}),
        "series": block["series"],
        "decimals": decimals,
    })
    label = esc(block.get("title", ""))
    box = f'<div class="chart" id="{chart_id}" role="img" aria-label="{label}"></div>'
    return box, chart_data(block, decimals, ctx)


def chart_data(block, decimals, ctx):
    x_label = esc(block.get("x", {}).get("label", ""))
    y_label = esc(block.get("y", {}).get("label", ""))
    if block["chart"] == "scatter":
        rows = [
            [esc(s["name"]), ctx.num(x, decimals), ctx.num(y, decimals)]
            for s in block["series"]
            for x, y in s["values"]
        ]
        return data_table(["", x_label, y_label], rows, [False, True, True])
    names = [esc(s["name"]) for s in block["series"]]
    rows = [
        [esc(x)] + [ctx.num(s["values"][i], decimals) for s in block["series"]]
        for i, x in enumerate(block["x"]["values"])
    ]
    return data_table([x_label] + names, rows, [False] + [True] * len(names))


def custom(block, ctx):
    return custom_box(block, ctx) + figure_notes(block, ctx)


def custom_box(block, ctx):
    if "html" in block:
        return f'<div class="custom">{static_html(block["html"])}</div>'
    chart_id = f"chart-{len(ctx.charts) + 1}"
    ctx.charts.append({"id": chart_id, "option": block["option"]})
    label = esc(block.get("title", block["wanted"]))
    height = f' style="height:{block["height"]}px"' if "height" in block else ""
    return f'<div class="chart" id="{chart_id}" role="img" aria-label="{label}"{height}></div>'


def views(block, ctx):
    name = esc(block.get("by", ""))
    buttons = "".join(
        f'<button type="button" aria-pressed="{"false" if i else "true"}">{esc(view["label"])}</button>'
        for i, view in enumerate(block["views"])
    )
    panels = "".join(view_panel(view, i, ctx) for i, view in enumerate(block["views"]))
    pills = f'<div class="pills" role="group" aria-label="{name}"><span class="lab">{name}</span>{buttons}</div>'
    return f'<div class="views">{pills}{panels}</div>'


def view_panel(view, index, ctx):
    inner = view["block"]
    hidden = " hidden" if index else ""
    name = f'<p class="viewname">{esc(view["label"])}</p>'
    return f'<div class="view"{hidden}>{name}{heading(inner, "h3")}{body_of(inner, ctx)}</div>'


def steps(block, ctx):
    return f'<ol class="stepcards">{"".join(step(item, ctx) for item in block["items"])}</ol>'


def step(item, ctx):
    body = f'<div class="kicker">{esc(item["kicker"])}</div>' if item.get("kicker") else ""
    body += f"<h3>{esc(item['title'])}</h3>"
    if item.get("fact"):
        body += f'<p class="fact">{esc(item["fact"])}</p>'
    if item.get("result"):
        body += f'<dl><dt>{ctx.t("steps.result")}</dt><dd>{esc(item["result"])}</dd></dl>'
    if "status" in item:
        status = item["status"] if isinstance(item["status"], dict) else {"status": item["status"]}
        text = esc(status["text"]) if status.get("text") else ctx.t("steps." + status["status"])
        body += state_pill(status["status"], text)
    css = ' class="current"' if item.get("current") else ""
    return f"<li{css}>{body}</li>"


def checks(block, ctx):
    states = [item.get("status", "pass") for item in block["items"]]
    tally = "".join(
        state_pill(state, ctx.t("checks.count." + state, n=states.count(state))) for state in STATES if state in states
    )
    items = "".join(check(item, state, ctx) for item, state in zip(block["items"], states))
    return f'<div class="tally">{tally}</div><ul class="checks">{items}</ul>'


def check(item, state, ctx):
    evidence = f'<p class="why">{esc(item["evidence"])}</p>' if item.get("evidence") else ""
    mark = state_pill(state, ctx.t("checks." + state))
    return f'<li><div class="what">{mark}<b>{esc(item["check"])}</b></div>{evidence}</li>'


def code(block, ctx):
    kind = block.get("kind", "code")
    name = f"<code>{esc(block['file'])}</code>" if block.get("file") else ctx.t("code." + kind)
    lines = block["text"].split("\n")
    text = "\n".join(diff_line(line) for line in lines) if kind == "diff" else esc(block["text"])
    copy = f'<button type="button" data-copy data-done="{ctx.t("code.copied")}">{ctx.t("code.copy")}</button>'
    return f'<div class="code"><div class="bar"><span>{name}</span>{copy}</div><pre>{text}</pre></div>'


def diff_line(line):
    css = DIFF_LINE.get(line[:1]) if not line.startswith(("+++", "---")) else None
    return f'<span class="{css}">{esc(line)}</span>' if css else esc(line)


def decisions(block, ctx):
    items = "".join(decision(item, ctx) for item in block["items"])
    return f'<ol class="decisions">{items}</ol>'


def decision(item, ctx):
    status = item.get("status", "chosen")
    mark = pill(*DECISION_STATUS[status], ctx.t("decisions." + status))
    why = f'<p class="why">{esc(item["why"])}</p>' if item.get("why") else ""
    return f'<li class="{status}"><div class="what"><b>{esc(item["decision"])}</b>{mark}</div>{why}</li>'


def cards(block, ctx):
    return f'<div class="cards">{"".join(card(item) for item in block["items"])}</div>'


def card(item):
    text = f"<p>{esc(item['text'])}</p>" if item.get("text") else ""
    return f'<div class="card"><h3>{esc(item["title"])}</h3>{chips(item.get("chips", []))}{text}</div>'


def note(block, ctx):
    tone = block.get("tone", "info")
    return f'<div class="notice {tone}"><b aria-hidden="true">{NOTE_SYMBOL[tone]}</b><p>{esc(block["text"])}</p></div>'


def caveats(block, ctx):
    items = "".join(f"<li>{esc(item)}</li>" for item in block["items"])
    return f'<div class="notice"><b aria-hidden="true">⚠</b><ul>{items}</ul></div>'


def next_steps(block, ctx):
    items = "".join(f"<li>{esc(item)}</li>" for item in block["items"])
    return f'<ol class="steps">{items}</ol>'


BLOCKS = {
    "section": section,
    "kpi-delta": kpi_delta,
    "table": table,
    "chart": chart,
    "matrix": matrix,
    "views": views,
    "custom": custom,
    "steps": steps,
    "checks": checks,
    "code": code,
    "cards": cards,
    "note": note,
    "decisions": decisions,
    "caveats": caveats,
    "next": next_steps,
}
