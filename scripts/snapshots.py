"""User snapshots. Restore only known theme settings, never arbitrary archive paths."""
import configparser
import os
import re
import sys

from scripts import install as app

STAMP = re.compile(r"[0-9]{8}-[0-9]{6}-[0-9]{6}")
INTERFACE = "/org/gnome/desktop/interface/"
BACKGROUND = "/org/gnome/desktop/background/"
PTYXIS = "/org/gnome/Ptyxis/"
SHELL = "/org/gnome/shell/"
EXT = SHELL + "extensions/"


def entries(state):
    root = state / "neon-haze-2049/backups"
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError(f"Redirected backup path: {root}")
    return sorted(path for path in root.glob("*") if STAMP.fullmatch(path.name)
                  and not path.is_symlink() and path.is_dir() and not path.is_mount())


def files():
    yield from app.developer_files().values()
    yield from app.vscode_settings_files()
    yield app.HOME / ".var/app" / app.APP / "data/prefs.json"
    yield app.DATA / "neon-haze-2049/chromium/manifest.json"
    for profile in app.firefox_profiles():
        yield profile / "chrome/neon-haze.css"
        yield profile / "chrome/userChrome.css"
        yield profile / "user.js"
    yield app.DATA / "flatpak/overrides/global"
    yield from app.cursor.files(app)
    yield from app.gtk_compat.files(app)
    for version in ("3", "4"):
        for name in app.GTK_FILES:
            yield app.CONF / f"gtk-{version}.0" / name


def parse_ini(text):
    config = configparser.ConfigParser(interpolation=None, delimiters=("=",), strict=True)
    config.optionxform = str
    config.read_string(text)
    return {(section, key): value for section in config for key, value in config[section].items()
            if section != "DEFAULT"}


def scopes():
    appearance = app.read_json(app.CONFIG / "appearance.json")
    yield INTERFACE, {("/", k) for k in appearance["org.gnome.desktop.interface"]}
    yield app.WM_PREFS, {("/", "button-layout")}
    yield BACKGROUND, {("/", "picture-uri"), ("/", "picture-uri-dark")}
    yield PTYXIS, {("/", k) for k in appearance["org.gnome.Ptyxis"]}
    yield SHELL, {("/", "enabled-extensions"), ("/", "disable-user-extensions")}
    yield EXT + "user-theme/", {("/", "name")}
    for f in sorted((app.CONFIG / "extensions").glob("*.ini")):
        keys = set(parse_ini(f.read_text()))
        if f.stem == "blur-my-shell":
            keys.add(("panel", "blur"))
        yield EXT + f.stem + "/", keys


def safe(path):
    try:
        app.require_managed(path, file_only=True)
        return True
    except ValueError:
        return False


def create():
    if os.geteuid() == 0:
        raise ValueError("Run as a normal user.")
    if app.BACKUP.resolve() != app.BACKUP:
        raise ValueError("Redirected backup path.")
    app.BACKUP.mkdir(mode=0o700, parents=True)
    for path in files():
        if safe(path) and path.is_file():
            app.backup(path)
    for path, _ in scopes():
        app.snapshot_dconf(path)
    print("Backup created:", app.BACKUP.name)


def dconf_plan(folder):
    for path, keys in scopes():
        source = folder / "dconf" / (path.strip("/").replace("/", "_") + ".ini")
        if not source.is_file():
            continue
        if source.resolve() != source:
            raise ValueError(f"Redirected backup: {source}")
        before = parse_ini(source.read_text())
        current = parse_ini(app.run("dconf", "dump", path, capture=True).stdout)
        if path == PTYXIS:
            profile_keys = app.read_json(app.CONFIG / "appearance.json")["ptyxis-profile"]
            profiles = {s for s, _ in before}
            keys.update((section, key) for section, key in before.keys() | current.keys()
                        if re.fullmatch(r"Profiles/[A-Za-z0-9_-]+", section)
                        and key in profile_keys and section in profiles)
        for section, key in sorted(keys):
            old = before.get((section, key))
            if old != current.get((section, key)):
                prefix = "" if section == "/" else section + "/"
                yield path + prefix + key, old


def restore(identifier, dry_run, *, prompt=None):
    available = {path.name: path for path in entries(app.STATE)}
    if identifier not in available:
        raise ValueError("Unknown backup. Run neon backup --list.")
    folder = available[identifier]
    copies = []
    for target in files():
        try:
            src = folder / app.backup_slot(target)
        except ValueError:
            continue
        # Validate the source even with a redirected parent or dangling link.
        app.require_canonical(src)
        if not src.exists():
            continue
        if not src.is_file() or not safe(target):
            raise ValueError(f"Redirected or invalid file: {target}")
        if not target.exists() or src.read_bytes() != target.read_bytes():
            copies.append((src, target))
    changes = list(dconf_plan(folder))
    print(f"Backup {identifier} · {len(copies)} file(s) · {len(changes)} key(s)")
    for _, path in copies:
        print("  Entire file:", path)
    for key, value in changes:
        print("  Default:" if value is None else "  Restore:", key)
    if dry_run or not (copies or changes):
        print("No changes made.")
        return
    if not sys.stdin.isatty() or os.geteuid() == 0:
        raise ValueError("Confirm restore in a terminal as a normal user.")
    if (prompt or input)("Type RESTORE to confirm: ").strip() != "RESTORE":
        print("Cancelled.")
        return
    create()
    for src, target in copies:
        app.put(src, target)
        for name, dest in app.developer_files().items():
            if dest != target:
                continue
            marker = app.STATE / "neon-haze-2049/developer" / name / "installed"
            if safe(marker) and marker.is_file():
                for theme in app.THEMES:
                    saved = marker.with_name("original")
                    original = saved.read_text() if safe(saved) and saved.is_file() else ""
                    if app.render_developer(app.Theme(theme), name, original) == target.read_text():
                        app.replace_file(marker, lambda tmp: tmp.write_bytes(target.read_bytes()), preserve_mode=True)
                        break
    for key, value in changes:
        if value is None:
            app.run("dconf", "reset", key)
        else:
            app.run("dconf", "write", key, value)
    print("Restore complete. Restart your apps.")
