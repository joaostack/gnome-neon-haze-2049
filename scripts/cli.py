"""Command line entry point for Neon Haze 2049."""
import argparse
import configparser
import os
import shutil
import subprocess
import sys

from scripts import install as app
from scripts import quick, snapshots
from scripts.catalog import ROOT, THEMES, Theme


def parser():
    p = argparse.ArgumentParser(prog="neon", description="Neon Haze 2049 · GNOME theme manager")
    commands = p.add_subparsers(dest="command", metavar="command")
    descriptions = {
        "themes": "List themes and palettes", "preview": "Preview colors and wallpaper",
        "install": "Run a full or partial installation", "apply": "Switch themes locally",
        "customize": "Select components to change", "wallpaper": "Change only the wallpaper",
        "backup": "Create, list or delete backups", "restore": "Restore a backup",
        "doctor": "Check dependencies and assets", "update": "Update the checkout by fast-forward",
        "uninstall": "Uninstall with confirmation", "tui": "Open the interactive picker",
    }
    for cmd, desc in descriptions.items():
        sub = commands.add_parser(cmd, help=desc, description=desc)
        if cmd in ("install", "apply", "preview", "customize", "wallpaper"):
            sub.add_argument("theme", choices=THEMES, nargs="?", metavar="THEME")
            sub.add_argument("--wallpaper", metavar="WALLPAPER")
            if cmd != "preview":
                sub.add_argument("--no-backup", action="store_true")
        if cmd in ("apply", "customize"):
            sub.add_argument("--only", nargs="+", choices=quick.PARTS, help="Components to apply")
        if cmd == "preview":
            sub.add_argument("--open", action="store_true", help="Open photo with xdg-open")
        if cmd == "install":
            sub.set_defaults(mode="full")
            modes = sub.add_mutually_exclusive_group()
            for name, help_text in (("icons", "Icons and cursor"), ("dev", "Shell and developer tools"),
                                    ("browsers", "Firefox and Chromium")):
                modes.add_argument(f"--{name}-only", dest="mode", action="store_const", const=name, help=help_text)
            sub.add_argument("--gdm", action="store_true")
            sub.add_argument("--skip-browsers", action="store_true")
        if cmd == "backup":
            group = sub.add_mutually_exclusive_group()
            group.add_argument("--list", action="store_true")
            group.add_argument("--clean", action="store_true")
        if cmd == "restore":
            sub.add_argument("identifier", metavar="ID")
        if cmd not in ("themes", "doctor", "preview"):
            sub.add_argument("--dry-run", action="store_true")
    return p


def swatch(t):
    return "".join(app.colored("███", c) for c in (t.bg, t.accent, t.highlight))


def themes():
    try:
        from rich.console import Console
        from rich.table import Table
    except ImportError:
        for i, k in enumerate(THEMES, 1):
            t = Theme(k)
            print(f"{i:2}  {swatch(t)}  {t.label:17} {k:8} {t.accent}")
        return
    table = Table("#", "Palette", "Theme", "CLI", "Accent", title="Neon Haze 2049", box=None)
    for i, k in enumerate(THEMES, 1):
        t = Theme(k)
        colors = "".join(f"[{c}]███[/]" for c in (t.bg, t.accent, t.highlight))
        table.add_row(str(i), colors, t.label, k, t.accent)
    Console().print(table)


def preview(theme, choice, open_photo):
    photo = theme.wallpaper_source(choice)
    print(theme.label, swatch(theme), theme.bg, theme.accent, theme.highlight)
    print("Wallpapers:", ", ".join(theme.wallpapers))
    print(photo)
    if not photo.is_file():
        raise ValueError("Wallpaper missing.")
    if open_photo:
        app.run("xdg-open", str(photo))
    elif sys.stdout.isatty() and shutil.which("magick") and "NO_COLOR" not in os.environ:
        width = min(80, shutil.get_terminal_size().columns - 1)
        if width < 8:
            return
        rows = max(2, round(width * 9 / 32))
        pixels = subprocess.check_output(["magick", str(photo), "-resize", f"{width}x{rows*2}!",
                                          "-depth", "8", "rgb:-"])
        for y in range(0, rows * 2, 2):
            line = []
            for x in range(width):
                n = (y * width + x) * 3
                m = n + width * 3
                top = ";".join(map(str, pixels[n:n+3]))
                bottom = ";".join(map(str, pixels[m:m+3]))
                line.append(f"\033[38;2;{top};48;2;{bottom}m▀")
            print("".join(line) + "\033[0m")


def doctor():
    required = ("gnome-shell", "gsettings", "dconf", "gnome-extensions", "flatpak", "fc-cache")
    missing = []
    for cmd in (*required, "starship", "eza", "zsh", "nvim", "fastfetch", "code", "magick"):
        path = shutil.which(cmd)
        if not path and cmd in required:
            missing.append(cmd)
        print(f"{cmd:18} {path or ('missing' if cmd in required else 'optional, missing')}")
    if shutil.which("gsettings") and "color-scheme" not in app.schema_keys("org.gnome.desktop.interface", check=False):
        missing.append("color-scheme")
    if shutil.which("flatpak") and app.run("flatpak", "info", app.APP, capture=True, check=False).returncode:
        missing.append("Rewaita")
    if not app.papirus_available():
        missing.append("Papirus-Dark")
    for name in THEMES:
        t = Theme(name)
        if not all(t.wallpaper_source(w).is_file() for w in t.wallpapers):
            missing.append(f"{name} wallpaper")
    print(f"{len(THEMES)} themes · {app.detect_manager() or 'unknown package manager'}")
    if missing:
        print("Missing:", ", ".join(missing))
    return int(bool(missing))


def update(dry_run):
    def git(*args):
        return app.run("git", "-C", str(ROOT), *args, capture=True).stdout.strip()
    if git("status", "--porcelain") or git("branch", "--show-current") != "main":
        raise ValueError("Updates require a clean main branch.")
    if dry_run:
        print("git pull --ff-only origin main")
    else:
        app.run("git", "-C", str(ROOT), "pull", "--ff-only", "origin", "main")


def dispatch(args):
    cmd = args.command
    if cmd == "themes":
        return themes()
    if cmd == "doctor":
        return doctor()
    if cmd == "update":
        return update(args.dry_run)
    if cmd == "backup":
        if args.clean:
            return app.clean_backups(args.dry_run)
        if args.list:
            items = snapshots.entries(app.STATE)
            for path in reversed(items):
                print(path.name)
            if not items:
                print("No backups found.")
        elif args.dry_run:
            print("Would create:", app.BACKUP)
        else:
            snapshots.create()
        return
    if cmd == "restore":
        return snapshots.restore(args.identifier, args.dry_run)
    if cmd == "uninstall":
        return app.uninstall(args.dry_run)
    if cmd is None or cmd == "tui":
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            return themes()
        from scripts.picker import pick
        name = pick(dry_run=getattr(args, "dry_run", False))
        if name:
            return quick.apply(Theme(name), quick.PARTS, dry_run=getattr(args, "dry_run", False))
        return
    if not args.theme and not sys.stdin.isatty():
        raise ValueError("Specify a theme. Run neon themes for a list.")
    menu = cmd == "install" and args.mode == "full" and not (
        args.gdm or args.skip_browsers or args.wallpaper or args.no_backup)
    selected = args.theme or app.choose_theme(None, allow_cleanup=menu)
    if selected == "uninstall":
        return app.uninstall(args.dry_run)
    if selected == "clean-backups":
        return app.clean_backups(args.dry_run)
    theme = Theme(selected)
    interactive = (cmd == "wallpaper" or (cmd == "install" and args.mode == "full" and not args.theme))
    choice = app.choose_wallpaper(theme, args.wallpaper, interactive and sys.stdin.isatty())
    if cmd == "preview":
        return preview(theme, choice, args.open)
    if cmd == "wallpaper":
        return app.install(theme, choice, mode="wallpaper", dry_run=args.dry_run, no_backup=args.no_backup)
    if cmd == "install":
        return app.install(theme, choice, mode=args.mode, dry_run=args.dry_run,
                           no_backup=args.no_backup, gdm=args.gdm, skip_browsers=args.skip_browsers)
    parts = args.only
    if cmd == "customize" and not parts:
        if not sys.stdin.isatty():
            raise ValueError("Select components with --only.")
        for key, desc in quick.PARTS.items():
            print(f"{key:10} {desc}")
        parts = input("Space-separated components: ").split()
        if not parts:
            return
    return quick.apply(theme, parts or quick.PARTS, choice, dry_run=args.dry_run, no_backup=args.no_backup)


def main(argv=None):
    try:
        root = parser()
        args = root.parse_args(argv)
        if args.command == "install" and args.mode != "full" and (
                args.gdm or args.skip_browsers or args.wallpaper is not None):
            root.error("--gdm, --skip-browsers and --wallpaper require a full install.")
        return dispatch(args) or 0
    except (KeyboardInterrupt, EOFError):
        print("Cancelled.", file=sys.stderr)
        return 130
    except (OSError, RuntimeError, ValueError, configparser.Error, subprocess.CalledProcessError) as exc:
        print("neon:", exc, file=sys.stderr)
        if getattr(exc, "stderr", None):
            print(exc.stderr, file=sys.stderr)
        return 1
