import re
from html.parser import HTMLParser

MIN_WORDS = 4
NOTES = ("wanted", "reason")
BANNED_TAGS = {"script", "style", "iframe", "link", "object", "embed", "base", "meta"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
COLOR_ATTRIBUTES = {"style", "fill", "stroke", "color", "stop-color", "flood-color", "bgcolor"}
FIXED_COLOR = re.compile(r"(?<!url\()#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\([^)]*\)?")
EXTERNAL = re.compile(r"\b(?:https?|ftp|javascript):|^\s*//|url\(\s*['\"]?//", re.IGNORECASE)


class StaticHtml(HTMLParser):
    def __init__(self, report):
        super().__init__()
        self.report = report
        self.open = []

    def handle_starttag(self, tag, attrs):
        self.handle_startendtag(tag, attrs)
        if tag not in VOID_TAGS:
            self.open.append(tag)

    def handle_startendtag(self, tag, attrs):
        if tag in BANNED_TAGS:
            self.report("html_tag", tag=tag)
        for name, value in attrs:
            self.check_attribute(name, value or "")

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if tag not in self.open:
            self.report("html_stray", tag=tag)
            return
        while (unclosed := self.open.pop()) != tag:
            self.report("html_unclosed", tag=unclosed)

    def close(self):
        super().close()
        for tag in reversed(self.open):
            self.report("html_unclosed", tag=tag)

    def check_attribute(self, name, value):
        if name.startswith("on"):
            self.report("html_handler", name=name)
        elif not name.startswith("xmlns") and EXTERNAL.search(value):
            self.report("html_external", name=name)
        elif name in COLOR_ATTRIBUTES and FIXED_COLOR.search(value):
            self.report("fixed_color", value=FIXED_COLOR.search(value).group())


def strings_in(value, path):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from strings_in(item, f"{path}.{key}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from strings_in(item, f"{path}[{i}]")


def check_notes(item, path, problems):
    for key in NOTES:
        text = item.get(key)
        if isinstance(text, str) and text and len(text.split()) < MIN_WORDS:
            problems.add(f"{path}.{key}", "too_short", n=MIN_WORDS)


def check_html(html, path, problems):
    parser = StaticHtml(lambda message, **values: problems.add(path, message, **values))
    parser.feed(html)
    parser.close()


def check_custom(block, path, problems):
    if ("option" in block) == ("html" in block):
        problems.add(path, "custom_form")
    if "height" in block and "option" not in block:
        problems.add(f"{path}.height", "custom_height")
    check_notes(block, path, problems)
    for where, text in strings_in(block.get("option"), f"{path}.option"):
        if FIXED_COLOR.fullmatch(text.strip()):
            problems.add(where, "fixed_color", value=text)
    if "html" in block:
        check_html(block["html"], f"{path}.html", problems)


def check_gaps(gaps, checker, problems):
    if not isinstance(gaps, list):
        return
    for i, gap in enumerate(gaps):
        if not isinstance(gap, dict):
            continue
        check_notes(gap, f"gaps[{i}]", problems)
        if isinstance(gap.get("used"), str):
            checker.check_enum(gap["used"], list(checker.all_kinds), f"gaps[{i}].used")
