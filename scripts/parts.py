from html import escape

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


def esc(value):
    return escape(str(value))


def pill(css, symbol, text):
    return f'<span class="status {css}"><span class="s">{symbol}</span>{text}</span>'


def state_pill(state, text):
    css, symbol = STATES[state]
    return pill(css, symbol, text)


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
