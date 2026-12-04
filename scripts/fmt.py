import math
from decimal import ROUND_HALF_UP, Context, Decimal

MINUS = "−"
NBSP = " "
MAX_DECIMALS = 6
WIDE = Context(prec=400)


def decimals_of(*values):
    places = [
        -Decimal(repr(round(v, MAX_DECIMALS))).normalize().as_tuple().exponent
        for v in values
        if isinstance(v, float)
    ]
    return max([0, *places])


def rounded(value, decimals):
    step = Decimal(1).scaleb(-decimals)
    return Decimal(repr(value)).quantize(step, rounding=ROUND_HALF_UP, context=WIDE)


def number(value, lang, decimals=None):
    if decimals is None:
        decimals = decimals_of(value)
    exact = rounded(value, decimals)
    text = f"{abs(exact):,.{decimals}f}"
    if lang == "es":
        text = spanish_separators(text)
    return MINUS + text if exact < 0 else text


def signed(value, lang, decimals):
    text = number(value, lang, decimals)
    return "+" + text if rounded(value, decimals) > 0 else text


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


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
