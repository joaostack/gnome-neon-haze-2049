"""Unified Neon dashboard."""
from functools import lru_cache

from rich.style import Style
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Input,
    OptionList,
    Select,
    SelectionList,
    Static,
)

from scripts import install, panels, quick, snapshots
from scripts.catalog import THEMES, Theme
from scripts.operations import Review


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


class Options(ModalScreen):
    BINDINGS = (("escape", "dismiss", "Back"),)

    def __init__(self, section, theme, dry_run):
        super().__init__()
        self.section = section
        self.theme = theme
        self.dry_run = dry_run

    def compose(self):
        t = self.theme
        with Vertical(classes="card"):
            yield Static(f"[bold #77dde0]{self.section.upper()}[/]" + (f"   /   {t.label}" if t else ""))
            with VerticalScroll():
                if self.section == "backups":
                    try:
                        ids = [p.name for p in reversed(snapshots.entries(install.STATE))]
                    except (ValueError, OSError) as error:
                        yield Static(str(error), markup=False)
                        ids = []
                    yield Button("Create backup", id="backup")
                    if ids:
                        yield Static(f"Saved backups · {len(ids)}")
                        yield Select([(key, key) for key in ids], allow_blank=False, id="saved")
                        yield Button("Restore selected", id="restore")
                        yield Button("Delete all backups", id="clean", variant="error")
                    else:
                        yield Static("No backups available.")
                elif self.section == "system":
                    yield Button("Check dependencies", id="doctor")
                    yield Button("Update Neon", id="update")
                    yield Button("Uninstall Neon", id="uninstall", variant="error")
                else:
                    if self.section == "install":
                        yield Static("Installation")
                        yield Select([("Full setup", "full"), ("Icons and cursor", "icons"),
                                      ("Shell and developer tools", "dev"), ("Firefox and Chromium", "browsers")],
                                     id="mode", allow_blank=False)
                        yield Checkbox("Include GDM login screen", id="gdm")
                        yield Checkbox("Skip browsers", id="skip")
                    if self.section == "customize":
                        yield Select([("Choose components", "parts"), ("Top bar only", "top-bar"),
                                      ("Firefox only", "firefox")], allow_blank=False, id="scope")
                        yield Static("Select components with Space", id="hint")
                        yield SelectionList(*[(v, k, True) for k, v in quick.PARTS.items()], id="parts")
                    yield Static("Wallpaper", id="wall-label")
                    yield Select([(t.wallpaper_label(k), k) for k in t.wallpapers], id="wall", allow_blank=False)
                    yield Static("Top bar", id="bar-label")
                    yield Select([(v, k) for k, v in panels.STYLES.items()], id="bar", allow_blank=False)
                    yield Checkbox("Create backup", value=True, id="safe")
                    yield Button("Open wallpaper", id="open")
            with Horizontal(classes="actions"):
                yield Button("Back", id="back")
                if t:
                    yield Button("Simulate" if self.dry_run else "Review", id="review", variant="primary")

    def on_mount(self):
        self.sync_fields()
        first = {"customize": "#scope", "install": "#mode", "backups": "#backup", "system": "#doctor"}
        self.query_one(first.get(self.section, "#wall")).focus()

    def on_select_changed(self):
        self.sync_fields()

    def on_selection_list_selected_changed(self):
        self.sync_fields()

    def selected_parts(self):
        if self.section != "customize":
            return quick.PARTS
        scope = self.query_one("#scope", Select).value
        return self.query_one(SelectionList).selected if scope == "parts" else [scope]

    def sync_fields(self):
        if not self.theme:
            return
        full = self.section != "install" or self.query_one("#mode", Select).value == "full"
        parts = self.selected_parts()
        if self.section == "customize":
            for field in ("#hint", "#parts"):
                self.query_one(field).display = self.query_one("#scope", Select).value == "parts"
        for name in ("wall", "wall-label", "open"):
            self.query_one("#" + name).display = full and "desktop" in parts
        for name in ("bar", "bar-label"):
            self.query_one("#" + name).display = full and self.section != "wallpaper" and bool({"panel", "top-bar"}.intersection(parts))
        if self.section == "install":
            for name in ("gdm", "skip"):
                self.query_one("#" + name).display = full
        self.query_one("#review").disabled = not parts

    def arguments(self):
        args = [self.section, self.theme.name]
        if self.section == "install":
            mode = self.query_one("#mode", Select).value
            if mode != "full":
                args.append(f"--{mode}-only")
            else:
                if self.query_one("#gdm", Checkbox).value:
                    args.append("--gdm")
                if self.query_one("#skip", Checkbox).value:
                    args.append("--skip-browsers")
        elif self.section == "customize":
            args.extend(["--only", *self.selected_parts()])
        if self.query_one("#wall").display:
            args.extend(["--wallpaper", self.query_one("#wall", Select).value])
        if self.query_one("#bar").display:
            args.extend(["--top-bar", self.query_one("#bar", Select).value])
        if not self.query_one("#safe", Checkbox).value:
            args.append("--no-backup")
        return args

    def on_button_pressed(self, event):
        event.stop()
        key = event.button.id
        if key == "back":
            self.dismiss()
            return
        if key == "review":
            args = self.arguments()
        elif key == "open":
            args = ["preview", self.theme.name, "--wallpaper", self.query_one("#wall", Select).value, "--open"]
        elif key == "restore":
            args = ["restore", self.query_one("#saved", Select).value]
        elif key == "clean":
            args = ["backup", "--clean"]
        else:
            args = [key]
        self.app.push_screen(Review(args, self.dry_run), self.refresh_backups)

    def refresh_backups(self, _result):
        if self.section == "backups":
            self.refresh(recompose=True)


class Neon(App):
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = (
        ("f2", "section('install')", "Install"), ("f3", "section('customize')", "Customize"),
        ("f4", "section('backups')", "Backups"), ("f5", "section('system')", "System"),
        ("f6", "section('wallpaper')", "Wallpaper"),
        ("slash", "search", "Search"), ("escape", "cancel", "Back"),
        ("q", "quit", "Quit"),
    )
    CSS = """
    Screen { background: #0b1018; color: #e4edf7; }
    ModalScreen { align: center middle; background: #060b13 80%; }
    .card { width: 74; max-width: 100%; height: 92%; background: #111b29; border: round #77dde0; padding: 0 1; }
    .card Button { width: 100%; margin: 0; }
    .card .actions, #nav { height: 3; }
    .card .actions Button, #nav Button { width: 1fr; min-width: 5; }
    .card > Static { height: 2; text-style: bold; }
    .card .subtitle { color: #77dde0; margin-bottom: 1; }
    SelectionList { height: 8; }
    #nav Button { background: #192a3c; color: #c3dae9; }
    #nav Button:focus, #nav Button:hover { background: #30506a; }
    #brand { background: #182333; padding: 0 2; height: 1; text-style: bold; }
    #library { width: 38%; min-width: 26; }
    Input { border: tall #24354a; background: #111b29; }
    Input:focus { border: tall #77dde0; }
    #themes, #details { background: #111b29; border: round #33465e; padding: 0 1; }
    #themes { height: 1fr; }
    #themes:focus { border: round #77dde0; }
    #themes > .option-list--option-highlighted { background: #284055; color: #ffffff; }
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

    def __init__(self, *, dry_run=False, section=None, theme=None):
        super().__init__()
        self.dry_run = dry_run
        self.names = list(THEMES)
        self.initial = section, theme

    def compose(self) -> ComposeResult:
        mode = "DRY RUN" if self.dry_run else "GNOME"
        yield Static(f"[#ffb86c]◢ NEON HAZE[/]  [#77dde0]2049[/]     /    {mode}", id="brand")
        with Horizontal(id="nav"):
            yield Button("Install", id="install")
            yield Button("Customize", id="customize")
            yield Button("Wallpaper", id="wallpaper")
            yield Button("Backups", id="backups")
            yield Button("System", id="system")
        with Horizontal(id="body"):
            with Vertical(id="library"):
                yield Input(placeholder="Search themes", id="search")
                yield OptionList(id="themes")
            with Vertical(id="details"):
                with VerticalScroll():
                    yield Static(id="title")
                    yield Static(id="photo")
                    yield Static(id="palette")
                yield Button("Configure theme  →", id="apply")
        yield Footer()

    def on_mount(self):
        self.filter_themes("")
        section, theme = self.initial
        if theme:
            self.query_one(OptionList).highlighted = self.names.index(theme)
        self.query_one(OptionList).focus()
        if section and section != "preview":
            self.call_after_refresh(self.action_section, section)

    def on_resize(self, event):
        if isinstance(self.screen, ModalScreen):
            return
        narrow = event.size.width < 64
        labels = ("Setup", "Edit", "Photo", "Save", "Tools") if narrow else (
            "Install", "Customize", "Wallpaper", "Backups", "System")
        for button, label in zip(self.query("#nav Button"), labels, strict=True):
            button.label = label
        self.screen.set_class(narrow, "narrow")
        self.screen.set_class(event.size.height < (38 if narrow else 23), "short")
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
        button = self.query_one("#apply", Button)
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
            photo.update(thumbnail(t.wallpaper_source("default"), width, min(12, width // 4, max(4, self.size.height - 19))))
        colors = (t.accent, t.highlight, t.bg)
        palette.update("  ".join(f"[{c}]██[/] {c}" for c in colors) +
                       f"\nPapirus · {t.color}   /   Wallpapers · {len(t.wallpapers)}\n\n"
                       "GNOME · GTK · Dev tools · Browsers\n" +
                       ("[bold]Simulation only[/]" if self.dry_run else "[#77dde0]✓ Automatic backup[/]"))

    def on_option_list_option_highlighted(self):
        self.show_theme()

    def on_option_list_option_selected(self):
        self.query_one("#apply", Button).focus()

    def on_button_pressed(self, event):
        if event.button.id in {"install", "customize", "wallpaper", "backups", "system", "apply"}:
            self.action_section(event.button.id)

    def action_section(self, section):
        if isinstance(self.screen, ModalScreen):
            return
        theme = None
        if section not in ("system", "backups"):
            index = self.query_one(OptionList).highlighted
            if index is None:
                self.notify("Select a theme first.")
                return
            theme = Theme(self.names[index])
        self.push_screen(Options(section, theme, self.dry_run))
