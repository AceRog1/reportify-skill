from dataclasses import dataclass, field
from html import escape

from fmt import decimals_of, is_number, number, with_unit
from parts import SMALL_SAMPLE, STATES, change_mark, chips, data_table, esc, legend, pill, state_pill, verdict
from plots import PLOTS

FRAMED = {"chart", "table", "matrix", "views"}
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


def is_numeric_column(values):
    present = [v for v in values if v is not None]
    return bool(present) and all(is_number(v) for v in present)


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
    target = ctx.plain(item["target"], unit=item.get("unit", ""))
    state = verdict(value, item["target"], item.get("better"), item.get("range", ()))
    css, symbol, words = KPI_VERDICT[state]
    return f'<span class="{css}">{symbol} {ctx.t("kpi." + words, target=target)}</span>'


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
    keys = [[sort_key(row.get(c["key"])) for c in columns] for row in rows] if block.get("sortable") else None
    search = table_search(len(rows), ctx) if block.get("search") else ""
    return search + data_table(headers, cells, numeric, highlighted, keys) + figure_notes(block, ctx)


def table_cell(value, column, decimals, ctx):
    if isinstance(value, dict):
        text = esc(value["text"]) if value.get("text") else ctx.t("states." + value["status"])
        return state_pill(value["status"], text)
    if value is None or is_number(value):
        return ctx.num(value, decimals, column.get("unit", ""))
    return esc(value)


def sort_key(value):
    if value is None:
        return ""
    return list(STATES).index(value["status"]) if isinstance(value, dict) else value


def table_search(total, ctx):
    label = ctx.t("table.search")
    counting = ctx.t("table.count", n="{n}", m=total)
    return (
        f'<div class="tools"><input type="search" placeholder="{label}" aria-label="{label}">'
        f'<span class="count" data-text="{counting}">{ctx.t("table.count", n=total, m=total)}</span></div>'
    )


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


def swatch(state, title=""):
    css, symbol = STATES[state]
    hint = f' title="{title}"' if title else ""
    return f'<span class="sw {css}"{hint}>{symbol}</span>'


def matrix(block, ctx):
    columns, rows = block["columns"], block["rows"]
    used = [state for state in STATES if any(state in row["cells"] for row in rows)]
    states = legend([swatch(state) + ctx.t("states." + state) for state in used])
    notes = legend([f'<b>{esc(c["label"])}</b> {esc(c["note"])}' for c in columns if c.get("note")])
    groups = {}
    for row in rows:
        groups.setdefault(row.get("group", ""), []).append(row)
    families = "".join(matrix_group(name, members, columns, ctx) for name, members in groups.items())
    grid = f'<div class="fams" style="--cols:{len(columns)}">{families}</div>'
    return states + notes + grid + figure_notes(block, ctx)


def matrix_group(name, rows, columns, ctx):
    title = f"{esc(name)} · {len(rows)}" if name else ""
    head = f'<span class="fam">{title}</span>' + "".join(f"<span>{esc(c['label'])}</span>" for c in columns)
    body = "".join(matrix_row(row, columns, ctx) for row in rows)
    return f'<div><div class="mrow hd">{head}</div>{body}</div>'


def matrix_row(row, columns, ctx):
    tags = "".join(f'<span class="tag">{esc(tag)}</span>' for tag in row.get("tags", []))
    css = "mname strong" if row.get("highlight") else "mname"
    cells = "".join(
        swatch(state, f'{esc(column["label"])}: {ctx.t("states." + state)}')
        for state, column in zip(row["cells"], columns)
    )
    return f'<div class="mrow"><span class="{css}">{esc(row["label"])}{tags}</span>{cells}</div>'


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
        body += state_pill(item["status"], ctx.t("steps." + item["status"]))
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
    "steps": steps,
    "checks": checks,
    "code": code,
    "cards": cards,
    "note": note,
    "decisions": decisions,
    "caveats": caveats,
    "next": next_steps,
}
