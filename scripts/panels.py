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
    "contour": "Contour · fine floating outlines",
    "aurora": "Aurora · subtle vertical gradient",
    "obsidian": "Obsidian · matte dark grouped controls",
    "ribbon": "Ribbon · luminous lower strip",
    "telemetry": "Telemetry · instrument-panel blocks",
    "stealth": "Stealth · low-profile tinted controls",
    "orbit": "Orbit · isolated clock and status groups",
    "metro": "Metro · crisp modern rectangular tabs",
}


def rgba(color, alpha):
    r, g, b = bytes.fromhex(color[1:])
    return f"rgba({r}, {g}, {b}, {alpha})"


def stylesheet(theme, style):
    bg, accent, highlight = theme.bg, theme.accent, theme.highlight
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
    elif style == "contour":
        groups = "spacing: 6px; padding: 0 4px;"
        buttons = f"background-color: {rgba(bg, 0.72)} !important; border: 1px solid {rgba(accent, 0.72)}; border-radius: 12px;"
        clock = f"border-color: {highlight}; box-shadow: 0 0 3px {rgba(highlight, 0.25)};"
    elif style == "aurora":
        bar = (f"background-color: {bg} !important; background-gradient-direction: vertical !important; "
               f"background-gradient-start: {rgba(bg, 0.97)}; background-gradient-end: {rgba(accent, 0.18)}; "
               f"border-bottom: 1px solid {rgba(highlight, 0.48)} !important;")
        buttons = f"background-color: {rgba(bg, 0.74)} !important; border: 1px solid {rgba(accent, 0.23)}; border-radius: 9px;"
    elif style == "obsidian":
        groups = f"background-color: {rgba(bg, 0.97)}; border-radius: 12px; border: 1px solid {rgba(accent, 0.23)}; padding: 0 6px; spacing: 1px;"
        buttons = "background-color: transparent !important; border: none; border-radius: 7px;"
        clock = f"color: {highlight} !important;"
    elif style == "ribbon":
        bar = f"background-color: {rgba(bg, 0.9)} !important; border-bottom: 3px solid {rgba(accent, 0.8)} !important;"
        buttons = "background-color: transparent !important; border: none; border-radius: 4px;"
        clock = f"color: {highlight} !important; border-bottom: 2px solid {highlight}; border-radius: 3px;"
    elif style == "telemetry":
        buttons = f"background-color: {rgba(bg, 0.98)} !important; border: 1px solid {rgba(accent, 0.45)}; border-left: 3px solid {accent}; border-radius: 5px;"
        clock = f"border-left-color: {highlight}; color: {highlight} !important;"
        groups = "spacing: 2px;"
    elif style == "stealth":
        bar = f"background-color: {rgba(bg, 0.72)} !important; border-bottom: 1px solid {rgba(accent, 0.13)} !important;"
        buttons = f"background-color: {rgba(bg, 0.42)} !important; border: 1px solid {rgba(accent, 0.12)}; border-radius: 10px;"
        clock = f"color: {accent} !important;"
    elif style == "orbit":
        groups = f"background-color: {rgba(bg, 0.88)}; border: 1px solid {rgba(accent, 0.38)}; border-radius: 999px; padding: 0 5px; spacing: 0;"
        buttons = "background-color: transparent !important; border: none; border-radius: 999px;"
        clock = f"background-color: {accent} !important; color: {bg} !important; border: 1px solid {highlight}; border-radius: 999px;"
    elif style == "metro":
        bar = f"background-color: {bg} !important;"
        groups = "spacing: 3px;"
        buttons = f"background-color: {rgba(accent, 0.12)} !important; border: 1px solid {rgba(accent, 0.24)}; border-top: 2px solid {accent}; border-radius: 4px;"
        clock = f"border-top-color: {highlight}; color: {highlight} !important;"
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
