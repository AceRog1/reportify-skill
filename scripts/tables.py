from fmt import decimals_of, is_number
from parts import STATES, data_table, esc, figure_notes, legend, state_pill


def is_numeric_column(values):
    present = [v for v in values if v is not None]
    return bool(present) and all(is_number(v) for v in present)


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
