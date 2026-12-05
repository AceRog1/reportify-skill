from custom import check_custom, check_gaps
from fmt import is_number

HERO_ONLY_FIELDS = ("label", "title", "lead", "detail")
CHART_FIELDS = {"type", "label", "title", "lead", "tags", "caption", "source", "detail", "sample", "chart", "decimals"}
SERIES_FIELDS = {"x", "y", "series"}
ROW_CHARTS = {
    "dots": {"fields": {"unit", "target", "better"}, "needs": {"value"}, "extras": {"range", "role", "note"}},
    "hbar": {"fields": {"unit", "ref", "max"}, "needs": {"value"}, "extras": {"role", "note"}},
    "before-after": {"fields": {"unit", "target", "better"}, "needs": {"before", "after"}, "extras": {"group"}},
    "heatmap": {"fields": {"unit", "columns", "bins", "better"}, "needs": {"values"}, "extras": {"n"}},
}


def is_point(value):
    return isinstance(value, list) and len(value) == 2 and all(is_number(v) for v in value)


def blocks_with_paths(blocks, prefix="blocks"):
    for i, block in enumerate(blocks):
        if isinstance(block, dict):
            yield f"{prefix}[{i}]", block
            yield from inner_blocks(block, f"{prefix}[{i}]")


def inner_blocks(block, path):
    if block.get("type") == "section" and isinstance(block.get("blocks"), list):
        yield from blocks_with_paths(block["blocks"], f"{path}.blocks")
    if block.get("type") == "views" and isinstance(block.get("views"), list):
        for i, view in enumerate(block["views"]):
            if isinstance(view, dict) and isinstance(view.get("block"), dict):
                yield f"{path}.views[{i}].block", view["block"]


def check_meaning(report, checker, problems):
    if not isinstance(report, dict):
        return
    check_gaps(report.get("gaps"), checker, problems)
    blocks = report.get("blocks")
    if not isinstance(blocks, list):
        return
    check_tldr(blocks, problems)
    check_hero_figures(blocks, problems)
    for path, block in blocks_with_paths(blocks):
        if checker.is_valid_block(block) and block["type"] in CHECKS:
            CHECKS[block["type"]](block, path, problems)


def check_tldr(blocks, problems):
    tldrs = [i for i, block in enumerate(blocks) if isinstance(block, dict) and block.get("type") == "tldr"]
    if not tldrs:
        problems.add("blocks", "tldr_missing")
    for n, i in enumerate(tldrs[1:], start=2):
        problems.add(f"blocks[{i}]", "tldr_repeated", n=n)


def check_hero_figures(blocks, problems):
    for i, block in enumerate(blocks):
        if isinstance(block, dict) and block.get("type") == "kpi-delta":
            unused = [field for field in HERO_ONLY_FIELDS if field in block]
            if unused:
                problems.add(f"blocks[{i}]", "hero_fields", fields=", ".join(unused))
            return


def check_figures(block, path, problems):
    for i, item in enumerate(block["items"]):
        alone = "value" in item
        pair = "before" in item and "after" in item
        half = ("before" in item) != ("after" in item)
        if half or alone == pair:
            problems.add(f"{path}.items[{i}]", "kpi_figure")
        else:
            check_range(item, item.get("value", item.get("after")), f"{path}.items[{i}]", problems)


def check_range(item, value, path, problems):
    if "range" in item:
        low, high = item["range"]
        if not low <= value <= high:
            problems.add(f"{path}.range", "range_order", low=low, high=high, value=value)


def check_chart(block, path, problems):
    kind = block["chart"]
    by_rows = ROW_CHARTS.get(kind)
    used = {"rows", *by_rows["fields"]} if by_rows else SERIES_FIELDS
    for key in sorted(block.keys() - CHART_FIELDS - used):
        problems.add(f"{path}.{key}", "unused_here", key=key, kind=kind)
    data = "rows" if by_rows else "series"
    if data not in block:
        problems.add(path, "required", key=data)
    elif by_rows:
        check_rows(block, by_rows, path, problems)
        if kind == "hbar":
            check_bars(block, path, problems)
        if kind == "heatmap":
            check_heatmap(block, path, problems)
    elif kind == "scatter":
        check_scatter(block, path, problems)
    else:
        check_categories(block, path, problems)


def check_rows(block, spec, path, problems):
    for i, row in enumerate(block["rows"]):
        row_path = f"{path}.rows[{i}]"
        for key in sorted(spec["needs"] - row.keys()):
            problems.add(row_path, "required", key=key)
        for key in sorted(row.keys() - spec["needs"] - spec["extras"] - {"label"}):
            problems.add(f"{row_path}.{key}", "unused_here", key=key, kind=block["chart"])
        if "value" in row:
            check_range(row, row["value"], row_path, problems)


def check_bars(block, path, problems):
    values = [row["value"] for row in block["rows"] if "value" in row]
    for i, row in enumerate(block["rows"]):
        if row.get("value", 0) < 0:
            problems.add(f"{path}.rows[{i}].value", "bar_negative")
    top = max([*values, block.get("ref", {}).get("value", 0)])
    if "max" in block and block["max"] < top:
        problems.add(f"{path}.max", "max_too_low", max=block["max"], top=top)


def check_heatmap(block, path, problems):
    if "columns" not in block:
        problems.add(path, "required", key="columns")
        return
    for i, row in enumerate(block["rows"]):
        check_row_length(row.get("values"), block["columns"], f"{path}.rows[{i}].values", problems)
    bins = block.get("bins", [])
    if any(low >= high for low, high in zip(bins, bins[1:])):
        problems.add(f"{path}.bins", "bins_order")


def check_matrix(block, path, problems):
    for i, row in enumerate(block["rows"]):
        check_row_length(row["cells"], block["columns"], f"{path}.rows[{i}].cells", problems)


def check_row_length(cells, columns, path, problems):
    if cells is not None and len(cells) != len(columns):
        problems.add(path, "row_length", count=len(cells), expected=len(columns))


def check_scatter(block, path, problems):
    if "values" in block.get("x", {}):
        problems.add(f"{path}.x.values", "scatter_x_values")
    for s, series in enumerate(block["series"]):
        for i, point in enumerate(series["values"]):
            if not is_point(point):
                problems.add(f"{path}.series[{s}].values[{i}]", "scatter_point")


def check_categories(block, path, problems):
    kind = block["chart"]
    x_values = block.get("x", {}).get("values")
    if not x_values:
        problems.add(path, "x_values_missing", kind=kind)
        return
    for s, series in enumerate(block["series"]):
        values_path = f"{path}.series[{s}].values"
        if len(series["values"]) != len(x_values):
            problems.add(values_path, "series_length", count=len(series["values"]), expected=len(x_values))
        for i, value in enumerate(series["values"]):
            if isinstance(value, list):
                problems.add(f"{values_path}[{i}]", "line_point", kind=kind)


def check_table(block, path, problems):
    rows = block["rows"]
    row_keys = {key for row in rows for key in row}
    for c, column in enumerate(block["columns"]):
        if rows and column["key"] not in row_keys:
            hint = problems.guess(column["key"], row_keys)
            problems.add(f"{path}.columns[{c}].key", "column_unused", hint, key=column["key"])


CHECKS = {
    "kpi-delta": check_figures,
    "chart": check_chart,
    "table": check_table,
    "matrix": check_matrix,
    "custom": check_custom,
}
