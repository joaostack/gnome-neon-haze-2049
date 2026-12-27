"""Optional keyboard-driven theme picker."""
from scripts import install as app
from scripts.catalog import Theme


def pick():
    try:
        from scripts.tui import ThemePicker
    except ModuleNotFoundError as error:
        if error.name != "textual":
            raise
        name = app.choose_theme(None, allow_cleanup=False)
        return name if input(f"Aplicar {Theme(name).label}? [s/N] ").lower() == "s" else None
    return ThemePicker().run()
