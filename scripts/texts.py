import json
from pathlib import Path

I18N = Path(__file__).parent.parent / "i18n"
LANGS = ("es", "en")


def text_for(lang):
    return json.loads((I18N / f"{lang}.json").read_text(encoding="utf-8"))


def language(report, default="es"):
    lang = report.get("lang") if isinstance(report, dict) else None
    if lang in LANGS:
        return lang
    return default if default in LANGS else "es"
