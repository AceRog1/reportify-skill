from dataclasses import dataclass, field
from html import escape

from fmt import decimals_of, is_number, number, signed, with_unit

SMALL_SAMPLE = 30
FRAMED = {"chart", "table"}
NOTE_SYMBOL = {"info": "ℹ\ufe0e", "good": "✓"}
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

    def num(self, value, decimals=None, unit=""):
        if value is None:
            return "—"
        return escape(with_unit(number(value, self.lang, decimals), unit, self.lang))


def esc(value):
    return escape(str(value))


def is_numeric_column(values):
    present = [v for v in values if v is not None]
    return bool(present) and all(is_number(v) for v in present)


def is_small_sample(block):
    return "sample" in block and block["sample"]["n"] < SMALL_SAMPLE


def render_block(block, ctx):
    kind = block["type"]
    label = esc(block["label"]) if block.get("label") else ctx.t(f"labels.{kind}")
    head = f'<div class="num">{label}</div>' + heading(block, "h2")
    return f'<section class="block" data-block="{kind}">{head}{body_of(block, ctx)}</section>'


def render_subsection(block, ctx):
    css = "sub frame" if block["type"] in FRAMED else "sub"
    return f'<div class="{css}" data-block="{block["type"]}">{heading(block, "h3")}{body_of(block, ctx)}</div>'


def heading(block, tag):
    head = f"<{tag}>{esc(block['title'])}</{tag}>" if block.get("title") else ""
    head += chips(block.get("tags", []))
    if block.get("lead"):
        head += f'<p class="lead">{esc(block["lead"])}</p>'
    return head


def chips(texts):
    if not texts:
        return ""
    return '<div class="chips">' + "".join(f'<span class="chip">{esc(text)}</span>' for text in texts) + "</div>"


def figure_notes(block, ctx):
    notes = ""
    if block.get("caption"):
        notes += f'<p class="caption">{esc(block["caption"])}</p>'
    if block.get("source"):
        notes += f'<p class="caption">{ctx.t("source")}: <code>{esc(block["source"])}</code></p>'
    return notes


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


def data_table(headers, rows, numeric, highlighted=()):
    def cell(tag, content, i):
        css = ' class="n"' if numeric[i] else ""
        return f"<{tag}{css}>{content}</{tag}>"

    head = "".join(cell("th", h, i) for i, h in enumerate(headers))
    body = ""
    for r, row in enumerate(rows):
        css = ' class="highlight"' if r in highlighted else ""
        body += f"<tr{css}>" + "".join(cell("td", c, i) for i, c in enumerate(row)) + "</tr>"
    return f'<div class="tablewrap"><table class="data"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def kpi_delta(block, ctx):
    cards = "".join(kpi_card(item, ctx) for item in block["items"])
    return f'<div class="kpis">{cards}</div>'


def kpi_card(item, ctx):
    before, after, unit = item["before"], item["after"], item.get("unit", "")
    decimals = item.get("decimals", decimals_of(before, after))
    note = f'<div class="s">{esc(item["note"])}</div>' if item.get("note") else ""
    return (
        '<div class="kpi">'
        f'<div class="l">{esc(item["label"])}</div>'
        f'<div class="v">{ctx.num(after, decimals, unit)}</div>'
        f'<div class="s"><span class="before">{ctx.t("kpi.before")} {ctx.num(before, decimals, unit)}</span> '
        f"{kpi_change(item, decimals, ctx)}</div>"
        f"{note}</div>"
    )


def kpi_change(item, decimals, ctx):
    change = item["after"] - item["before"]
    shown = esc(with_unit(signed(change, ctx.lang, decimals), item.get("unit", ""), ctx.lang))
    if round(change, decimals) == 0:
        return f'<span class="delta">= {shown} · {ctx.t("kpi.same")}</span>'
    arrow = "▲" if change > 0 else "▼"
    better = item.get("better")
    if better not in ("higher", "lower"):
        return f'<span class="delta">{arrow} {shown}</span>'
    improved = (change > 0) == (better == "higher")
    verdict, css = ("better", "ok") if improved else ("worse", "bad")
    return f'<span class="delta {css}">{arrow} {shown} · {ctx.t("kpi." + verdict)}</span>'


def table(block, ctx):
    columns, rows = block["columns"], block["rows"]
    values = [[row.get(c["key"]) for row in rows] for c in columns]
    numeric = [is_numeric_column(column_values) for column_values in values]
    decimals = [c.get("decimals", decimals_of(*v)) for c, v in zip(columns, values)]
    headers = [esc(c["label"]) for c in columns]
    cells = [
        [table_cell(row.get(c["key"]), c, decimals[i], ctx) for i, c in enumerate(columns)]
        for row in rows
    ]
    highlighted = {i for i, row in enumerate(rows) if row.get("highlight")}
    return data_table(headers, cells, numeric, highlighted) + figure_notes(block, ctx)


def table_cell(value, column, decimals, ctx):
    if value is None or is_number(value):
        return ctx.num(value, decimals, column.get("unit", ""))
    return esc(value)


def chart_values(block):
    values = []
    for series in block["series"]:
        for value in series["values"]:
            values.extend(value if isinstance(value, list) else [value])
    return values


def chart(block, ctx):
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
    data = chart_data(block, decimals, ctx)
    details = f'<details class="data"><summary>{ctx.t("data")}</summary>{data}</details>'
    return box + figure_notes(block, ctx) + details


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


def decisions(block, ctx):
    items = "".join(decision(item, ctx) for item in block["items"])
    return f'<ol class="decisions">{items}</ol>'


def decision(item, ctx):
    status = item.get("status", "chosen")
    css, symbol = DECISION_STATUS[status]
    pill = f'<span class="status {css}"><span class="s">{symbol}</span>{ctx.t("decisions." + status)}</span>'
    why = f'<p class="why">{esc(item["why"])}</p>' if item.get("why") else ""
    return f'<li class="{status}"><div class="what"><b>{esc(item["decision"])}</b>{pill}</div>{why}</li>'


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
    "cards": cards,
    "note": note,
    "decisions": decisions,
    "caveats": caveats,
    "next": next_steps,
}
