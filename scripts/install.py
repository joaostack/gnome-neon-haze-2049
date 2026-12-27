#!/usr/bin/env python3
"""Install Neon Haze 2049 on GNOME, without replacing user data."""
import argparse
import ast
import configparser
import datetime
import json
import os
import platform
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
CONFIG = ROOT / "config"
HOME = Path.home()
DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))
CONF = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
STATE = Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state"))
APP = "io.github.swordpuffin.rewaita"
EGO = "https://extensions.gnome.org"
USER_THEME = "user-theme@gnome-shell-extensions.gcampax.github.com"
PANEL_MARKER = ".neon-haze-panel"
GTK_FILES = ("gtk.css", "rewaita.css", "gtk-persistant.css")
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
BACKUP = STATE / "neon-haze-2049" / "backups" / STAMP


# Menu order also determines the default for an unattended install.
THEMES = {
    # label, folder color, accent, highlight, background, extra wallpapers
    "classic": ("Neon Haze Noir", "Laranja", "#ffb86c", "#77dde0", "#10151d", ("monsoon", "eclipse", "original")),
    "matrix": ("Matrix Black", "Verde", "#50fa90", "#47e1b1", "#0b0e0c", ("relay", "signal")),
    "arctic": ("Arctic Pulse", "Azul", "#74caff", "#bdefff", "#0b1625", ()),
    "sakura": ("Sakura Dusk", "Rosa", "#ff91bd", "#ffd5dc", "#21131e", ()),
    "violet": ("Violet Orbit", "Roxo", "#ba98ff", "#80efff", "#17132a", ()),
    "ember": ("Ember Core", "Vermelho", "#ff646a", "#ffba81", "#200f14", ()),
    "abyss": ("Abyss Tide", "Verde-água", "#44e2cf", "#a0ffdc", "#081d20", ()),
    "dune": ("Dune Afterglow", "Laranja", "#ffab72", "#ffdec0", "#241514", ()),
    "mist": ("Mist Grove", "Verde", "#a1c697", "#d7e5cb", "#111c18", ()),
    "pacific": ("Pacific Crest", "Verde-água", "#64dbce", "#ffc889", "#092128", ()),
    "lunar": ("Lunar Lake", "Roxo", "#b7afff", "#ffccba", "#151626", ()),
    "tokyo": ("Tokyo Bloom", "Rosa", "#ff74b9", "#75eaff", "#210f22", ()),
    "cipher": ("Cipher Green", "Verde", "#65db93", "#ade4cf", "#091611", ()),
    "trace": ("Trace Copper", "Laranja", "#e2ac68", "#a0c9dc", "#111926", ()),
    "red": ("Red Team", "Vermelho", "#ff7873", "#e2c4b7", "#180f13", ()),
    "slate": ("Slate Office", "Azul", "#bdc9d6", "#d7dce1", "#16191c", ()),
    "cobalt": ("Cobalt Tower", "Azul", "#81aee2", "#c0dae9", "#101b2b", ()),
    "alpine": ("Alpine Quiet", "Verde-água", "#96c6b9", "#e3ddc7", "#151c1b", ()),
    "walnut": ("Walnut Studio", "Laranja", "#d6ae82", "#eee0c8", "#201914", ()),
    "harbor": ("Harbor Blue", "Azul", "#8db6cd", "#c6e4e7", "#0c1a23", ()),
    "oxford": ("Oxford Ink", "Vermelho", "#d29599", "#e2cba1", "#1c1519", ()),
    "shoji": ("Shoji Moss", "Verde", "#a1c5a9", "#dfdec1", "#101c19", ()),
    "span": ("Span Silver", "Roxo", "#b9b5d0", "#e2dfe8", "#1b1b24", ()),
}

# Reuse the matching Papirus and cursor bundles.
ICON_SOURCES = {
    "dune": "classic", "mist": "matrix", "pacific": "abyss", "lunar": "violet", "tokyo": "sakura",
    "cipher": "matrix", "trace": "classic", "red": "ember",
    "slate": "arctic", "cobalt": "arctic", "alpine": "abyss",
    "walnut": "classic", "harbor": "arctic", "oxford": "ember",
    "shoji": "matrix", "span": "violet",
}


class Theme:
    def __init__(self, name):
        self.name = name
        self.root = ROOT if name == "classic" else ROOT / "themes" / name
        self.assets = self.root / "assets"
        self.config = self.root / "config"
        self.label, self.color, self.accent, self.highlight, self.bg, extra = THEMES[name]
        self.slug = self.label.lower().replace(" ", "-")
        self.palette = "NeonHaze-Noir" if name == "classic" else self.label.replace(" ", "-")
        self.wallpapers = ("default", *extra)
        self.default_file = "cyberpunk.jpg" if name == "classic" else f"{name}.jpg"

    def wallpaper_source(self, choice):
        if choice == "default":
            return self.assets / ("cyberpunk.jpg" if self.name == "classic" else "wallpaper.jpg")
        if choice == "original" and self.name == "classic":
            return self.assets / "wallpaper.jpg"
        return self.assets / "wallpapers" / f"{choice}.jpg"

    def wallpaper_label(self, choice):
        if choice == "default":
            return "Cyberpunk" if self.name == "classic" else "Original"
        return choice.title()


def colored(text, color, bold=False):
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ or os.getenv("TERM") == "dumb":
        return text
    r, g, b = bytes.fromhex(color[1:])
    weight = "1;" if bold else ""
    return f"\033[{weight}38;2;{r};{g};{b}m{text}\033[0m"


def prompt(label):
    try:
        return input(colored(label, "#c7d8ee", True)).strip().lower()
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\nInstalação cancelada.") from None


def choose_theme(requested, allow_cleanup=True):
    if requested or not sys.stdin.isatty():
        return requested or "classic"
    width = shutil.get_terminal_size().columns
    rule = colored("─" * min(54, max(12, width - 6)), "#566680")
    print("\n  " + colored("◢ NEON HAZE", "#ffb86c", True) + colored("  2049", "#77dde0", True))
    print("  GNOME   /   Papirus-Dark\n  " + rule)
    options = {}
    for i, name in enumerate(THEMES, 1):
        theme = Theme(name)
        options[str(i)] = name
        swatch = "".join(colored("██", c) for c in (theme.bg, theme.accent, theme.highlight))
        title = colored(f"{theme.label:16}", theme.accent, True)
        detail = f"  {theme.color}" if width >= 46 else ""
        if i == 1 and width >= 56:
            detail += "   · padrão"
        print(f" {i:2d}  {swatch}  {title}{detail}")
    print("  " + rule)
    if allow_cleanup:
        print(colored("  0  Restaurar GNOME e remover temas", "#ff818d"))
        options["0"] = "uninstall"
        print("  b  Limpar backups do usuário")
        options["b"] = "clean-backups"
    print("  q  Sair sem alterações\n")
    while True:
        choice = prompt("  Tema [1] › ") or "1"
        if choice == "q":
            raise SystemExit(0)
        if choice in options:
            return options[choice]
        print(colored("  Opção inválida. Escolha um número do menu.", "#ff818d"))


def choose_wallpaper(theme, requested, interactive):
    if requested:
        if requested not in theme.wallpapers:
            raise ValueError(f"{theme.label}: escolha entre {', '.join(theme.wallpapers)}")
        return requested
    if not interactive or len(theme.wallpapers) == 1:
        return "default"
    print(colored(f"\n  {theme.label}  /  Papel de parede", theme.accent, True))
    for number, name in enumerate(theme.wallpapers, 1):
        print(f"  {number}  {theme.wallpaper_label(name)}" + (" (padrão)" if number == 1 else ""))
    while True:
        choice = prompt("  Fundo [1] › ") or "1"
        if choice == "q":
            raise SystemExit(0)
        if choice in {str(n) for n in range(1, len(theme.wallpapers) + 1)}:
            return theme.wallpapers[int(choice) - 1]
        print(colored("  Opção inválida.", "#ff818d"))


def install_wallpaper(theme, choice):
    source = theme.wallpaper_source(choice)
    name = theme.default_file if choice == "default" else f"{theme.slug}-{choice}{source.suffix}"
    target = DATA / "neon-haze-2049" / name
    put(source, target)
    return target


def run(*args, check=True, capture=False, input=None):
    return subprocess.run(args, check=check, text=True, input=input,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def backup(path):
    """Store only changed files; no browser databases or full home snapshots."""
    if BACKUP is None or not (path.exists() or path.is_symlink()):
        return
    rel = path.relative_to(HOME)
    target = BACKUP / "files" / rel
    if target.exists() or target.is_symlink():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if path.is_dir() and not path.is_symlink():
        shutil.copytree(path, target, symlinks=True)
    else:
        shutil.copy2(path, target, follow_symlinks=False)


def put(src, dest):
    backup(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)


def write(dest, content):
    backup(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")


def load_dconf(path, contents):
    snapshot_dconf(path)
    run("dconf", "load", path, input=contents)


def snapshot_dconf(path):
    if BACKUP is None:
        return
    target = BACKUP / "dconf" / (path.strip("/").replace("/", "_") + ".ini")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text(run("dconf", "dump", path, capture=True).stdout)


def settings(schema, values):
    for key, value in values.items():
        run("gsettings", "set", schema, key, value)


PACKAGES = {
    "dnf": ("dconf", "gnome-shell-extension-places-menu", "adw-gtk3-theme", "ptyxis", "python3-gobject"),
    "apt-get": ("dconf-cli", "gnome-shell-extensions", "libglib2.0-bin"),
    "pacman": ("dconf", "gnome-shell-extensions", "adw-gtk-theme", "ptyxis", "glib2"),
}
INSTALL = {
    "dnf": ("dnf", "install", "-y"),
    "apt-get": ("apt-get", "install", "-y", "--no-remove"),
    "pacman": ("pacman", "-S", "--needed"),
}


def detect_manager():
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        return None
    families = {"fedora": "dnf", "ubuntu": "apt-get", "debian": "apt-get", "arch": "pacman"}
    for name in [release.get("ID", ""), *release.get("ID_LIKE", "").split()]:
        if name.lower() in families:
            return families[name.lower()]
    return None


def package_installed(manager, package):
    if manager == "apt-get":
        status = run("dpkg-query", "-W", "-f=${db:Status-Status}", package, check=False, capture=True)
        return status.returncode == 0 and status.stdout.strip() == "installed"
    query = ("rpm", "-q") if manager == "dnf" else ("pacman", "-Q")
    return run(*query, package, check=False, capture=True).returncode == 0


def install_packages(icons_only=False):
    manager = detect_manager()
    if not manager or not shutil.which(manager):
        raise SystemExit("Gerenciador indisponível. Use Fedora, Ubuntu, Debian ou Arch com GNOME.")
    packages = [] if icons_only else ["flatpak", "fontconfig", *PACKAGES[manager]]
    if icons_only or not papirus_available():
        packages.append("papirus-icon-theme")
    if manager == "apt-get" and not icons_only:
        if run("apt-cache", "show", "ptyxis", check=False, capture=True).returncode == 0:
            packages.append("ptyxis")
    missing = [name for name in packages if not package_installed(manager, name)]
    if missing:
        print("  ▸", manager, "·", ", ".join(missing), flush=True)
        run("sudo", *INSTALL[manager], *missing)


def check_desktop():
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    if not shutil.which("gnome-shell") or (desktop != [""] and "GNOME" not in desktop):
        raise SystemExit("Abra uma sessão GNOME para instalar o tema completo.")
    if "color-scheme" not in schema_keys("org.gnome.desktop.interface"):
        raise SystemExit("A instalação completa requer GNOME com suporte a color-scheme (42+).")


ICON_MARKER = ".neon-haze-managed"


def papirus_available():
    for root in (DATA / "icons", HOME / ".icons", Path("/usr/local/share/icons"), Path("/usr/share/icons")):
        base = root / "Papirus-Dark"
        if (base / "index.theme").is_file():
            if not (base / "48x48/apps").is_dir():
                raise SystemExit(f"Papirus-Dark incompleto em {base}. Verifique a base Papirus.")
            return True
    return False


def ensure_papirus():
    if papirus_available():
        return
    install_packages(icons_only=True)
    if not papirus_available():
        raise SystemExit("Papirus-Dark indisponível após a instalação. Verifique papirus-icon-theme.")


def install_icon_dir(source, icons):
    dest = icons / source.name
    if source.name.startswith("Papirus-Dark-NeonHaze-"):
        (source / ICON_MARKER).touch()
    if shutil.which("gtk-update-icon-cache"):
        run("gtk-update-icon-cache", "-f", "-t", str(source), capture=True)
    if dest.exists() or dest.is_symlink():
        # The temporary extraction directory is discarded on exit.
        old = (source.parent / "previous" if BACKUP is None else BACKUP / "replaced-icons") / source.name
        old.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dest), str(old))
    source.rename(dest)


def install_icons(theme):
    icons = DATA / "icons"
    icons.mkdir(parents=True, exist_ok=True)
    interface = read_json(theme.config / "appearance.json")["org.gnome.desktop.interface"]
    variant = ast.literal_eval(interface["icon-theme"])
    cursor = ast.literal_eval(interface["cursor-theme"])
    with tempfile.TemporaryDirectory(dir=icons) as temp:
        source_theme = Theme(ICON_SOURCES.get(theme.name, theme.name))
        bundle = "icons.tar.gz" if source_theme.name == "classic" else "icons.tar.xz"
        with tarfile.open(source_theme.assets / bundle) as archive:
            archive.extractall(temp, filter="data")
        source = Path(temp) / variant
        if not all(path.is_file() for path in (
            source / "index.theme", source / "48x48/places/folder.svg",
            Path(temp) / cursor / "index.theme", Path(temp) / cursor / "cursors/left_ptr",
        )):
            raise RuntimeError(f"Incomplete icon bundle: {theme.label}")
        dest = icons / variant
        if (dest.exists() or dest.is_symlink()) and not (dest / "index.theme").is_file():
            raise SystemExit(f"Variante incompleta preservada em {dest}")
        ensure_papirus()
        if not dest.exists():
            install_icon_dir(source, icons)
        install_icon_dir(Path(temp) / cursor, icons)


def apply_icons(theme):
    schema = "org.gnome.desktop.interface"
    interface = read_json(theme.config / "appearance.json")[schema]
    snapshot_dconf("/org/gnome/desktop/interface/")
    settings(schema, {k: interface[k] for k in ("icon-theme", "cursor-theme", "cursor-size")})


def install_assets(theme):
    install_icons(theme)
    for folder in (ASSETS / "fonts").iterdir():
        for font in folder.iterdir():
            put(font, DATA / "fonts" / ("NeonHaze-2049-" + folder.name) / font.name)
    run("fc-cache", "-f")
    put(theme.assets / f"ptyxis/{theme.palette}.palette",
        DATA / f"org.gnome.Ptyxis/palettes/{theme.palette}.palette")


def schema_keys(schema, *, check=True):
    result = run("gsettings", "list-keys", schema, capture=True, check=check)
    return set(result.stdout.splitlines()) if not result.returncode else set()


def has_accent():
    return "accent-color" in schema_keys("org.gnome.desktop.interface")


def install_rewaita(theme):
    if run("flatpak", "info", APP, check=False, capture=True).returncode:
        run("flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
            "https://flathub.org/repo/flathub.flatpakrepo")
        run("flatpak", "install", "--user", "-y", "flathub", APP)
    if shutil.which("flatpak"):
        # Global read-only access to six CSS files, not whole config directories.
        for name in ("global", APP, "io.github.gillesdegottex.FMIT"):
            f = DATA / "flatpak/overrides" / name
            backup(f)
        ro, rw = [], []
        for ver in ("3", "4"):
            for name in GTK_FILES:
                target = CONF / f"gtk-{ver}.0" / name
                backup(target)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch(exist_ok=True)
                path = f"xdg-config/gtk-{ver}.0/{name}"
                ro.append("--filesystem=" + path + ":ro")
                rw.append("--filesystem=" + path + ":rw")
        run("flatpak", "override", "--user", *ro)
        run("flatpak", "override", "--user", *rw, APP)
        if run("flatpak", "info", "io.github.gillesdegottex.FMIT", check=False, capture=True).returncode == 0:
            run("flatpak", "override", "--user", "--env=QT_STYLE_OVERRIDE=Adwaita-Dark",
                "io.github.gillesdegottex.FMIT")
    appdata = HOME / ".var/app" / APP / "data"
    prefs = appdata / "prefs.json"
    preset = appdata / f"dark/{theme.label}.css"
    put(theme.assets / f"rewaita/{theme.label}.css", preset)
    current = read_json(prefs) if prefs.exists() else {}
    current.update(read_json(theme.assets / "rewaita/prefs.json"))
    write(prefs, json.dumps(current, indent=2) + "\n")
    # Block Rewaita's optional browser access. Our separate userChrome installer
    # touches only visual assets in the selected Firefox profile.
    browser_paths = ("~/.waterfox", "~/snap/firefox/common/.mozilla/firefox",
                     "~/.var/app/org.mozilla.firefox/.mozilla/firefox", "~/.mozilla/firefox",
                     "~/.var/app/org.mozilla.firefox/config/mozilla/firefox",
                     "~/.var/app/io.gitlab.librewolf-community/.librewolf",
                     "~/.config/mozilla/firefox", "~/.var/app/net.waterfox.waterfox/.waterfox",
                     "~/.librewolf", "~/.zen", "~/.var/app/app.zen_browser.zen")
    # Rewaita reads the active GNOME accent and light/dark mode via the portal.
    # Its prefs.json alone only selects the accent outside GNOME.
    snapshot_dconf("/org/gnome/desktop/interface/")
    interface = read_json(theme.config / "appearance.json")["org.gnome.desktop.interface"]
    native = has_accent()
    keys = ("accent-color", "color-scheme") if native else ("color-scheme",)
    settings("org.gnome.desktop.interface", {k: interface[k] for k in keys})
    # Without GNOME's accent key, let this Rewaita process use the preset accent.
    env = [] if native else ["--env=XDG_CURRENT_DESKTOP=Generic"]
    if not native:
        print("  GNOME sem destaque nativo. Usando a cor do tema no Rewaita.")
    run("flatpak", "run", *env, *("--nofilesystem=" + p for p in browser_paths),
        "--nofilesystem=~/.local/share/themes", APP, f"--theme={theme.slug}")
    # Some versions rewrite default preferences while starting the CLI.
    prefs.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    validate_rewaita(theme)


def validate_rewaita(theme):
    for ver in ("3", "4"):
        path = CONF / f"gtk-{ver}.0/rewaita.css"
        css = path.read_text(encoding="utf-8")
        if re.search(r"\*\s*\{\s*border-radius:\s*0(?:px)?\s*;", css):
            raise RuntimeError("Rewaita produced sharp corners; stop and inspect preferences.")
        # A color elsewhere in the palette (e.g. active-toggle) is not the accent.
        values = re.findall(r"(?m)^\s*@define-color\s+accent[-_]bg[-_]color\s+([^;]+);", css)
        actual = values[-1].strip().lower() if values else "missing"
        if actual != theme.accent:
            raise RuntimeError(f"{theme.label}: {path} expected accent {theme.accent}, got {actual}")


def extension_info(uuid, major):
    query = urllib.parse.urlencode({"uuid": uuid, "shell_version": major})
    with urllib.request.urlopen(EGO + "/extension-info/?" + query, timeout=30) as response:
        info = json.load(response)
    url = info.get("download_url") if isinstance(info, dict) else None
    if not isinstance(url, str) or not url.startswith("/download-extension/") or info.get("uuid") != uuid:
        raise RuntimeError(f"No compatible official extension for {uuid}")
    return info


def panel_theme_name(theme):
    return f"NeonHaze-2049-Panel-{theme.name}"


def panel_rgba(color, alpha):
    r, g, b = bytes.fromhex(color[1:])
    return f"rgba({r}, {g}, {b}, {alpha})"


def panel_stylesheet(theme):
    css = (ASSETS / "shell/panel.css").read_text(encoding="utf-8")
    for token, value in {
        "@CAPSULE@": panel_rgba(theme.bg, 0.88),
        "@BORDER@": panel_rgba(theme.accent, 0.28),
        "@HOVER@": panel_rgba(theme.accent, 0.22),
        "@ACCENT@": theme.accent,
    }.items():
        css = css.replace(token, value)
    return css


def install_panel_theme(theme):
    name = panel_theme_name(theme)
    folder = DATA / "themes" / name
    write(folder / "gnome-shell/gnome-shell.css", panel_stylesheet(theme))
    write(folder / PANEL_MARKER, "Managed by Neon Haze 2049\n")
    load_dconf("/org/gnome/shell/extensions/user-theme/", f"[/]\nname='{name}'\n")
    # Blur My Shell draws a separate background behind the entire top bar.
    # Disable it only for the panel; its dock, popups and apps remain blurred.
    load_dconf("/org/gnome/shell/extensions/blur-my-shell/", "[panel]\nblur=false\n")


def install_extension(uuid, major):
    info = extension_info(uuid, major)
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "extension.zip"
        with urllib.request.urlopen(EGO + info["download_url"], timeout=60) as response:
            with file.open("wb") as out:
                shutil.copyfileobj(response, out)
        with zipfile.ZipFile(file) as archive:
            meta = json.loads(archive.read("metadata.json"))
            versions = meta.get("shell-version") if isinstance(meta, dict) else None
            if (not isinstance(versions, list) or major not in versions
                    or meta.get("uuid") != uuid or "extension.js" not in archive.namelist()):
                raise RuntimeError(f"Incompatible extension archive: {uuid}")
        run("gnome-extensions", "install", str(file))
        marker = STATE / "neon-haze-2049/installed-extensions" / uuid
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()


def enabled_extensions():
    raw = run("gsettings", "get", "org.gnome.shell", "enabled-extensions", capture=True).stdout
    return ast.literal_eval(raw.strip().removeprefix("@as "))


def install_extensions(theme):
    major = re.search(r"\d+", run("gnome-shell", "--version", capture=True).stdout).group()
    wanted = read_json(CONFIG / "extensions.json")
    enabled = []
    system = Path("/usr/share/gnome-shell/extensions")
    ubuntu = {}
    if "ubuntu" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower().split(":"):
        ubuntu = {
            "dash-to-dock@micxgx.gmail.com": "ubuntu-dock@ubuntu.com",
            "appindicatorsupport@rgcjonas.gmail.com": "ubuntu-appindicators@ubuntu.com",
            "tiling-assistant@leleat-on-github": "tiling-assistant@ubuntu.com",
        }
    for entry in wanted:
        uuid = entry["uuid"]
        exists = any((base / uuid / "metadata.json").is_file() for base in
                     (DATA / "gnome-shell/extensions", system))
        if uuid in ubuntu and (system / ubuntu[uuid] / "metadata.json").is_file():
            print("  Mantendo extensão do Ubuntu:", ubuntu[uuid])
            continue
        try:
            if not exists:
                install_extension(uuid, major)
        except (urllib.error.URLError, TimeoutError, RuntimeError, ValueError, zipfile.BadZipFile,
                subprocess.CalledProcessError, FileNotFoundError, KeyError) as error:
            print(f"  Extensão ignorada ({uuid}): {error}")
            continue
        enabled.append(uuid)
    snapshot_dconf("/org/gnome/shell/")
    for file in sorted((CONFIG / "extensions").glob("*.ini")):
        override = theme.config / "extensions" / file.name
        source = override if override.exists() else file
        load_dconf(f"/org/gnome/shell/extensions/{file.stem}/", source.read_text())
    if USER_THEME in enabled:
        install_panel_theme(theme)
    else:
        print("  User Themes indisponível; mantendo painel com blur.")
    # Merge enabled extensions; do not remove unrelated entries.
    existing = enabled_extensions()
    result = list(dict.fromkeys([x for x in existing if x != "Vitals@CoreCoding.com"] + enabled))
    run("gsettings", "set", "org.gnome.shell", "enabled-extensions", repr(result))
    run("gsettings", "set", "org.gnome.shell", "disable-user-extensions", "false")
    print("GNOME extensions installed/configured. Log out/in to load newly installed extensions.")


def apply_wallpaper(wallpaper):
    snapshot_dconf("/org/gnome/desktop/background/")
    for key in ("picture-uri", "picture-uri-dark"):
        run("gsettings", "set", "org.gnome.desktop.background", key, repr(wallpaper.as_uri()))


def apply_appearance(wallpaper, theme):
    c = read_json(theme.config / "appearance.json")
    snapshot_dconf("/org/gnome/desktop/interface/")
    snapshot_dconf("/org/gnome/Ptyxis/")
    interface = c["org.gnome.desktop.interface"]
    if not has_accent():
        interface.pop("accent-color", None)
    if not any((root / "adw-gtk3-dark/gtk-3.0/gtk.css").is_file()
               for root in (DATA / "themes", HOME / ".themes", Path("/usr/share/themes"))):
        interface["gtk-theme"] = "'Adwaita-dark'"
    settings("org.gnome.desktop.interface", interface)
    apply_wallpaper(wallpaper)
    configure_ptyxis(c)


def configure_ptyxis(appearance):
    schemas = run("gsettings", "list-schemas", capture=True).stdout.splitlines()
    if "org.gnome.Ptyxis" not in schemas:
        print("  Ptyxis indisponível. Paleta salva para uso futuro.")
        return
    keys = schema_keys("org.gnome.Ptyxis")
    settings("org.gnome.Ptyxis", {k: v for k, v in appearance["org.gnome.Ptyxis"].items() if k in keys})
    if "default-profile-uuid" not in keys:
        return
    uuid = run("gsettings", "get", "org.gnome.Ptyxis", "default-profile-uuid", capture=True).stdout.strip().strip("'")
    if uuid:
        schema = f"org.gnome.Ptyxis.Profile:/org/gnome/Ptyxis/Profiles/{uuid}/"
        keys = schema_keys(schema, check=False)
        settings(schema, {k: v for k, v in appearance["ptyxis-profile"].items() if k in keys})


def patch_jsonc(text, updates, *, remove_matching=False):
    """Replace root-level string settings without stripping existing comments."""
    decoder = json.JSONDecoder()
    # JSONC token scanner: quoted strings, comments, punctuation and scalar tokens.
    scanner = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|[{}\[\]:,]|[^\s{}\[\]:,]+')
    tokens = list(scanner.finditer(text))
    depth, changes, seen, close = 0, [], set(), None
    tokens = [m for m in tokens if not m.group().startswith(("//", "/*"))]
    for i, token in enumerate(tokens):
        s = token.group()
        if s in ("{","["):
            depth += 1
        elif s in ("}","]"):
            depth -= 1
            if depth == 0 and s == "}": close = token.start()
        elif depth == 1 and s.startswith('"') and i+2 < len(tokens) and tokens[i+1].group() == ":":
            key = decoder.decode(s)
            if key in updates:
                value = tokens[i+2]
                if remove_matching:
                    if value.group().startswith('"') and decoder.decode(value.group()) in updates[key]:
                        end = value.end()
                        if i+3 < len(tokens) and tokens[i+3].group() == ",":
                            changes.append((tokens[i+3].start(), tokens[i+3].end(), ""))
                        changes.append((token.start(), end, ""))
                    continue
                if not value.group().startswith('"'):
                    raise ValueError(f"Existing {key} is not a string")
                changes.append((value.start(), value.end(), json.dumps(updates[key])))
                seen.add(key)
    if close is None: raise ValueError("Expected JSONC object")
    missing = {k:v for k,v in updates.items() if k not in seen}
    if missing and not remove_matching:
        prior = [m for m in tokens if m.end() <= close]
        comma = "" if prior[-1].group() in ("{", ",") else ","
        block = comma + "\n" + ",\n".join("  "+json.dumps(k)+": "+json.dumps(v) for k,v in missing.items()) + "\n"
        changes.append((close, close, block))
    for a,b,value in sorted(changes, reverse=True):
        text = text[:a] + value + text[b:]
    if remove_matching and changes:
        # The last removed property may leave a comma after an earlier property.
        remaining = [m for m in scanner.finditer(text) if not m.group().startswith(("//", "/*"))]
        if len(remaining) > 1 and remaining[-2].group() == ",":
            comma = remaining[-2]
            text = text[:comma.start()] + text[comma.end():]
    return text


def developer_palette(theme):
    def blend(percent):
        base = bytes.fromhex(theme.bg[1:])
        accent = bytes.fromhex(theme.accent[1:])
        return "#" + bytes((a * (100 - percent) + b * percent) // 100
                           for a, b in zip(base, accent)).hex()

    palette = dict(bg=theme.bg, surface=blend(7), card=blend(19), border=blend(47),
                   fg="#e6ebf0", muted="#9aaabd", amber=theme.accent, cyan=theme.highlight,
                   pink="#e6a1d5", red="#ff788c", green="#a8d7a2", blue="#98c5ff")
    if theme.name in {"cipher", "trace", "red", "slate", "cobalt", "alpine",
                      "walnut", "harbor", "oxford", "shoji", "span"}:
        palette.update(pink="#cbb2cc", red="#f18e94", green="#a8cbb1", blue="#9dbce0")
    return palette


def developer_files():
    return {
        "config.jsonc": CONF / "fastfetch/config.jsonc",
        "starship.toml": Path(os.environ.get("STARSHIP_CONFIG") or CONF / "starship.toml").expanduser(),
        "neon-haze.lua": CONF / "nvim/colors/neon-haze.lua",
        "activate.lua": CONF / "nvim/after/plugin/neon-haze.lua",
    }


def render_developer(theme, name, original):
    source = (ASSETS / "developer" / name).read_text(encoding="utf-8")
    colors = developer_palette(theme)
    if name == "config.jsonc":
        if original.startswith("// NEON HAZE 2049") and "$4ONLINE" in original:
            # Without snapshots, the current file may already use a different preset.
            badge = re.search(r"\$2([A-Z]+) +\$3//", original)
            previous = badge[1].lower() if badge else "noir"
            old_theme = Theme(previous if previous in THEMES else "classic")
            previous_colors = developer_palette(old_theme)
            if "$3//  $4ONLINE" in original:
                previous_colors.update(muted="#647186", pink="#db96cc", red="#ef6b81")

            def rgb(value):
                return ";".join(map(str, bytes.fromhex(value[1:])))

            for key, old in previous_colors.items():
                original = original.replace(old, colors[key]).replace("38;2;" + rgb(old), "38;2;" + rgb(colors[key]))
            label = "NOIR" if theme.name == "classic" else theme.name.upper()
            source = re.sub(r"\$2[A-Z]+ +\$3// +\$4ONLINE", f"$2{label:<6} $3// $4ONLINE", original)
            return re.sub(r"(?:NEON HAZE|" + re.escape(old_theme.label.upper()) + r") / 2049",
                          theme.label.upper() + " / 2049", source)
        return (source.replace("@LABEL@", theme.label.upper()).replace("@ACCENT@", theme.accent)
                .replace("@HIGHLIGHT@", theme.highlight).replace("@MUTED@", colors["muted"])
                .replace("@FG@", colors["fg"]))
    if name == "starship.toml":
        palette = "\n".join(f'{key} = "{value}"' for key, value in colors.items())
        # Keep existing Neon Haze layouts, including custom modules and timeouts.
        section = r"(?ms)^\[palettes\.neon_haze\][^\n]*\n.*?(?=^\[|\Z)"
        if re.search(r'(?m)^palette\s*=\s*["\']neon_haze["\']', original) and re.search(section, original):
            def recolor(match):
                def replace(item):
                    key = item[1]
                    return f'{key} = "{colors[key]}"' if key in colors else item[0]
                return re.sub(r'(?m)^(\w+)\s*=\s*["\']#[0-9a-fA-F]{6}["\']', replace, match[0])
            return re.sub(r"◈ [A-Z]+\]", "◈ " + theme.label.split()[0].upper() + "]", re.sub(section, recolor, original), count=1)
        source = source.replace("@BADGE@", theme.label.split()[0].upper())
    else:
        palette = "\n".join(f'  {key} = "{value}",' for key, value in colors.items())
    return source.replace("@LABEL@", theme.label).replace("@PALETTE@", palette)


def configure_shell(remove=False):
    rc = Path(os.environ.get("ZDOTDIR") or HOME) / ".zshrc"
    if remove:
        edit_theme_file(rc, lambda text: re.sub(
            r"(?ms)^# >>> Neon Haze 2049 >>>\n.*?^# <<< Neon Haze 2049 <<<\n?", "", text))
        return
    run(sys.executable, str(ROOT / "scripts/shell_setup.py"))
    if not rc.is_relative_to(HOME) or rc.resolve() != rc or (rc.exists() and not rc.is_file()):
        print("Skipped redirected path:", rc)
        return
    old = rc.read_text() if rc.exists() else ""
    if "# >>> Neon Haze 2049 >>>" in old:
        return
    block = (ASSETS / "developer/shell.zsh").read_text()
    content = old + ("\n" if old and not old.endswith("\n") else "") + block
    run("zsh", "-fn", input=content)
    backup(rc)
    rc.parent.mkdir(parents=True, exist_ok=True)
    with rc.open("a", encoding="utf-8") as stream:
        stream.write(content[len(old):])


def configure_developer(theme=None):
    """Keep the first original across switches and never discard later edits."""
    for name, path in developer_files().items():
        state = STATE / "neon-haze-2049/developer" / name
        saved = state / "original"
        managed = state / "installed"
        if theme is None and not managed.exists():
            continue
        if not path.is_relative_to(HOME) or path.resolve() != path or (path.exists() and not path.is_file()):
            print("Skipped redirected path:", path)
            continue
        if managed.exists():
            if not path.is_file() or path.read_bytes() != managed.read_bytes():
                print("Preserving local changes:", path)
                continue
        elif path.exists() and name.endswith(".lua"):
            print("Preserving existing Neovim file:", path)
            continue
        if theme is None:
            archive_theme_file(path)
            if saved.exists():
                shutil.copy2(saved, path)
            archive_theme_file(state)
            continue
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        if BACKUP is not None and not managed.exists() and path.exists():
            shutil.copy2(path, saved)
        layout = saved if saved.exists() else path
        original = layout.read_text(encoding="utf-8") if layout.exists() else ""
        content = render_developer(theme, name, original)
        write(path, content)
        managed.write_text(content, encoding="utf-8")


def configure_vscode(theme):
    if not shutil.which("code"):
        print("VS Code not installed; theme sources are in assets/vscode.")
        return
    # Install a real VSIX through the supported CLI, not a copied cache.
    with tempfile.TemporaryDirectory() as temp:
        vsix = Path(temp) / f"{theme.slug}.vsix"
        with zipfile.ZipFile(vsix, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(theme.assets / "vscode/extension.vsixmanifest", "extension.vsixmanifest")
            archive.writestr("[Content_Types].xml",
                '<?xml version="1.0" encoding="utf-8"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="json" ContentType="application/json"/>'
                '<Default Extension="md" ContentType="text/markdown"/>'
                '<Default Extension="vsixmanifest" ContentType="text/xml"/>'
                '</Types>')
            for part in ("package.json", "README.md", f"themes/{theme.slug}-color-theme.json"):
                archive.write(theme.assets / "vscode" / part, "extension/" + part)
        run("code", "--install-extension", str(vsix))
    manifest = CONF / "Code/User/settings.json"
    text = manifest.read_text() if manifest.exists() else "{}\n"
    changes = {"workbench.colorTheme": theme.label,
               "editor.fontFamily": "'JetBrainsMono Nerd Font', monospace",
               "terminal.integrated.fontFamily": "'JetBrainsMono Nerd Font', monospace"}
    write(manifest, patch_jsonc(text, changes))


def firefox_profiles():
    roots = [CONF/"mozilla/firefox", HOME/".mozilla/firefox", HOME/"snap/firefox/common/.mozilla/firefox",
             HOME/".var/app/org.mozilla.firefox/config/mozilla/firefox",
             HOME/".var/app/org.mozilla.firefox/.mozilla/firefox"]
    for root in dict.fromkeys(roots):
        ini = root / "profiles.ini"
        if not ini.is_file(): continue
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read(ini)
        for section in cfg.sections():
            if not section.startswith("Profile") or not cfg.has_option(section,"Path"): continue
            # Avoid absolute or escaping profiles; only modify ordinary local profile dirs.
            if cfg.get(section, "IsRelative", fallback="0") != "1": continue
            profile = (root / cfg.get(section, "Path")).resolve()
            if not profile.is_relative_to(root.resolve()) or not profile.is_dir(): continue
            yield profile


def configure_browsers(theme):
    marker = '@import url("neon-haze.css");'
    for profile in dict.fromkeys(firefox_profiles()):
        chrome = profile / "chrome"
        chrome.mkdir(exist_ok=True)
        put(theme.assets / "browsers/firefox/neon-haze.css", chrome / "neon-haze.css")
        css = chrome / "userChrome.css"
        text = css.read_text() if css.exists() else ""
        if marker not in text:
            charset = re.match(r'\s*@charset\s+"[^"]+"\s*;', text)
            pos = charset.end() if charset else 0
            write(css, text[:pos] + "\n" + marker + "\n" + text[pos:])
        js = profile / "user.js"
        text = js.read_text() if js.exists() else ""
        pref = "toolkit.legacyUserProfileCustomizations.stylesheets"
        if pref not in text:
            write(js, text.rstrip() + '\nuser_pref("' + pref + '", true);\n')
        elif re.search(r'"'+re.escape(pref)+r'"\s*,\s*false', text):
            print("Firefox explicitly disables userChrome; enable it manually if desired.")
    dest = DATA / "neon-haze-2049/chromium"
    put(theme.assets / "browsers/chromium/manifest.json", dest / "manifest.json")
    print("Firefox appearance staged. Chrome/Chromium: choose Load unpacked in chrome://extensions and select", dest)


def configure_gdm(theme, wallpaper):
    # For operating systems using the standard GDM dconf profile.
    profile = Path("/etc/dconf/profile/gdm")
    if not profile.exists():
        profile = Path("/usr/share/dconf/profile/gdm")
    if not profile.exists():
        print("GDM has no explicit dconf profile. Skipping to avoid changing the login stack.")
        print("See README for a manual GDM greeter-only configuration.")
        return
    if "system-db:gdm" not in profile.read_text():
        print("GDM does not use the gdm dconf database. Skipping.")
        return
    target = "/etc/dconf/db/gdm.d/90-neon-haze"
    if BACKUP is not None and Path(target).exists():
        dest = "/var/backups/neon-haze-2049/" + STAMP
        run("sudo", "mkdir", "-p", dest)
        run("sudo", "cp", "-a", target, dest + "/")
    run("sudo", "install", "-D", "-m", "0644", str(ASSETS/"gdm-logo.png"),
        "/usr/local/share/neon-haze-2049/gdm-logo.png")
    wallpaper_target = f"/usr/local/share/neon-haze-2049/wallpaper{wallpaper.suffix}"
    run("sudo", "install", "-D", "-m", "0644", str(wallpaper), wallpaper_target)
    # The greeter must use the real image format, including the new JPEG default.
    with tempfile.TemporaryDirectory() as temp:
        config = Path(temp) / "90-neon-haze"
        content = (theme.config / "gdm/90-neon-haze").read_text().replace(
            "/usr/local/share/neon-haze-2049/wallpaper.png", wallpaper_target)
        config.write_text(content, encoding="utf-8")
        run("sudo", "install", "-D", "-m", "0644", str(config), target)
    run("sudo", "dconf", "update")
    print("GDM appearance configuration installed; takes effect on the next greeter session.")


def reset_desktop():
    """Reset the installer's keys, never whole dconf trees."""
    appearance = read_json(CONFIG / "appearance.json")
    interface = "/org/gnome/desktop/interface/"
    background = "/org/gnome/desktop/background/"
    terminal = "/org/gnome/Ptyxis/"
    shell = "/org/gnome/shell/"
    for path in (interface, background, terminal, shell):
        snapshot_dconf(path)

    managed = {e["uuid"] for e in read_json(CONFIG / "extensions.json")}
    enabled = enabled_extensions()
    keep = [uuid for uuid in enabled if uuid not in managed]
    if keep != enabled:
        run("gsettings", "set", "org.gnome.shell", "enabled-extensions", repr(keep))

    keys = [interface + key for key in appearance["org.gnome.desktop.interface"]]
    keys += [background + key for key in ("picture-uri", "picture-uri-dark")]
    keys.append(shell + "extensions/user-theme/name")
    keys += [terminal + key for key in appearance["org.gnome.Ptyxis"]]
    palettes = {repr(Theme(k).palette) for k in THEMES} | {"'NeonHaze-2049'"}
    profiles = run("dconf", "list", terminal + "Profiles/", capture=True).stdout.splitlines()
    for profile in profiles:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+/", profile):
            continue
        path = terminal + "Profiles/" + profile
        palette = run("dconf", "read", path + "palette", capture=True).stdout.strip()
        if palette in palettes:
            keys += [path + key for key in appearance["ptyxis-profile"]]
    for file in sorted((CONFIG / "extensions").glob("*.ini")):
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.optionxform = str
        cfg.read(file)
        for section in cfg.sections():
            prefix = shell + "extensions/" + file.stem + "/"
            if section != "/":
                prefix += section + "/"
            keys += [prefix + key for key in cfg[section]]
    for key in keys:
        run("dconf", "reset", key)


def archive_theme_file(path):
    """Move only known paths to this uninstall's backup, never follow a link."""
    if not path.exists() or path.is_symlink():
        return
    if not path.is_relative_to(HOME) or path.resolve() != path.absolute():
        print("Skipped redirected path:", path)
        return
    dest = BACKUP / "removed" / path.relative_to(HOME)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(path), str(dest))


def edit_theme_file(path, transform):
    if not path.is_file() or path.resolve() != path.absolute() or not path.is_relative_to(HOME):
        return
    old = path.read_text(encoding="utf-8")
    new = transform(old)
    if new == old:
        return
    if new.strip():
        write(path, new)
    else:
        archive_theme_file(path)


def clean_overrides(text, name):
    section = ""
    result = []
    for line in text.splitlines(keepends=True):
        if line.startswith("["):
            section = line.strip()
        if section == "[Context]" and line.startswith("filesystems=") and name in ("global", APP):
            suffix = ":ro" if name == "global" else ""
            managed = {f"xdg-config/gtk-{v}.0/{f}{suffix}" for v in ("3", "4") for f in GTK_FILES}
            if name == APP:
                managed |= {entry + ":rw" for entry in managed}
            paths = line.strip().partition("=")[2].split(";")
            if managed.intersection(paths):
                keep = [entry for entry in paths if entry and entry not in managed]
                line = "filesystems=" + ";".join(keep) + ";\n" if keep else ""
        if (section == "[Environment]" and name == "io.github.gillesdegottex.FMIT"
                and line.strip() == "QT_STYLE_OVERRIDE=Adwaita-Dark"):
            continue
        result.append(line)
    return "".join(result)


def clean_gtk():
    appdata = HOME / ".var/app" / APP / "data"
    labels = {Theme(k).label + ".css" for k in THEMES}
    for version in ("3", "4"):
        folder = CONF / f"gtk-{version}.0"
        palette = folder / "rewaita.css"
        if not palette.is_file() or palette.is_symlink():
            continue
        content = palette.read_text().lower()
        if not any(t.bg in content and t.accent in content for t in map(Theme, THEMES)):
            continue
        edit_theme_file(folder / "gtk.css", lambda s: re.sub(
            r"""(?m)^[ \t]*@import\s+url\(["']rewaita\.css["']\);[ \t]*\n?""", "", s))
        archive_theme_file(palette)
    for label in labels:
        archive_theme_file(appdata / "dark" / label)
    prefs = appdata / "prefs.json"
    if prefs.is_file() and not prefs.is_symlink():
        current = read_json(prefs)
        if current.get("dark-theme") in labels:
            current["dark-theme"] = "default"
            edit_theme_file(prefs, lambda _: json.dumps(current, indent=2) + "\n")
    for name in ("global", APP, "io.github.gillesdegottex.FMIT"):
        edit_theme_file(DATA / "flatpak/overrides" / name, lambda s: clean_overrides(s, name))


def clean_assets():
    for entry in read_json(CONFIG / "extensions.json"):
        uuid = entry["uuid"]
        marker = STATE / "neon-haze-2049/installed-extensions" / uuid
        if marker.is_file() and not marker.is_symlink() and not entry["system"]:
            archive_theme_file(DATA / "gnome-shell/extensions" / uuid)
            archive_theme_file(marker)
    for name in ("NeonHaze-2049", "NeonHaze-2049-JetBrains", "NeonHaze-2049-SpaceGrotesk"):
        archive_theme_file(DATA / "fonts" / name)
    folder = DATA / "neon-haze-2049"
    archive_theme_file(folder / "chromium/manifest.json")
    icons = DATA / "icons"
    archive_theme_file(DATA / "org.gnome.Ptyxis/palettes/NeonHaze-2049.palette")
    for theme in map(Theme, THEMES):
        panel = DATA / "themes" / panel_theme_name(theme)
        if (panel / PANEL_MARKER).is_file():
            archive_theme_file(panel)
        interface = read_json(theme.config / "appearance.json")["org.gnome.desktop.interface"]
        variant = icons / ast.literal_eval(interface["icon-theme"])
        if (variant / ICON_MARKER).is_file():
            archive_theme_file(variant)
        archive_theme_file(icons / ast.literal_eval(interface["cursor-theme"]))
        archive_theme_file(DATA / f"org.gnome.Ptyxis/palettes/{theme.palette}.palette")
        archive_theme_file(folder / theme.default_file)
        if theme.name != "classic" and theme.name not in ICON_SOURCES:
            archive_theme_file(folder / f"{theme.name}.png")
        for choice in theme.wallpapers[1:]:
            archive_theme_file(folder / f"{theme.slug}-{choice}.jpg")
            archive_theme_file(folder / f"{theme.slug}-{choice}.png")
    archive_theme_file(folder / "wallpaper.png")  # Legacy classic default.
    # Earlier releases marked local Hatter copies. Leave user installations alone.
    for legacy in icons.glob("Hatter-*"):
        if (legacy / ICON_MARKER).is_file():
            archive_theme_file(legacy)
    if (icons / "Hatter" / ICON_MARKER).is_file() and not any(icons.glob("Hatter-*")):
        archive_theme_file(icons / "Hatter")
    for profile in firefox_profiles():
        chrome = profile / "chrome"
        edit_theme_file(chrome / "userChrome.css",
                        lambda s: s.replace('@import url("neon-haze.css");', ""))
        archive_theme_file(chrome / "neon-haze.css")
    if shutil.which("fc-cache"):
        run("fc-cache", "-f", check=False)


def clean_gdm():
    target = Path("/etc/dconf/db/gdm.d/90-neon-haze")
    if not target.is_file() or target.is_symlink():
        return
    content = target.read_bytes().replace(b"/neon-haze-2049/wallpaper.jpg", b"/neon-haze-2049/wallpaper.png")
    if not any(content == (Theme(t).config / "gdm/90-neon-haze").read_bytes() for t in THEMES):
        print("Preserved modified GDM configuration:", target)
        return
    # Keep backups outside gdm.d so dconf cannot reload the old keyfile.
    dest = "/var/backups/neon-haze-2049/" + STAMP
    run("sudo", "mkdir", "-p", dest)
    for file in [target, *sorted(target.parent.glob("90-neon-haze.backup-*"))]:
        if file.is_file() and not file.is_symlink():
            run("sudo", "mv", str(file), dest + "/")
    for name in ("wallpaper.png", "wallpaper.jpg", "gdm-logo.png"):
        file = Path("/usr/local/share/neon-haze-2049") / name
        if file.is_file() and not file.is_symlink():
            run("sudo", "mv", str(file), dest + "/")
    run("sudo", "dconf", "update")


def uninstall(dry_run):
    print("Restaurar GNOME padrão: aparência, fontes, ícones, cursor, fundo e Ptyxis.")
    print("Desativar extensões do pacote e arquivar as instaladas pelo script com registro.")
    print("Limpar temas GTK, Firefox, Chromium, Starship, Fastfetch, Neovim e VS Code. Preferências pessoais fora do tema serão mantidas.")
    print("GDM: remover a configuração do pacote se presente (sudo). Aplicativos serão mantidos.")
    print("Backup:", BACKUP)
    if dry_run:
        print("No changes made.")
        return
    if os.geteuid() == 0:
        raise SystemExit("Execute como usuário normal, não como root.")
    if not sys.stdin.isatty():
        raise SystemExit("A desinstalação exige confirmação em um terminal.")
    try:
        answer = input("Digite LIMPAR para confirmar ou Enter para cancelar: ").strip()
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer != "LIMPAR":
        print("Cancelado.")
        return
    BACKUP.mkdir(mode=0o700, parents=True)
    reset_desktop()
    clean_gtk()
    clean_assets()
    configure_developer()
    configure_shell(remove=True)
    try:
        clean_vscode()
    except ValueError as error:
        print("VS Code settings left in place:", error)
    clean_gdm()
    print("Concluído. Reinicie os aplicativos e entre novamente na sessão GNOME.")
    print("Se ativou um tema no Chromium, restaure o padrão em Configurações > Aparência.")


def clean_vscode():
    fonts = {"'JetBrainsMono Nerd Font', monospace"}
    managed = {"workbench.colorTheme": {Theme(k).label for k in THEMES},
               "editor.fontFamily": fonts, "terminal.integrated.fontFamily": fonts}
    edit_theme_file(CONF / "Code/User/settings.json",
                    lambda text: patch_jsonc(text, managed, remove_matching=True) if text.strip() else text)
    if shutil.which("code"):
        installed = run("code", "--list-extensions", check=False, capture=True)
        for name in (f"jarvis.{Theme(k).slug}" for k in THEMES):
            if name in installed.stdout.lower().splitlines():
                result = run("code", "--uninstall-extension", name, check=False)
                if result.returncode:
                    print("Could not uninstall VS Code theme:", name)


def clean_backups(dry_run):
    root = STATE / "neon-haze-2049/backups"
    if not root.is_absolute() or root.resolve() != root:
        raise SystemExit(f"Caminho de backup redirecionado: {root}")
    targets = sorted(path for path in root.glob("*")
                     if re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9]{6}", path.name)
                     and not path.is_symlink() and path.is_dir() and not path.is_mount())
    print(f"{len(targets)} backup(s) em {root}")
    for path in targets:
        print("  ", path.name)
    if dry_run or not targets:
        print("No changes made.")
        return
    if os.geteuid() == 0 or not sys.stdin.isatty():
        raise SystemExit("Use um terminal como usuário normal para confirmar a limpeza.")
    try:
        answer = input("Digite APAGAR para excluir os backups listados: ")
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer.strip() != "APAGAR":
        print("Cancelado.")
        return
    for path in targets:
        shutil.rmtree(path)
    print(f"{len(targets)} backup(s) removido(s).")


def main():
    global BACKUP
    previous = BACKUP
    try:
        run_cli()
    finally:
        BACKUP = previous


def run_cli():
    global BACKUP
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dry-run", action="store_true", help="describe changes without writing")
    mode = p.add_mutually_exclusive_group()
    p.add_argument("--no-backup", action="store_true", help="install without saving previous files or settings")
    mode.add_argument("--clean-backups", action="store_true", help="list and confirm removal of user backups")
    mode.add_argument("--uninstall", action="store_true", help="back up installed themes and restore GNOME defaults")
    mode.add_argument("--wallpaper-only", action="store_true", help="only change the desktop wallpaper")
    p.add_argument("--wallpaper", help="default, classic: monsoon/eclipse/original, matrix: relay/signal")
    mode.add_argument("--dev-only", action="store_true", help="set up shell tools and theme Starship, Fastfetch and Neovim")
    mode.add_argument("--icons-only", action="store_true", help="install only icons and cursor")
    mode.add_argument("--browsers-only", action="store_true", help="only install browser themes")
    p.add_argument("--skip-browsers", action="store_true")
    p.add_argument("--gdm", action="store_true", help="opt in to supported GDM appearance settings")
    p.add_argument("--theme", choices=tuple(THEMES), help="select a theme without the menu")
    args = p.parse_args()
    if args.dev_only and (args.gdm or args.skip_browsers or args.wallpaper):
        p.error("--dev-only only accepts --theme, --no-backup and --dry-run")
    if args.browsers_only and (args.gdm or args.skip_browsers):
        p.error("--browsers-only cannot be combined with --gdm or --skip-browsers")
    if (args.icons_only or args.wallpaper_only) and args.skip_browsers:
        p.error("--skip-browsers only applies to a full installation")
    if args.icons_only and args.gdm:
        p.error("--icons-only cannot be combined with --gdm")
    if args.wallpaper_only and args.gdm:
        p.error("--wallpaper-only cannot be combined with --gdm")
    if args.wallpaper and (args.icons_only or args.browsers_only):
        p.error("--wallpaper requires desktop installation or --wallpaper-only")
    partial = args.dev_only or args.wallpaper_only or args.icons_only or args.browsers_only
    install_flags = partial or args.gdm or args.skip_browsers or args.wallpaper is not None or args.no_backup
    if args.clean_backups:
        if args.theme or install_flags:
            p.error("--clean-backups only accepts --dry-run")
        clean_backups(args.dry_run)
        return
    if args.uninstall and (args.theme or install_flags):
        p.error("--uninstall only accepts --dry-run")
    selected = "uninstall" if args.uninstall else choose_theme(args.theme, not install_flags)
    if selected == "clean-backups":
        clean_backups(args.dry_run)
        return
    if selected == "uninstall":
        uninstall(args.dry_run)
        return
    if args.no_backup:
        print("ATENÇÃO: sem backup. Configurações substituídas podem ser perdidas.")
        BACKUP = None
    theme = Theme(selected)
    if not (args.dev_only or args.icons_only or args.browsers_only):
        try:
            choice = choose_wallpaper(theme, args.wallpaper, not args.theme and sys.stdin.isatty())
        except ValueError as error:
            p.error(str(error))
        print("  Fundo ·", theme.wallpaper_label(choice))
    plan = ("Starship, Fastfetch e Neovim" if args.dev_only else
            "Só papel de parede" if args.wallpaper_only else
            "Ícones Papirus-Dark e cursor" if args.icons_only else
            "Navegadores" if args.browsers_only else "Instalação completa")
    print(colored(f"  ◆ {theme.label}  /  {plan}", theme.accent, True))
    if not partial:
        print("  GNOME · GTK · Flatpak · Ptyxis · VS Code · Starship · Fastfetch · Neovim" +
              ("" if args.skip_browsers else " · Navegadores"))
    def step(title, action, *params):
        print(colored("  ▸ ", theme.accent) + title, flush=True)
        return action(*params)

    if not partial or args.icons_only:
        print("  Pacotes ·", detect_manager() or "distribuição não reconhecida")
    if args.dev_only or not partial:
        print("  Zsh · Oh My Zsh · plugins · Starship · eza")
    if args.dry_run:
        print("No changes made. GDM:", "opt-in" if args.gdm and not args.browsers_only else "skipped")
        return
    if os.geteuid() == 0:
        raise SystemExit("Run as your normal GNOME user, not root.")
    if not partial:
        check_desktop()
    if (not partial or args.icons_only) and not hasattr(tarfile, "data_filter"):
        raise SystemExit("Atualize o Python 3 para extrair os ícones com segurança.")
    if BACKUP is not None:
        BACKUP.mkdir(mode=0o700, parents=True)
    if args.dev_only or not partial:
        step("Preparando Zsh, Oh My Zsh, plugins, Starship e eza", configure_shell)
    if args.dev_only:
        step("Configurando Starship, Fastfetch e Neovim", configure_developer, theme)
    elif args.wallpaper_only:
        step("Aplicando fundo", apply_wallpaper, install_wallpaper(theme, choice))
    elif args.icons_only:
        step("Instalando Papirus-Dark e cursor", install_icons, theme)
        apply_icons(theme)
    elif args.browsers_only:
        step("Configurando navegadores", configure_browsers, theme)
    else:
        step("Verificando pacotes", install_packages)
        step("Instalando ícones, cursor e fontes", install_assets, theme)
        wallpaper = install_wallpaper(theme, choice)
        step("Configurando GTK e Flatpak", install_rewaita, theme)
        step("Aplicando aparência do GNOME", apply_appearance, wallpaper, theme)
        step("Configurando extensões", install_extensions, theme)
        step("Configurando VS Code", configure_vscode, theme)
        step("Configurando Starship, Fastfetch e Neovim", configure_developer, theme)
        if not args.skip_browsers:
            step("Configurando navegadores", configure_browsers, theme)
        if args.gdm:
            step("Configurando tela de login", configure_gdm, theme, wallpaper)
    print(colored("  ✓ Concluído", theme.highlight, True), " · Backup:", BACKUP or "desativado")
    if not partial:
        print("  Reinicie os aplicativos e entre novamente na sessão GNOME.")


if __name__ == "__main__":
    main()
