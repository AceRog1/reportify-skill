from html import escape

from fmt import signed, with_unit

SMALL_SAMPLE = 30
STATES = {
    "pass": ("good", "✓"),
    "doubt": ("warn", "≈"),
    "fail": ("bad", "✕"),
    "na": ("na", "·"),
}


def verdict(value, target, better=None, spread=()):
    def meets(number):
        return number <= target if better == "lower" else number >= target

    if not meets(value):
        return "fail"
    return "pass" if all(meets(number) for number in spread) else "doubt"


def change_mark(before, after, unit, better, decimals, ctx):
    change = after - before
    gap_unit = ctx.t("kpi.points") if unit == "%" else unit
    shown = esc(with_unit(signed(change, ctx.lang, decimals), gap_unit, ctx.lang))
    if round(change, decimals) == 0:
        return f'<span class="delta">= {shown} · {ctx.t("kpi.same")}</span>'
    arrow = "▲" if change > 0 else "▼"
    if better not in ("higher", "lower"):
        return f'<span class="delta">{arrow} {shown}</span>'
    improved = (change > 0) == (better == "higher")
    word, css = ("better", "ok") if improved else ("worse", "bad")
    return f'<span class="delta {css}">{arrow} {shown} · {ctx.t("kpi." + word)}</span>'


def esc(value):
    return escape(str(value))


def pill(css, symbol, text):
    return f'<span class="status {css}"><span class="s">{symbol}</span>{text}</span>'


def state_pill(state, text):
    css, symbol = STATES[state]
    return pill(css, symbol, text)


def legend(entries):
    if not entries:
        return ""
    return '<div class="legend">' + "".join(f"<span>{entry}</span>" for entry in entries) + "</div>"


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


def data_table(headers, rows, numeric, highlighted=(), sort_keys=None):
    def cell(tag, content, i, key=None):
        css = ' class="n"' if numeric[i] else ""
        sort = f' data-v="{esc(key)}"' if key is not None else ""
        return f"<{tag}{css}{sort}>{content}</{tag}>"

    if sort_keys:
        headers = [f'<button type="button">{header}</button>' for header in headers]
    head = "".join(cell("th", h, i) for i, h in enumerate(headers))
    body = ""
    for r, row in enumerate(rows):
        css = ' class="highlight"' if r in highlighted else ""
        keys = sort_keys[r] if sort_keys else [None] * len(row)
        body += f"<tr{css}>" + "".join(cell("td", c, i, keys[i]) for i, c in enumerate(row)) + "</tr>"
    css = "data sort" if sort_keys else "data"
    return f'<div class="tablewrap"><table class="{css}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
