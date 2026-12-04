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
    shown = esc(with_unit(signed(change, ctx.lang, decimals), unit, ctx.lang))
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
