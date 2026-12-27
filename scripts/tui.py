"""Interactive theme browser. Only the CLI applies the confirmed selection."""
from functools import lru_cache

from rich.style import Style
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Footer, Input, OptionList, Static

from scripts.catalog import THEMES, Theme


@lru_cache(maxsize=32)
def thumbnail(path, width, height):
    """Fit a local wallpaper into two vertical pixels per terminal cell."""
    try:
        from PIL import Image, ImageOps
        with Image.open(path) as source:
            source.draft("RGB", (width, height * 2))
            photo = ImageOps.fit(source.convert("RGB"), (width, height * 2))
    except (ImportError, OSError):
        return Text("Wallpaper preview unavailable", style="dim")
    result = Text(no_wrap=True)
    pixels = photo.load()
    for y in range(0, height * 2, 2):
        if y:
            result.append("\n")
        for x in range(width):
            top = "#" + bytes(pixels[x, y]).hex()
            bottom = "#" + bytes(pixels[x, y + 1]).hex()
            result.append("▀", Style(color=top, bgcolor=bottom))
    return result


class ThemePicker(App):
    BINDINGS = (
        ("slash", "search", "Search"), ("escape", "cancel", "Back"),
        ("q", "quit", "Quit"),
    )
    CSS = """
    Screen { background: #0b1018; color: #e4edf7; }
    #brand { background: #182333; padding: 0 2; height: 1; text-style: bold; }
    #library { width: 38%; min-width: 26; }
    Input { border: tall #24354a; background: #111b29; }
    Input:focus { border: tall #77dde0; }
    OptionList, #details { background: #111b29; border: round #33465e; padding: 0 1; }
    OptionList { height: 1fr; }
    OptionList:focus { border: round #77dde0; }
    OptionList > .option-list--option-highlighted { background: #284055; color: #ffffff; }
    #details { width: 1fr; }
    #title { text-style: bold; margin-bottom: 1; }
    #photo { height: auto; }
    #palette { margin-top: 1; }
    #apply { width: 100%; background: #77dde0; color: #0b1018; text-style: bold; }
    #apply:focus { border: tall white; }
    Footer { background: #182333; }
    Screen.narrow #body { layout: vertical; }
    Screen.narrow #library { width: 100%; height: 45%; }
    Screen.narrow #details { width: 100%; height: 1fr; }
    Screen.short #photo { display: none; }
    Screen.short #title, Screen.short #palette { margin: 0; }
    """

    def __init__(self, *, dry_run=False):
        super().__init__()
        self.dry_run = dry_run
        self.names = list(THEMES)

    def compose(self) -> ComposeResult:
        mode = "DRY RUN" if self.dry_run else "GNOME"
        yield Static(f"[#ffb86c]◢ NEON HAZE[/]  [#77dde0]2049[/]     /    {mode}", id="brand")
        with Horizontal(id="body"):
            with Vertical(id="library"):
                yield Input(placeholder="Search themes", id="search")
                yield OptionList()
            with Vertical(id="details"):
                with VerticalScroll():
                    yield Static(id="title")
                    yield Static(id="photo")
                    yield Static(id="palette")
                yield Button("Preview changes" if self.dry_run else "Apply theme", id="apply")
        yield Footer()

    def on_mount(self):
        self.filter_themes("")
        self.query_one(OptionList).focus()

    def on_resize(self, event):
        narrow = event.size.width < 64
        self.screen.set_class(narrow, "narrow")
        self.screen.set_class(event.size.height < (36 if narrow else 22), "short")
        self.call_after_refresh(self.show_theme)

    def action_search(self):
        self.query_one(Input).focus()

    def action_cancel(self):
        if self.query_one(OptionList).has_focus:
            self.exit()
        else:
            self.query_one(OptionList).focus()

    def on_input_changed(self, event):
        self.filter_themes(event.value.strip().casefold())

    def on_input_submitted(self):
        self.query_one(OptionList).focus()

    def filter_themes(self, term):
        options = self.query_one(OptionList)
        self.names = []
        rows = []
        for i, key in enumerate(THEMES, 1):
            t = Theme(key)
            if term in f"{t.label} {key} {t.color}".casefold():
                self.names.append(key)
                rows.append(f"[dim]{i:02}[/] [{t.accent}]██[/] {t.label}")
        options.clear_options().add_options(rows)
        options.border_title = f" Themes · {len(rows)} "
        options.highlighted = 0 if rows else None
        self.show_theme()

    def show_theme(self):
        index = self.query_one(OptionList).highlighted
        button = self.query_one(Button)
        title = self.query_one("#title", Static)
        photo = self.query_one("#photo", Static)
        palette = self.query_one("#palette", Static)
        button.disabled = index is None
        if index is None:
            title.update("No matching themes")
            photo.update("")
            palette.update("Press / to edit your search.")
            return
        t = Theme(self.names[index])
        button.styles.background = t.accent
        title.update(f"[{t.accent}]{t.label}[/]  [dim]/ {t.name}[/]")
        if photo.display:
            width = max(12, min(60, (photo.size.width or 32) - 2))
            photo.update(thumbnail(t.wallpaper_source("default"), width, min(12, width // 4, max(4, self.size.height - 16))))
        colors = (t.accent, t.highlight, t.bg)
        palette.update("  ".join(f"[{c}]██[/] {c}" for c in colors) +
                       f"\nPapirus · {t.color}   /   Wallpapers · {len(t.wallpapers)}\n\n"
                       "GNOME · GTK · Dev tools · Browsers\n" +
                       ("[bold]Simulation only[/]" if self.dry_run else "[#77dde0]✓ Automatic backup[/]"))

    def on_option_list_option_highlighted(self):
        self.show_theme()

    def on_option_list_option_selected(self):
        self.query_one(Button).focus()

    def on_button_pressed(self):
        index = self.query_one(OptionList).highlighted
        if index is not None:
            self.exit(self.names[index])
