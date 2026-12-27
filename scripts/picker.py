"""Start the unified terminal interface."""


def launch(*, dry_run=False, section=None, theme=None):
    try:
        from scripts.tui import Neon
    except ModuleNotFoundError as error:
        if error.name != "textual":
            raise
        raise RuntimeError("Install the interface with python3 -m pip install -r requirements-tui.txt") from error
    Neon(dry_run=dry_run, section=section, theme=theme).run()
