"""Optional Textual interface. Exit with a theme ID, never mutate the desktop here."""
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Footer, Header, OptionList, Static

from scripts.catalog import THEMES, Theme


class ThemePicker(App):
    TITLE = "NEON HAZE  /  2049"
    SUB_TITLE = "Troca rápida"
    BINDINGS = (("q", "quit", "Sair"), ("escape", "quit", "Cancelar"))
    CSS = """
    Screen { background: #10151d; color: #e6ebf0; }
    Header, Footer { background: #202936; }
    OptionList { width: 46%; background: #141c28; border: round #41536b; }
    OptionList:focus { border: round #77dde0; }
    #details { padding: 1 2; height: 1fr; }
    #preview { height: 1fr; overflow-y: auto; }
    Button { width: 100%; }
    """
    names = tuple(THEMES)

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield OptionList(*(f"{i:02}  {Theme(k).label}" for i, k in enumerate(self.names, 1)))
            with Vertical(id="details"):
                yield Static(id="preview")
                yield Button("Aplicar tema", id="apply", variant="primary")
        yield Footer()

    def on_mount(self):
        self.query_one(OptionList).focus()
        self.show_theme(0)

    def show_theme(self, index):
        theme = Theme(self.names[index])
        colors = (theme.accent, theme.highlight, theme.bg)
        palette = "\n".join(f"[{c}]██████[/]  {c}" for c in colors)
        self.query_one("#preview", Static).update(
            f"[bold {theme.accent}]{theme.label}[/]\n\n{palette}\n\n"
            f"Papirus · {theme.color}\nFundos · {len(theme.wallpapers)}\n\n"
            f"neon preview {theme.name} --open\n\n"
            "Altera GNOME, GTK, painel, editores e navegadores. Backup ativado."
        )

    def on_option_list_option_highlighted(self, event):
        self.show_theme(event.option_index)

    def on_option_list_option_selected(self, event):
        self.query_one(Button).focus()

    def on_button_pressed(self):
        index = self.query_one(OptionList).highlighted
        if index is not None:
            self.exit(self.names[index])
