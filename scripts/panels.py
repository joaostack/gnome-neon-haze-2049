"""Top bar variants share the base theme's hover and privacy indicators."""
from scripts.catalog import ASSETS

STYLES = {
    "capsules": "Floating pills · original",
    "solid": "Solid · continuous dark bar",
    "glass": "Glass · translucent strip",
    "wire": "Wire · outlined buttons",
    "tiles": "Tiles · square buttons",
    "islands": "Islands · three rounded groups",
    "rail": "Rail · accent baseline",
    "signal": "Signal · highlighted clock",
    "minimal": "Minimal · text and icons only",
    "terminal": "Terminal · angular accent blocks",
    "halo": "Halo · softly glowing pills",
}


def rgba(color, alpha):
    r, g, b = bytes.fromhex(color[1:])
    return f"rgba({r}, {g}, {b}, {alpha})"


def stylesheet(theme, style):
    bg, accent = theme.bg, theme.accent
    bar = buttons = groups = clock = ""
    if style in ("solid", "glass", "minimal", "rail", "islands", "signal"):
        buttons = "background-color: transparent !important; border: none; border-radius: 6px;"
    if style == "solid":
        bar = f"background-color: {bg} !important;"
    elif style == "glass":
        bar = f"background-color: {rgba(bg, 0.56)} !important; border-bottom: 1px solid {rgba(accent, 0.35)} !important;"
    elif style == "wire":
        buttons = f"background-color: {rgba(bg, 0.42)} !important; border: 1px solid {accent}; border-radius: 8px;"
    elif style == "tiles":
        buttons = f"background-color: {bg} !important; border-radius: 0; border: none;"
    elif style == "islands":
        groups = f"background-color: {rgba(bg, 0.9)}; border-radius: 999px; padding: 0 6px; spacing: 0;"
    elif style == "rail":
        bar = f"background-color: {rgba(bg, 0.94)} !important; border-bottom: 2px solid {accent} !important;"
    elif style == "signal":
        bar = f"background-color: {rgba(bg, 0.85)} !important;"
        clock = f"background-color: {accent} !important; color: {bg} !important; border-radius: 999px;"
    elif style == "terminal":
        buttons = f"background-color: {bg} !important; color: {accent} !important; border-radius: 0; border-left: 3px solid {accent};"
    elif style == "halo":
        buttons = f"box-shadow: 0 0 6px 1px {rgba(accent, 0.45)}; border-color: {rgba(accent, 0.65)};"
    elif style not in STYLES:
        raise ValueError("Unknown top bar style")
    rules = (
        ("#panel, #panel:overview", bar),
        ("#panelLeft, #panelCenter, #panelRight", groups),
        ("#panel .panel-button, #panel .panel-button .clock", buttons),
        ("#panel .panel-button.clock-display .clock", clock),
    )
    extra = "".join(f"{selector} {{ {body} }}\n" for selector, body in rules if body)
    css = (ASSETS / "shell/panel.css").read_text()
    for token, value in {
        "@CAPSULE@": rgba(bg, 0.88), "@BORDER@": rgba(accent, 0.28),
        "@HOVER@": rgba(accent, 0.22), "@ACCENT@": accent, "@VARIANT@": extra,
    }.items():
        css = css.replace(token, value)
    return css
