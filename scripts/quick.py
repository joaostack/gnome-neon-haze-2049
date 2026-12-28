"""Apply selected local presets without provisioning packages or extensions."""
import ast
import os
import shutil

from scripts import install as app

PARTS = {
    "desktop": "GNOME, wallpaper, icons and Ptyxis",
    "panel": "Panel, dock, Astra Monitor and blur",
    "gtk": "GTK and Rewaita",
    "dev": "Starship, Fastfetch and Neovim",
    "code": "VS Code",
    "browsers": "Firefox and Chromium",
}


TARGETS = {**PARTS, "top-bar": "Top bar only", "firefox": "Firefox only"}


def firefox(theme):
    if not app.configure_firefox(theme):
        raise ValueError("No Firefox profiles updated.")


def desktop(theme, choice):
    interface = app.read_json(theme.config / "appearance.json")["org.gnome.desktop.interface"]
    folders = [app.DATA / "icons" / ast.literal_eval(interface[k]) for k in ("icon-theme", "cursor-theme")]
    if not all((folder / "index.theme").is_file() for folder in folders):
        app.install_icons(theme, provision=False)
    app.install_palette(theme)
    app.apply_appearance(app.install_wallpaper(theme, choice), theme)


def panel(theme, style):
    # Only apply per-theme overrides. Do not re-enable extensions or reset other preferences.
    for name in ("astra-monitor", "blur-my-shell", "dash-to-dock"):
        file = theme.config / "extensions" / (name + ".ini")
        app.load_dconf(f"/org/gnome/shell/extensions/{name}/", file.read_text())
    if app.USER_THEME in app.enabled_extensions():
        app.install_panel_theme(theme, style)
    else:
        print("User Themes disabled. Keeping the current panel theme.")


def apply(theme, parts, choice="default", *, dry_run=False, no_backup=False, style="capsules"):
    if not parts or not set(parts) <= TARGETS.keys() or (len(parts) > 1 and set(parts) - PARTS.keys()):
        raise ValueError("Invalid component selection.")
    if choice not in theme.wallpapers or (choice != "default" and "desktop" not in parts):
        raise ValueError("Wallpaper unavailable for this selection.")
    print("Local switch ·", theme.label)
    for name, description in TARGETS.items():
        if name in parts:
            print("  ▸", description)
    if "panel" in parts or "top-bar" in parts:
        print("Top bar:", app.panels.STYLES[style])
    if "desktop" in parts:
        print("Wallpaper:", theme.wallpaper_label(choice))
    if no_backup:
        print("Backups disabled. Previous settings may be lost.")
    if dry_run:
        print("No changes made.")
        return
    if os.geteuid() == 0:
        raise ValueError("Run as a normal user.")
    if set(parts) & {"desktop", "panel", "top-bar", "gtk"}:
        app.check_desktop()
    if "top-bar" in parts and app.USER_THEME not in app.enabled_extensions():
        raise ValueError("Enable the User Themes extension before switching top bars.")
    if "desktop" in parts and not app.papirus_available():
        raise ValueError("Papirus missing. Run neon install first.")
    if "gtk" in parts and (not shutil.which("flatpak") or
                           app.run("flatpak", "info", app.APP, check=False, capture=True).returncode):
        raise ValueError("Rewaita missing. Run neon install or omit gtk with --only.")
    with app.theme_operation(no_backup) as skipped:
        if app.BACKUP is not None:
            app.require_canonical(app.BACKUP)
            app.BACKUP.mkdir(mode=0o700, parents=True)
            print("Backup:", app.BACKUP)
        actions = {
            "desktop": lambda: desktop(theme, choice),
            "panel": lambda: panel(theme, style),
            "top-bar": lambda: app.install_panel_theme(theme, style),
            "firefox": lambda: firefox(theme),
            "gtk": lambda: app.apply_rewaita(theme),
            "dev": lambda: app.configure_developer(theme),
            "code": lambda: app.configure_vscode(theme, reuse=True),
            "browsers": lambda: app.configure_browsers(theme),
        }
        for name, action in actions.items():
            if name in parts:
                action()
        if skipped:
            return app.partial_result(skipped)
        print("Theme applied. Restart affected apps.")
