import math

from fmt import decimals_of
from parts import change_mark, data_table, esc, verdict

STEPS = (1, 2, 5, 10)
MARKS = {"pass": ("ok", "✓"), "doubt": ("unsure", "≈"), "fail": ("bad", "✕")}
ROLES = ("main", "backup")


def nice_step(span, intervals=5):
    raw = span / intervals
    power = 10 ** math.floor(math.log10(raw))
    return next(step * power for step in STEPS if step * power >= raw * (1 - 1e-9))


class Scale:
    def __init__(self, numbers, low=None, high=None):
        low = min(numbers) if low is None else low
        high = max(numbers) if high is None else high
        self.step = nice_step(high - low) if high > low else abs(high) or 1
        self.low = math.floor(low / self.step) * self.step
        self.high = math.ceil(high / self.step) * self.step
        if self.high == self.low:
            self.high += self.step
        self.intervals = round((self.high - self.low) / self.step)

    def share(self, number):
        return (number - self.low) / (self.high - self.low) * 100

    def at(self, number):
        return f"--x:{self.share(number):.2f}%"

    def between(self, low, high):
        return f"{self.at(low)};--w:{self.share(high) - self.share(low):.2f}%"

    def ticks(self):
        return [round(self.low + i * self.step, 9) for i in range(self.intervals + 1)]


def formatter(block, numbers, ctx):
    decimals = block.get("decimals", decimals_of(*numbers))
    return lambda number: ctx.num(number, decimals, block.get("unit", ""))


def with_target(numbers, block):
    return [*numbers, block["target"]] if "target" in block else numbers


def target_label(block, ctx):
    if "target" not in block:
        return ""
    return ctx.t("plot.target", value=ctx.plain(block["target"], unit=block.get("unit", "")))


def track(marks, scale, line=None):
    rule = f'<i class="line" style="{scale.at(line)}"></i>' if line is not None else ""
    return f'<div class="track">{rule}{marks}</div>'


def row(name, marks, value, note=None, strong=False):
    css = "pname strong" if strong else "pname"
    cells = f'<div class="{css}">{name}</div>{marks}<div class="pval">{value}</div>'
    if note is not None:
        cells += f'<div class="pnote">{note}</div>'
    return f'<div class="prow">{cells}</div>'


def frame(kind, rows, scale, ctx, noted, line=None, line_label=""):
    empty = "<div></div>" * (2 if noted else 1)
    head = ""
    if line is not None:
        label = f'<span style="{scale.at(line)}">{line_label}</span>'
        head = f'<div class="prow head"><div></div><div class="track">{label}</div>{empty}</div>'
    ticks = scale.ticks()
    decimals = decimals_of(*ticks)
    labels = "".join(f'<span style="{scale.at(tick)}">{ctx.num(tick, decimals)}</span>' for tick in ticks)
    axis = f'<div class="prow axis"><div></div><div class="track">{labels}</div>{empty}</div>'
    css = f"plot {kind} noted" if noted else f"plot {kind}"
    return f'<div class="{css}" style="--n:{scale.intervals}">{head}{rows}{axis}</div>'


def legend(entries):
    if not entries:
        return ""
    return '<div class="legend">' + "".join(f"<span>{entry}</span>" for entry in entries) + "</div>"


def role_keys(rows, ctx):
    roles = [role for role in ROLES if any(item.get("role") == role for item in rows)]
    if not roles:
        return []
    keys = [f'<i class="key {role}"></i>{ctx.t("plot." + role)}' for role in roles]
    if any("role" not in item for item in rows):
        keys.append(f'<i class="key"></i>{ctx.t("plot.other")}')
    return keys


def kind_of(name, rows):
    return name if any("role" in item for item in rows) else name + " plain"


def mark(state, ctx):
    if state is None:
        return ""
    css, symbol = MARKS[state]
    return f'<span class="{css}" title="{ctx.t("states." + state)}">{symbol}</span> '


def table_of(*columns):
    columns = [column for column in columns if column]
    headers = [header for header, _, _ in columns]
    numeric = [is_numeric for _, is_numeric, _ in columns]
    return data_table(headers, list(zip(*(cells for _, _, cells in columns))), numeric)


def names(rows):
    return "", False, [esc(item["label"]) for item in rows]


def notes(rows, ctx):
    return ctx.t("plot.note"), False, [esc(item.get("note", "")) for item in rows]


def dots(block, ctx):
    rows, target = block["rows"], block.get("target")
    numbers = [number for item in rows for number in (item["value"], *item.get("range", ()))]
    shown = formatter(block, numbers, ctx)
    scale = Scale(with_target(numbers, block))
    ranged = any("range" in item for item in rows)
    noted = any("note" in item for item in rows)
    states = [
        verdict(item["value"], target, block.get("better"), item.get("range", ())) if "target" in block else None
        for item in rows
    ]

    def marks(item):
        role = item.get("role", "")
        span = f'<i class="span {role}" style="{scale.between(*item["range"])}"></i>' if "range" in item else ""
        return track(span + f'<i class="dot {role}" style="{scale.at(item["value"])}"></i>', scale, target)

    body = "".join(
        row(
            mark(state, ctx) + esc(item["label"]),
            marks(item),
            shown(item["value"]),
            esc(item.get("note", "")) if noted else None,
            "role" in item,
        )
        for item, state in zip(rows, states)
    )
    keys = role_keys(rows, ctx)
    if ranged:
        keys.append(f'<i class="key rule"></i>{ctx.t("plot.range")}')
    if "target" in block:
        keys += [mark(state, ctx) + ctx.t("plot." + state) for state in MARKS if ranged or state != "doubt"]
    data = table_of(
        names(rows),
        (ctx.t("plot.value"), True, [shown(item["value"]) for item in rows]),
        ranged and (ctx.t("plot.low"), True, [shown(item.get("range", (None, None))[0]) for item in rows]),
        ranged and (ctx.t("plot.high"), True, [shown(item.get("range", (None, None))[1]) for item in rows]),
        "target" in block and (ctx.t("plot.verdict"), False, [mark(s, ctx) + ctx.t("states." + s) for s in states]),
        noted and notes(rows, ctx),
    )
    return legend(keys) + frame(kind_of("dots", rows), body, scale, ctx, noted, target, target_label(block, ctx)), data


def hbar(block, ctx):
    rows, ref = block["rows"], block.get("ref")
    numbers = [item["value"] for item in rows]
    shown = formatter(block, numbers, ctx)
    line = ref["value"] if ref else None
    scale = Scale(numbers if ref is None else [*numbers, line], low=0, high=block.get("max"))
    noted = any("note" in item for item in rows)

    def marks(item):
        bar = f'<i class="bar {item.get("role", "")}" style="{scale.between(0, item["value"])}"></i>'
        return track(bar, scale, line)

    body = "".join(
        row(esc(item["label"]), marks(item), shown(item["value"]), esc(item.get("note", "")) if noted else None, "role" in item)
        for item in rows
    )
    data = table_of(
        names(rows),
        (ctx.t("plot.value"), True, [shown(item["value"]) for item in rows]),
        noted and notes(rows, ctx),
    )
    label = esc(ref["label"]) if ref else ""
    return legend(role_keys(rows, ctx)) + frame(kind_of("bars", rows), body, scale, ctx, noted, line, label), data


def before_after(block, ctx):
    rows, target = block["rows"], block.get("target")
    numbers = [number for item in rows for number in (item["before"], item["after"])]
    shown = formatter(block, numbers, ctx)
    scale = Scale(with_target(numbers, block))
    decimals = block.get("decimals", decimals_of(*numbers))

    def change(item):
        return change_mark(item["before"], item["after"], block.get("unit", ""), block.get("better"), decimals, ctx)

    def marks(item):
        return track(
            f'<i class="span" style="{scale.between(*sorted((item["before"], item["after"])))}"></i>'
            f'<i class="dot hollow" style="{scale.at(item["before"])}"></i>'
            f'<i class="dot main" style="{scale.at(item["after"])}"></i>',
            scale,
            target,
        )

    body, group = "", None
    for item in rows:
        if item.get("group") != group:
            group = item.get("group")
            body += f'<div class="pgroup">{esc(group)}</div>' if group else ""
        body += row(esc(item["label"]), marks(item), f'{shown(item["before"])} → {shown(item["after"])}', change(item))
    keys = [f'<i class="key hollow"></i>{ctx.t("plot.before")}', f'<i class="key main"></i>{ctx.t("plot.after")}']
    data = table_of(
        any("group" in item for item in rows) and (ctx.t("plot.group"), False, [esc(item.get("group", "")) for item in rows]),
        names(rows),
        (ctx.t("plot.before"), True, [shown(item["before"]) for item in rows]),
        (ctx.t("plot.after"), True, [shown(item["after"]) for item in rows]),
        (ctx.t("plot.change"), False, [change(item) for item in rows]),
    )
    return legend(keys) + frame("pairs", body, scale, ctx, True, target, target_label(block, ctx)), data


PLOTS = {"dots": dots, "hbar": hbar, "before-after": before_after}
