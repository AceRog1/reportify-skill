from fmt import is_number

HERO_ONLY_FIELDS = ("label", "title", "lead", "detail")


def is_point(value):
    return isinstance(value, list) and len(value) == 2 and all(is_number(v) for v in value)


def blocks_with_paths(blocks):
    for i, block in enumerate(blocks):
        if not isinstance(block, dict):
            continue
        yield f"blocks[{i}]", block
        inner_blocks = block.get("blocks") if block.get("type") == "section" else None
        if isinstance(inner_blocks, list):
            for j, inner in enumerate(inner_blocks):
                if isinstance(inner, dict):
                    yield f"blocks[{i}].blocks[{j}]", inner


def check_meaning(report, checker, problems):
    blocks = report.get("blocks") if isinstance(report, dict) else None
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


def check_chart(block, path, problems):
    if block["chart"] == "scatter":
        check_scatter(block, path, problems)
    else:
        check_categories(block, path, problems)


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
}
