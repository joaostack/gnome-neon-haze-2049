"""Theme registry and paths shared by both entry points."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
CONFIG = ROOT / "config"

# Menu order also determines the default for an unattended install.
THEMES = {
    # label, folder color, accent, highlight, background, extra wallpapers
    "classic": ("Neon Haze Noir", "Laranja", "#ffb86c", "#77dde0", "#10151d", ("monsoon", "eclipse", "original")),
    "matrix": ("Matrix Black", "Verde", "#50fa90", "#47e1b1", "#0b0e0c", ("relay", "signal")),
    "arctic": ("Arctic Pulse", "Azul", "#74caff", "#bdefff", "#0b1625", ()),
    "sakura": ("Sakura Dusk", "Rosa", "#ff91bd", "#ffd5dc", "#21131e", ()),
    "violet": ("Violet Orbit", "Roxo", "#ba98ff", "#80efff", "#17132a", ()),
    "ember": ("Ember Core", "Vermelho", "#ff646a", "#ffba81", "#200f14", ()),
    "abyss": ("Abyss Tide", "Verde-água", "#44e2cf", "#a0ffdc", "#081d20", ()),
    "dune": ("Dune Afterglow", "Laranja", "#ffab72", "#ffdec0", "#241514", ()),
    "mist": ("Mist Grove", "Verde", "#a1c697", "#d7e5cb", "#111c18", ()),
    "pacific": ("Pacific Crest", "Verde-água", "#64dbce", "#ffc889", "#092128", ()),
    "lunar": ("Lunar Lake", "Roxo", "#b7afff", "#ffccba", "#151626", ()),
    "tokyo": ("Tokyo Bloom", "Rosa", "#ff74b9", "#75eaff", "#210f22", ()),
    "cipher": ("Cipher Green", "Verde", "#65db93", "#ade4cf", "#091611", ()),
    "trace": ("Trace Copper", "Laranja", "#e2ac68", "#a0c9dc", "#111926", ()),
    "red": ("Red Team", "Vermelho", "#ff7873", "#e2c4b7", "#180f13", ()),
    "slate": ("Slate Office", "Azul", "#bdc9d6", "#d7dce1", "#16191c", ()),
    "cobalt": ("Cobalt Tower", "Azul", "#81aee2", "#c0dae9", "#101b2b", ()),
    "alpine": ("Alpine Quiet", "Verde-água", "#96c6b9", "#e3ddc7", "#151c1b", ()),
    "walnut": ("Walnut Studio", "Laranja", "#d6ae82", "#eee0c8", "#201914", ()),
    "harbor": ("Harbor Blue", "Azul", "#8db6cd", "#c6e4e7", "#0c1a23", ()),
    "oxford": ("Oxford Ink", "Vermelho", "#d29599", "#e2cba1", "#1c1519", ()),
    "shoji": ("Shoji Moss", "Verde", "#a1c5a9", "#dfdec1", "#101c19", ()),
    "span": ("Span Silver", "Roxo", "#b9b5d0", "#e2dfe8", "#1b1b24", ()),
}

# Reuse the matching Papirus and cursor bundles.
ICON_SOURCES = {
    "dune": "classic", "mist": "matrix", "pacific": "abyss", "lunar": "violet", "tokyo": "sakura",
    "cipher": "matrix", "trace": "classic", "red": "ember",
    "slate": "arctic", "cobalt": "arctic", "alpine": "abyss",
    "walnut": "classic", "harbor": "arctic", "oxford": "ember",
    "shoji": "matrix", "span": "violet",
}


class Theme:
    def __init__(self, name):
        self.name = name
        self.root = ROOT if name == "classic" else ROOT / "themes" / name
        self.assets = self.root / "assets"
        self.config = self.root / "config"
        self.label, self.color, self.accent, self.highlight, self.bg, extra = THEMES[name]
        self.slug = self.label.lower().replace(" ", "-")
        self.palette = "NeonHaze-Noir" if name == "classic" else self.label.replace(" ", "-")
        self.wallpapers = ("default", *extra)
        self.default_file = "cyberpunk.jpg" if name == "classic" else f"{name}.jpg"

    def wallpaper_source(self, choice):
        if choice == "default":
            return self.assets / ("cyberpunk.jpg" if self.name == "classic" else "wallpaper.jpg")
        if choice == "original" and self.name == "classic":
            return self.assets / "wallpaper.jpg"
        return self.assets / "wallpapers" / f"{choice}.jpg"

    def wallpaper_label(self, choice):
        if choice == "default":
            return "Cyberpunk" if self.name == "classic" else "Original"
        return choice.title()
