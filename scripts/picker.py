"""Optional keyboard-driven theme picker."""
from scripts import install as app
from scripts.catalog import Theme


def pick(*, dry_run=False):
    try:
        from scripts.tui import ThemePicker
    except ModuleNotFoundError as error:
        if error.name != "textual":
            raise
        name = app.choose_theme(None, allow_cleanup=False)
        action = "Preview" if dry_run else "Apply"
        return name if input(f"{action} {Theme(name).label}? [y/N] ").lower() == "y" else None
    return ThemePicker(dry_run=dry_run).run()
