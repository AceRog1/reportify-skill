import difflib
import json
import re
from datetime import date
from pathlib import Path

from fmt import is_number

SCHEMA = Path(__file__).parent.parent / "schema" / "report.schema.json"
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
PLAIN_TYPES = {"string": str, "boolean": bool, "array": list, "object": dict}
BLOCK = {"$ref": "#/$defs/block"}
HERO_ONLY_FIELDS = ("label", "title", "lead", "detail")


def json_type(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return {str: "string", list: "array", dict: "object"}[type(value)]


def matches(value, kind):
    if kind == "null":
        return value is None
    if kind == "number":
        return is_number(value)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, PLAIN_TYPES[kind])


def shown(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def looks_numeric(text):
    try:
        float(text.replace(",", "."))
        return True
    except ValueError:
        return False


def closest(word, options):
    found = difflib.get_close_matches(str(word), list(options), n=1, cutoff=0.6)
    return found[0] if found else None


def child(path, key):
    return f"{path}.{key}" if path else key


def is_date(text):
    if not DATE.fullmatch(text):
        return False
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False


def is_point(value):
    return isinstance(value, list) and len(value) == 2 and all(is_number(v) for v in value)


class Problems:
    def __init__(self, text):
        self.text = text
        self.messages = text["errors"]
        self.types = text["types"]
        self.found = []

    def add(self, path, message, hint="", **values):
        self.found.append(f"{path or 'report'}: {self.messages[message].format(**values)}{hint}")

    def guess(self, word, options):
        match = closest(word, options)
        return self.messages["did_you_mean"].format(guess=match) if match else ""


class Checker:
    def __init__(self, schema, problems):
        self.schema = schema
        self.problems = problems
        self.all_kinds = self.kinds_of(self.resolve(BLOCK)["oneOf"])

    def resolve(self, rule):
        while "$ref" in rule:
            rule = self.schema["$defs"][rule["$ref"].removeprefix("#/$defs/")]
        return rule

    def kinds_of(self, variants):
        return {self.resolve(variant)["properties"]["type"]["const"]: variant for variant in variants}

    def is_valid(self, value, rule):
        quiet = Problems(self.problems.text)
        Checker(self.schema, quiet).check(value, rule, "")
        return not quiet.found

    def check(self, value, rule, path):
        rule = self.resolve(rule)
        if "oneOf" in rule:
            self.check_block(value, rule["oneOf"], path)
            return
        if "enum" in rule:
            self.check_enum(value, rule["enum"], path)
            return
        if "const" in rule:
            return
        if "type" in rule and not self.check_type(value, rule["type"], path):
            return
        if isinstance(value, dict):
            self.check_object(value, rule, path)
        elif isinstance(value, list):
            self.check_array(value, rule, path)
        elif isinstance(value, str):
            self.check_string(value, rule, path)
        elif is_number(value):
            self.check_number(value, rule, path)

    def check_type(self, value, expected, path):
        expected = expected if isinstance(expected, list) else [expected]
        if any(matches(value, kind) for kind in expected):
            return True
        hint = ""
        if "number" in expected and isinstance(value, str) and looks_numeric(value):
            hint = self.problems.messages["unquote"].format(value=value)
        wanted = " / ".join(self.problems.types[kind] for kind in expected)
        got = self.problems.types[json_type(value)]
        self.problems.add(path, "type", hint, expected=wanted, got=got)
        return False

    def check_enum(self, value, options, path):
        if value in options:
            return
        hint = self.problems.guess(value, options)
        self.problems.add(path, "enum", hint, value=shown(value), options=", ".join(options))

    def check_block(self, value, variants, path):
        if not isinstance(value, dict) or "type" not in value:
            self.problems.add(path, "not_a_block")
            return
        allowed = self.kinds_of(variants)
        kind = value["type"]
        options = ", ".join(allowed)
        if isinstance(kind, str) and kind in allowed:
            self.check(value, allowed[kind], path)
        elif isinstance(kind, str) and kind in self.all_kinds:
            self.problems.add(child(path, "type"), "not_here", value=kind, options=options)
        else:
            hint = self.problems.guess(kind, allowed)
            self.problems.add(child(path, "type"), "block_type", hint, value=shown(kind), options=options)

    def check_object(self, value, rule, path):
        properties = rule.get("properties", {})
        extra_rule = rule.get("additionalProperties", True)
        for key in rule.get("required", []):
            if key not in value:
                self.problems.add(path, "required", key=key)
        for key, item in value.items():
            if key in properties:
                self.check(item, properties[key], child(path, key))
            elif extra_rule is False:
                self.report_unknown_key(key, properties, path)
            elif isinstance(extra_rule, dict):
                self.check(item, extra_rule, child(path, key))

    def report_unknown_key(self, key, properties, path):
        hint = self.problems.guess(key, properties)
        if not hint:
            hint = self.problems.messages["valid_keys"].format(options=", ".join(properties))
        self.problems.add(path, "unknown_key", hint, key=key)

    def check_array(self, value, rule, path):
        if len(value) < rule.get("minItems", 0):
            self.problems.add(path, "min_items", n=rule["minItems"])
        if "maxItems" in rule and len(value) > rule["maxItems"]:
            self.problems.add(path, "max_items", n=rule["maxItems"], count=len(value))
        if "items" in rule:
            for i, item in enumerate(value):
                self.check(item, rule["items"], f"{path}[{i}]")

    def check_string(self, value, rule, path):
        if len(value) < rule.get("minLength", 0):
            self.problems.add(path, "empty")
        if rule.get("format") == "date" and not is_date(value):
            self.problems.add(path, "date", value=value)

    def check_number(self, value, rule, path):
        low, high = rule.get("minimum"), rule.get("maximum")
        if low is not None and high is not None:
            if not low <= value <= high:
                self.problems.add(path, "range", min=low, max=high)
        elif low is not None and value < low:
            self.problems.add(path, "minimum", min=low)
        elif high is not None and value > high:
            self.problems.add(path, "maximum", max=high)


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
        if block.get("type") not in ("chart", "table") or not checker.is_valid(block, BLOCK):
            continue
        if block["type"] == "table":
            check_table(block, path, problems)
        elif block["chart"] == "scatter":
            check_scatter(block, path, problems)
        else:
            check_categories(block, path, problems)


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


def validate(report, text):
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    problems = Problems(text)
    checker = Checker(schema, problems)
    checker.check(report, schema, "")
    check_meaning(report, checker, problems)
    return problems.found
