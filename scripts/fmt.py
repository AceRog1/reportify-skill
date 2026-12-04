MINUS = "−"
NBSP = " "


def decimals_of(*values):
    places = [len(repr(v).split(".")[1]) for v in values if isinstance(v, float) and "." in repr(v)]
    return min(max(places, default=0), 3)


def number(value, lang, decimals=None):
    if decimals is None:
        decimals = decimals_of(value)
    rounded = round(value, decimals)
    text = f"{abs(rounded):,.{decimals}f}"
    if lang == "es":
        text = spanish_separators(text)
    return MINUS + text if rounded < 0 else text


def signed(value, lang, decimals):
    text = number(value, lang, decimals)
    return "+" + text if round(value, decimals) > 0 else text


def spanish_separators(text):
    whole, _, fraction = text.partition(".")
    digits = whole.replace(",", "")
    whole = whole.replace(",", ".") if len(digits) > 4 else digits
    return f"{whole},{fraction}" if fraction else whole


def with_unit(text, unit, lang):
    if not unit:
        return text
    if unit == "%" and lang == "en":
        return text + unit
    return text + NBSP + unit
