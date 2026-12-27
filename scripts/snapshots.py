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
        raise ValueError(f"Caminho de backup redirecionado: {root}")
    return sorted(path for path in root.glob("*") if STAMP.fullmatch(path.name)
                  and not path.is_symlink() and path.is_dir() and not path.is_mount())


def files():
    yield from app.developer_files().values()
    yield app.CONF / "Code/User/settings.json"
    yield app.HOME / ".var/app" / app.APP / "data/prefs.json"
    yield app.DATA / "neon-haze-2049/chromium/manifest.json"
    for profile in app.firefox_profiles():
        yield profile / "chrome/neon-haze.css"
        yield profile / "chrome/userChrome.css"
        yield profile / "user.js"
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
    return (path.is_relative_to(app.HOME) and path.resolve() == path
            and (not path.exists() or path.is_file()))


def create():
    if os.geteuid() == 0:
        raise ValueError("Execute como usuário normal.")
    if app.BACKUP.resolve() != app.BACKUP:
        raise ValueError("Caminho de backup redirecionado.")
    app.BACKUP.mkdir(mode=0o700, parents=True)
    for path in files():
        if safe(path) and path.is_file():
            app.backup(path)
    for path, _ in scopes():
        app.snapshot_dconf(path)
    print("Backup criado:", app.BACKUP.name)


def dconf_plan(folder):
    for path, keys in scopes():
        source = folder / "dconf" / (path.strip("/").replace("/", "_") + ".ini")
        if not source.is_file():
            continue
        if source.resolve() != source:
            raise ValueError(f"Backup redirecionado: {source}")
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


def restore(identifier, dry_run):
    available = {path.name: path for path in entries(app.STATE)}
    if identifier not in available:
        raise ValueError("Backup desconhecido. Consulte neon backup --list.")
    folder = available[identifier]
    copies = []
    for target in files():
        if not target.is_relative_to(app.HOME):
            continue
        src = folder / "files" / target.relative_to(app.HOME)
        if not src.exists():
            continue
        if not safe(src) or not safe(target):
            raise ValueError(f"Arquivo redirecionado ou inválido: {target}")
        if not target.exists() or src.read_bytes() != target.read_bytes():
            copies.append((src, target))
    changes = list(dconf_plan(folder))
    print(f"Backup {identifier} · {len(copies)} arquivo(s) · {len(changes)} chave(s)")
    for _, path in copies:
        print("  Arquivo inteiro:", path)
    for key, value in changes:
        print("  Padrão:" if value is None else "  Restaurar:", key)
    if dry_run or not (copies or changes):
        print("Nenhuma alteração aplicada.")
        return
    if not sys.stdin.isatty() or os.geteuid() == 0:
        raise ValueError("Confirme a restauração em um terminal como usuário normal.")
    if input("Digite RESTAURAR para confirmar: ").strip() != "RESTAURAR":
        print("Cancelado.")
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
                        marker.write_bytes(target.read_bytes())
                        break
    for key, value in changes:
        if value is None:
            app.run("dconf", "reset", key)
        else:
            app.run("dconf", "write", key, value)
    print("Restauração concluída. Reabra os aplicativos.")
