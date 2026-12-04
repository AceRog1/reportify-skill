import json
from pathlib import Path

THEMES = Path(__file__).parent.parent / "themes"


def available_themes():
    return sorted(folder.name for folder in THEMES.iterdir() if (folder / "theme.json").exists())


def load_theme(name="reportify"):
    theme = json.loads((THEMES / name / "theme.json").read_text(encoding="utf-8"))
    theme["font"].setdefault("heading", theme["font"]["body"])
    return theme


def shared_vars(theme):
    fonts = {f"font-{role}": stack for role, stack in theme["font"].items()}
    radii = {f"r-{part}": size for part, size in theme["radius"].items()}
    return {**fonts, **radii}


def mode_vars(mode):
    variables = {}
    for name, value in mode.items():
        if name == "categories":
            for category, (color, tint) in value.items():
                variables[f"cat-{category}"] = color
                variables[f"cat-{category}-t"] = tint
        elif name == "stages":
            for stage, (color, tint, border) in value.items():
                variables[f"stage-{stage}"] = color
                variables[f"stage-{stage}-t"] = tint
                variables[f"stage-{stage}-b"] = border
        else:
            variables[name] = value
    return variables


def declarations(variables):
    return "".join(f"--{name}:{value};" for name, value in variables.items())


def theme_css(theme):
    shared = declarations(shared_vars(theme))
    light = declarations(mode_vars(theme["light"]))
    dark = declarations(mode_vars(theme["dark"]))
    return (
        f":root{{color-scheme:light;{shared}{light}}}\n"
        f'@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{color-scheme:dark;{dark}}}}}\n'
        f':root[data-theme="dark"]{{color-scheme:dark;{dark}}}\n'
        f'@media print{{:root[data-theme],:root:not([data-theme]){{color-scheme:light;{light}}}}}'
    )
