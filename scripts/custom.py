import re
from html import escape
from html.parser import HTMLParser

MIN_WORDS = 4
NOTES = ("wanted", "reason")
ID_PREFIX = "fig-"
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
HTML_TAGS = (
    "div span p strong em b i small sub sup code pre br hr ul ol li "
    "table caption thead tbody tfoot tr th td figure figcaption img"
).split()
SVG_TAGS = (
    "svg g path rect circle ellipse line polyline polygon text tspan title desc "
    "defs linearGradient radialGradient stop clipPath marker pattern"
).split()
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
TEXT_ATTRIBUTES = {"class", "title", "alt", "role"}
ATTRIBUTES = (
    "id style src xmlns width height colspan rowspan "
    "x y x1 y1 x2 y2 cx cy r rx ry dx dy d points transform offset fx fy rotate orient "
    "viewBox preserveAspectRatio gradientUnits gradientTransform spreadMethod "
    "patternUnits patternTransform patternContentUnits clipPathUnits "
    "markerWidth markerHeight markerUnits refX refY textLength lengthAdjust pathLength "
    "fill fill-opacity fill-rule stroke stroke-width stroke-opacity stroke-dasharray stroke-dashoffset "
    "stroke-linecap stroke-linejoin stroke-miterlimit opacity color stop-color stop-opacity "
    "clip-path clip-rule marker-start marker-mid marker-end vector-effect shape-rendering paint-order "
    "font-size font-weight font-family font-style text-anchor dominant-baseline letter-spacing text-decoration"
).split()
COLOR_ATTRIBUTES = {"style", "fill", "stroke", "color", "stop-color"}
COLOR_KEYS = ("color", "fill", "stroke")
BANNED_KEYS = {"link", "sublink", "extraCssText"}
CASED_TAGS = {tag.lower(): tag for tag in SVG_TAGS}
CASED_ATTRIBUTES = {name.lower(): name for name in ATTRIBUTES}
FIXED_COLOR = re.compile(r"(?<!url\()#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\([^)]*\)?")
EMBEDDED_IMAGE = re.compile(r"data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/]+=*")
UNSAFE_STYLE = re.compile(r"\\|@|url\(|image-set\(|expression\(", re.IGNORECASE)
UNSAFE_DRAWING = re.compile(r"\\|@|url\((?!#[\w-]+\))|image-set\(|expression\(", re.IGNORECASE)
OUTSIDE = re.compile(r"(?:https?|ftp|file|javascript):|^//|image://(?!data:image/)|url\(|image-set\(")
MARKUP = re.compile(r"<(?!br\s*/?>)[a-z/!]", re.IGNORECASE)
BLANKS = re.compile(r"[\x00-\x20]+")


class StaticHtml(HTMLParser):
    def __init__(self, report=lambda message, **values: None):
        super().__init__()
        self.report = report
        self.open = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        name = self.start(tag, attrs)
        if tag not in VOID_TAGS:
            self.open.append((tag, name))

    def handle_startendtag(self, tag, attrs):
        name = self.start(tag, attrs)
        if name and tag not in VOID_TAGS:
            self.parts.append(f"</{name}>")

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if all(tag != opened for opened, _ in self.open):
            self.report("html_stray", tag=tag)
            return
        while (closed := self.close_last()) != tag:
            self.report("html_unclosed", tag=closed)

    def handle_data(self, data):
        self.parts.append(escape(data, quote=False))

    def handle_comment(self, data):
        self.report("html_comment")

    def handle_decl(self, decl):
        self.report("html_comment")

    def handle_pi(self, data):
        self.report("html_comment")

    def unknown_decl(self, data):
        self.report("html_comment")

    def close(self):
        super().close()
        while self.open:
            self.report("html_unclosed", tag=self.close_last())

    def close_last(self):
        tag, name = self.open.pop()
        if name:
            self.parts.append(f"</{name}>")
        return tag

    def start(self, tag, attrs):
        name = self.name_of(tag)
        if name:
            kept = "".join(f' {key}="{escape(value)}"' for key, value in self.kept(tag, attrs))
            self.parts.append(f"<{name}{kept}>")
        return name

    def name_of(self, tag):
        in_svg = any(opened == "svg" for opened, _ in self.open)
        if tag in HTML_TAGS and not in_svg:
            return tag
        if tag in CASED_TAGS and (in_svg or tag == "svg"):
            return CASED_TAGS[tag]
        if tag in HTML_TAGS:
            self.report("html_in_svg", tag=tag)
        elif tag in CASED_TAGS:
            self.report("svg_outside", tag=tag)
        else:
            self.report("html_tag", tag=tag, options=", ".join(HTML_TAGS + SVG_TAGS))
        return None

    def kept(self, tag, attrs):
        for name, value in attrs:
            value = value or ""
            problem = attribute_problem(tag, name, value)
            if problem:
                message, values = problem
                self.report(message, **values)
            else:
                yield CASED_ATTRIBUTES.get(name, name), value


def attribute_problem(tag, name, value):
    if name.startswith("on"):
        return "html_handler", {"name": name}
    if name.startswith("aria-") or name in TEXT_ATTRIBUTES:
        return None
    if name not in CASED_ATTRIBUTES or (name == "xmlns" and (tag, value) != ("svg", SVG_NAMESPACE)):
        return "html_attribute", {"name": name, "tag": tag}
    if name == "xmlns":
        return None
    if name == "src":
        return None if tag == "img" and EMBEDDED_IMAGE.fullmatch(value) else ("html_src", {})
    if name == "id":
        return None if value.startswith(ID_PREFIX) else ("html_id", {"value": value, "prefix": ID_PREFIX})
    unsafe = (UNSAFE_STYLE if name == "style" else UNSAFE_DRAWING).search(value)
    if unsafe:
        return "html_css", {"name": name, "found": unsafe.group()}
    color = FIXED_COLOR.search(value) if name in COLOR_ATTRIBUTES else None
    return ("fixed_color", {"value": color.group()}) if color else None


def static_html(html, report=lambda message, **values: None):
    parser = StaticHtml(report)
    parser.feed(html)
    parser.close()
    return "".join(parser.parts)


def check_notes(item, path, problems):
    for key in NOTES:
        text = item.get(key)
        if isinstance(text, str) and text and len(text.split()) < MIN_WORDS:
            problems.add(f"{path}.{key}", "too_short", n=MIN_WORDS)


def check_option(value, path, problems, key=""):
    if isinstance(value, str):
        check_option_text(value, path, key, problems)
    elif isinstance(value, dict):
        for name, item in value.items():
            if name in BANNED_KEYS:
                problems.add(f"{path}.{name}", "option_key", key=name)
            else:
                check_option(item, f"{path}.{name}", problems, name)
    elif isinstance(value, list):
        for i, item in enumerate(value):
            check_option(item, f"{path}[{i}]", problems, key)


def check_option_text(text, path, key, problems):
    outside = OUTSIDE.search(BLANKS.sub("", text).replace("\\", "/").lower())
    markup = MARKUP.search(text)
    color = FIXED_COLOR.search(text) if key.lower().endswith(COLOR_KEYS) else None
    if outside:
        problems.add(path, "option_outside", found=outside.group())
    if markup:
        problems.add(path, "option_markup", found=markup.group())
    if color:
        problems.add(path, "fixed_color", value=color.group())


def check_custom(block, path, problems):
    if ("option" in block) == ("html" in block):
        problems.add(path, "custom_form")
    if "height" in block and "option" not in block:
        problems.add(f"{path}.height", "custom_height")
    check_notes(block, path, problems)
    check_option(block.get("option"), f"{path}.option", problems)
    if "html" in block:
        static_html(block["html"], lambda message, **values: problems.add(f"{path}.html", message, **values))


def check_gaps(gaps, checker, problems):
    if not isinstance(gaps, list):
        return
    for i, gap in enumerate(gaps):
        if not isinstance(gap, dict):
            continue
        check_notes(gap, f"gaps[{i}]", problems)
        if isinstance(gap.get("used"), str):
            checker.check_enum(gap["used"], list(checker.all_kinds), f"gaps[{i}].used")
