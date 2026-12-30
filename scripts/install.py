"""Install Neon Haze 2049 on GNOME, without replacing user data."""
import ast
import configparser
import datetime
import json
import os
import platform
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
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from scripts import cursor, gtk_compat, panels, shell_setup
from scripts.catalog import ASSETS, CONFIG, ICON_SOURCES, THEMES, Theme
from scripts.render import (
    developer_palette,  # noqa: F401 - public installer API
    patch_jsonc,
    render_developer,
)

HOME = Path.home()
DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))
CONF = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
STATE = Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state"))
APP = "io.github.swordpuffin.rewaita"
VSCODE_FLATPAK = "com.visualstudio.code"
EGO = "https://extensions.gnome.org"
USER_THEME = "user-theme@gnome-shell-extensions.gcampax.github.com"
PANEL_MARKER = ".neon-haze-panel"
GTK_FILES = ("gtk.css", "rewaita.css", "gtk-persistant.css")
WM_PREFS = "/org/gnome/desktop/wm/preferences/"
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
BACKUP = STATE / "neon-haze-2049" / "backups" / STAMP


def colored(text, color, bold=False):
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ or os.getenv("TERM") == "dumb":
        return text
    r, g, b = bytes.fromhex(color[1:])
    weight = "1;" if bold else ""
    return f"\033[{weight}38;2;{r};{g};{b}m{text}\033[0m"


def choose_wallpaper(theme, requested):
    if requested and requested not in theme.wallpapers:
        raise ValueError(f"{theme.label}: choose from {', '.join(theme.wallpapers)}")
    return requested or "default"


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


def backup_slot(path, collection="files"):
    """Keep legacy home paths; namespace explicitly configured external XDG roots."""
    if path.is_absolute() and path.is_relative_to(HOME):
        return Path(collection) / path.relative_to(HOME)
    roots = sorted((("config", CONF), ("data", DATA), ("state", STATE)),
                   key=lambda item: len(item[1].parts), reverse=True)
    for name, root in roots:
        if root.is_absolute() and path.is_relative_to(root):
            return Path(collection + "-xdg") / name / path.relative_to(root)
    raise ValueError(f"Path outside managed home/XDG roots: {path}")


def require_canonical(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError(f"Redirected or relative path: {path}")


def require_managed(path, *, file_only=False):
    backup_slot(path)
    require_canonical(path)
    if file_only and path.exists() and not path.is_file():
        raise ValueError(f"Not a regular file: {path}")


def backup(path):
    """Store only changed files; never follow a redirected destination."""
    if BACKUP is None:
        return
    require_managed(path)
    require_canonical(BACKUP)
    if not path.exists():
        return
    target = BACKUP / backup_slot(path)
    require_canonical(target)
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    require_canonical(target)
    if path.is_dir():
        shutil.copytree(path, target, symlinks=True)
    else:
        shutil.copy2(path, target, follow_symlinks=False)


def replace_file(dest, populate, *, preserve_mode=False):
    """Write beside the destination and replace atomically without following links."""
    require_managed(dest, file_only=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    require_managed(dest, file_only=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=".neon-", delete=False) as stream:
        tmp = Path(stream.name)
    try:
        populate(tmp)
        require_managed(dest, file_only=True)
        if preserve_mode and dest.exists():
            tmp.chmod(dest.stat().st_mode & 0o777)
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)


def put(src, dest):
    require_managed(dest, file_only=True)
    backup(dest)
    replace_file(dest, lambda tmp: shutil.copy2(src, tmp))


def write(dest, content):
    require_managed(dest, file_only=True)
    backup(dest)
    replace_file(dest, lambda tmp: tmp.write_text(content, encoding="utf-8"), preserve_mode=True)


def load_dconf(path, contents):
    snapshot_dconf(path)
    run("dconf", "load", path, input=contents)


def snapshot_dconf(path):
    if BACKUP is None:
        return
    require_canonical(BACKUP)
    target = BACKUP / "dconf" / (path.strip("/").replace("/", "_") + ".ini")
    require_canonical(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text(run("dconf", "dump", path, capture=True).stdout)


PARTIAL = 3
_skipped = ContextVar("skipped_gsettings", default=None)


@contextmanager
def theme_operation(no_backup):
    """Scope backup policy and skipped keys to a single operation."""
    global BACKUP
    previous = BACKUP
    skipped = set()
    token = _skipped.set(skipped)
    try:
        if no_backup:
            BACKUP = None
        yield skipped
    finally:
        BACKUP = previous
        _skipped.reset(token)


def partial_result(skipped):
    print("Theme partially applied. Skipped GSettings keys:", ", ".join(sorted(skipped)))
    return PARTIAL


def settings(schema, values):
    """Keep independent settings writable even if another key is locked."""
    skipped = set()
    for key, value in values.items():
        try:
            writable = run("gsettings", "writable", schema, key, capture=True).stdout.strip()
            if writable == "true":
                run("gsettings", "set", schema, key, value)
                continue
            reason = "not writable" if writable == "false" else "cannot verify writability"
        except subprocess.CalledProcessError as error:
            reason = (error.stderr or str(error)).strip()
        skipped.add(key)
        print(f"Warning: skipped {schema} {key} ({reason}).", file=sys.stderr)
    report = _skipped.get()
    if report is not None:
        report.update(f"{schema} {key}" for key in skipped)
    return skipped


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
        raise SystemExit("No supported package manager found. Use Fedora, Ubuntu, Debian or Arch with GNOME.")
    packages = [] if icons_only else ["flatpak", "fontconfig", *PACKAGES[manager]]
    if icons_only or not papirus_available():
        packages.append("papirus-icon-theme")
    if (manager == "apt-get" and not icons_only and
            run("apt-cache", "show", "ptyxis", check=False, capture=True).returncode == 0):
        packages.append("ptyxis")
    missing = [name for name in packages if not package_installed(manager, name)]
    if missing:
        print("  ▸", manager, "·", ", ".join(missing), flush=True)
        run("sudo", *INSTALL[manager], *missing)


def check_desktop():
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    if not shutil.which("gnome-shell") or (desktop != [""] and "GNOME" not in desktop):
        raise SystemExit("Sign in to GNOME for a full install.")
    if "color-scheme" not in schema_keys("org.gnome.desktop.interface"):
        raise SystemExit("A full install requires GNOME 42+ with color-scheme support.")


ICON_MARKER = ".neon-haze-managed"


def papirus_available():
    for root in (DATA / "icons", HOME / ".icons", Path("/usr/local/share/icons"), Path("/usr/share/icons")):
        base = root / "Papirus-Dark"
        if (base / "index.theme").is_file():
            if not (base / "48x48/apps").is_dir():
                raise SystemExit(f"Incomplete Papirus-Dark at {base}. Check the base Papirus theme.")
            return True
    return False


def ensure_papirus():
    if papirus_available():
        return
    install_packages(icons_only=True)
    if not papirus_available():
        raise SystemExit("Papirus-Dark unavailable after installation. Check papirus-icon-theme.")


def install_icon_dir(source, icons):
    dest = icons / source.name
    if source.name.startswith("Papirus-Dark-NeonHaze-"):
        (source / ICON_MARKER).touch()
    if shutil.which("gtk-update-icon-cache"):
        run("gtk-update-icon-cache", "-f", "-t", str(source), capture=True)
    if dest.exists() or dest.is_symlink():
        # The temporary extraction directory is discarded on exit.
        old = (source.parent / "previous" if BACKUP is None else BACKUP / "replaced-icons") / source.name
        require_canonical(old)
        old.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dest), str(old))
    source.rename(dest)


def install_icons(theme, *, provision=True):
    icons = DATA / "icons"
    require_managed(icons)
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
            raise SystemExit(f"Incomplete variant preserved at {dest}")
        if provision:
            ensure_papirus()
        if not dest.exists():
            install_icon_dir(source, icons)
        install_icon_dir(Path(temp) / cursor, icons)


def apply_icons(theme):
    schema = "org.gnome.desktop.interface"
    interface = read_json(theme.config / "appearance.json")[schema]
    snapshot_dconf("/org/gnome/desktop/interface/")
    settings(schema, {k: interface[k] for k in ("icon-theme", "cursor-theme", "cursor-size")})
    cursor.apply(sys.modules[__name__], interface)


def install_assets(theme):
    install_icons(theme)
    for folder in (ASSETS / "fonts").iterdir():
        for font in folder.iterdir():
            put(font, DATA / "fonts" / ("NeonHaze-2049-" + folder.name) / font.name)
    run("fc-cache", "-f")
    install_palette(theme)


def install_palette(theme):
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
        # Rewaita alone needs write access to the six host CSS files.
        for name in ("global", APP, "io.github.gillesdegottex.FMIT"):
            f = DATA / "flatpak/overrides" / name
            require_managed(f, file_only=True)
            backup(f)
        rw = []
        for ver in ("3", "4"):
            for name in GTK_FILES:
                target = CONF / f"gtk-{ver}.0" / name
                require_managed(target, file_only=True)
                backup(target)
                if not target.exists():
                    write(target, "")
                path = f"xdg-config/gtk-{ver}.0/{name}"
                rw.append("--filesystem=" + path + ":rw")
        run("flatpak", "override", "--user", *rw, APP)
        if run("flatpak", "info", "io.github.gillesdegottex.FMIT", check=False, capture=True).returncode == 0:
            run("flatpak", "override", "--user", "--env=QT_STYLE_OVERRIDE=Adwaita-Dark",
                "io.github.gillesdegottex.FMIT")
    apply_rewaita(theme)


def modern_rewaita(appdata, current):
    # Fresh installations have neither preferences nor a theme directory.
    if "dark_theme" in current or (appdata / "themes/dark").is_dir():
        return True
    result = run("flatpak", "list", "--app", "--columns=application,version",
                 check=False, capture=True)
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[0] == APP:
            version = re.match(r"v?(\d+)\.(\d+)\.(\d+)", fields[1])
            if version and tuple(map(int, version.groups())) >= (1, 1, 9):
                return True
    return False


def modern_preferences(preset):
    # Rewaita 1.1.9 resets the entire file if any required key is missing.
    prefs = {key.replace("-", "_"): value for key, value in preset.items()
             if key not in ("dark-panel", "trans-panel", "sharp", "window")}
    prefs.update(sharp_corners=preset["sharp"], window_borders=preset["window"],
                 color_override=0, modify_panel_background=0, panel_bg_color=None)
    return prefs


def apply_rewaita(theme):
    # Rewaita reads the active GNOME accent and light/dark mode via the portal.
    # Its prefs.json alone only selects the accent outside GNOME.
    snapshot_dconf("/org/gnome/desktop/interface/")
    interface = read_json(theme.config / "appearance.json")["org.gnome.desktop.interface"]
    native = has_accent()
    keys = ("accent-color", "color-scheme") if native else ("color-scheme",)
    skipped = settings("org.gnome.desktop.interface", {k: interface[k] for k in keys})
    if skipped:
        print("  Skipping native Rewaita because its GNOME color settings could not be applied.")
        # Flatpaks use their own XDG configuration and do not depend on GNOME
        # granting permission to change the host accent or color scheme.
        gtk_compat.apply_flatpaks(sys.modules[__name__], theme)
        edit_theme_file(DATA / "flatpak/overrides/global", lambda s: clean_overrides(s, "global"))
        return
    for version in ("3", "4"):
        for name in GTK_FILES:
            backup(CONF / f"gtk-{version}.0" / name)
    appdata = HOME / ".var/app" / APP / "data"
    prefs = appdata / "prefs.json"
    require_managed(prefs, file_only=True)
    current = read_json(prefs) if prefs.exists() else {}
    modern = modern_rewaita(appdata, current)
    folder = appdata / ("themes/dark" if modern else "dark")
    put(theme.assets / f"rewaita/{theme.label}.css", folder / f"{theme.label}.css")
    preset = read_json(theme.assets / "rewaita/prefs.json")
    current.update(modern_preferences(preset) if modern else preset)
    write(prefs, json.dumps(current, indent=2) + "\n")
    if modern:
        # 1.1.9's CLI still searches data/<mode> after the UI migrates themes
        # to data/themes/<mode>. Render locally without starting the broken CLI.
        print("  Applying Rewaita palette directly to GTK 3 and 4.")
        gtk_compat.apply_rewaita_css(sys.modules[__name__], theme)
    else:
        run_rewaita_cli(theme, native)
        # Some versions rewrite default preferences while starting the CLI.
        write(prefs, json.dumps(current, indent=2) + "\n")
    validate_rewaita(theme)
    gtk_compat.apply(sys.modules[__name__], theme, rendered=modern)
    # Old global bind mounts shadowed each application's own gtk.css.
    # Remove only the exact six legacy permissions; keep unrelated overrides.
    edit_theme_file(DATA / "flatpak/overrides/global", lambda s: clean_overrides(s, "global"))


def run_rewaita_cli(theme, native):
    # Block Rewaita's optional browser access. Our separate userChrome installer
    # touches only visual assets in the selected Firefox profile.
    browser_paths = ("~/.waterfox", "~/snap/firefox/common/.mozilla/firefox",
                     "~/.var/app/org.mozilla.firefox/.mozilla/firefox", "~/.mozilla/firefox",
                     "~/.var/app/org.mozilla.firefox/config/mozilla/firefox",
                     "~/.var/app/io.gitlab.librewolf-community/.librewolf",
                     "~/.config/mozilla/firefox", "~/.var/app/net.waterfox.waterfox/.waterfox",
                     "~/.librewolf", "~/.zen", "~/.var/app/app.zen_browser.zen")
    # Without GNOME's accent key, let this Rewaita process use the preset accent.
    env = [] if native else ["--env=XDG_CURRENT_DESKTOP=Generic"]
    if not native:
        print("  GNOME lacks native accent support. Using the theme color in Rewaita.")
    run("flatpak", "run", *env, *("--nofilesystem=" + p for p in browser_paths),
        "--nofilesystem=~/.local/share/themes", APP, f"--theme={theme.slug}")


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


def panel_theme_name(theme, style="capsules"):
    suffix = "" if style == "capsules" else f"-{style}"
    return f"NeonHaze-2049-Panel-{theme.name}{suffix}"


panel_rgba = panels.rgba


def install_panel_theme(theme, style="capsules"):
    name = panel_theme_name(theme, style)
    folder = DATA / "themes" / name
    write(folder / "gnome-shell/gnome-shell.css", panels.stylesheet(theme, style))
    write(folder / PANEL_MARKER, "Managed by Neon Haze 2049\n")
    load_dconf("/org/gnome/shell/extensions/user-theme/", f"[/]\nname='{name}'\n")
    # Blur My Shell draws a separate background behind the entire top bar.
    # Disable it only for the panel; its dock, popups and apps remain blurred.
    load_dconf("/org/gnome/shell/extensions/blur-my-shell/", "[panel]\nblur=false\n")


def install_extension(uuid, major):
    info = extension_info(uuid, major)
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "extension.zip"
        with (urllib.request.urlopen(EGO + info["download_url"], timeout=60) as response,
              file.open("wb") as out):
            shutil.copyfileobj(response, out)
        with zipfile.ZipFile(file) as archive:
            meta = json.loads(archive.read("metadata.json"))
            versions = meta.get("shell-version") if isinstance(meta, dict) else None
            if (not isinstance(versions, list) or major not in versions
                    or meta.get("uuid") != uuid or "extension.js" not in archive.namelist()):
                raise RuntimeError(f"Incompatible extension archive: {uuid}")
        marker = STATE / "neon-haze-2049/installed-extensions" / uuid
        require_managed(marker, file_only=True)
        run("gnome-extensions", "install", str(file))
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()


def enabled_extensions():
    raw = run("gsettings", "get", "org.gnome.shell", "enabled-extensions", capture=True).stdout
    return ast.literal_eval(raw.strip().removeprefix("@as "))


def install_extensions(theme, style="capsules"):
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
        metadata = next((base / uuid / "metadata.json" for base in
                         (DATA / "gnome-shell/extensions", system)
                         if (base / uuid / "metadata.json").is_file()), None)
        if uuid in ubuntu and (system / ubuntu[uuid] / "metadata.json").is_file():
            print("  Keeping Ubuntu extension:", ubuntu[uuid])
            continue
        try:
            if metadata is None:
                install_extension(uuid, major)
            else:
                installed = read_json(metadata)
                versions = installed.get("shell-version") if isinstance(installed, dict) else None
                if not isinstance(versions, list) or major not in versions or installed.get("uuid") != uuid:
                    raise RuntimeError("Existing extension is incompatible; keeping it unchanged.")
        except (urllib.error.URLError, TimeoutError, RuntimeError, ValueError, zipfile.BadZipFile,
                subprocess.CalledProcessError, FileNotFoundError, KeyError) as error:
            print(f"  Skipped extension ({uuid}): {error}")
            continue
        enabled.append(uuid)
    snapshot_dconf("/org/gnome/shell/")
    for file in sorted((CONFIG / "extensions").glob("*.ini")):
        override = theme.config / "extensions" / file.name
        source = override if override.exists() else file
        load_dconf(f"/org/gnome/shell/extensions/{file.stem}/", source.read_text())
    if USER_THEME in enabled:
        install_panel_theme(theme, style)
    else:
        print("  User Themes unavailable. Keeping panel blur.")
    # Merge enabled extensions; do not remove unrelated entries.
    existing = enabled_extensions()
    # Keep the user's working monitor unless Astra was successfully available.
    if "monitor@astraext.github.io" in enabled:
        existing = [x for x in existing if x != "Vitals@CoreCoding.com"]
    result = list(dict.fromkeys(existing + enabled))
    skipped = settings("org.gnome.shell", {"enabled-extensions": repr(result),
                                          "disable-user-extensions": "false"})
    if not skipped:
        print("GNOME extensions installed/configured. Log out/in to load newly installed extensions.")


def apply_wallpaper(wallpaper):
    snapshot_dconf("/org/gnome/desktop/background/")
    uri = repr(wallpaper.as_uri())
    settings("org.gnome.desktop.background", {"picture-uri": uri, "picture-uri-dark": uri})


def apply_window_buttons():
    schema = "org.gnome.desktop.wm.preferences"
    result = run("gsettings", "get", schema, "button-layout", capture=True, check=False)
    if result.returncode or not result.stdout.strip():
        return
    layout = ast.literal_eval(result.stdout.strip())
    sides = [list(filter(None, side.split(","))) for side in layout.split(":")]
    if len(sides) != 2:
        return
    left, right = sides
    missing = [key for key in ("minimize", "maximize") if key not in left + right]
    if not missing:
        return
    if "close" in left:
        left.extend(reversed(missing))
    else:
        index = right.index("close") if "close" in right else len(right)
        right[index:index] = missing
    updated = ":".join(",".join(side) for side in sides)
    snapshot_dconf(WM_PREFS)
    marker = STATE / "neon-haze-2049/window-buttons.json"
    require_managed(marker, file_only=True)
    original = run("dconf", "read", WM_PREFS + "button-layout", capture=True).stdout.strip()
    if not settings(schema, {"button-layout": repr(updated)}):
        write(marker, json.dumps({"original": original, "installed": repr(updated)}) + "\n")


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
    apply_window_buttons()
    cursor.apply(sys.modules[__name__], interface)
    apply_wallpaper(wallpaper)
    configure_ptyxis(c)


def configure_ptyxis(appearance):
    schemas = run("gsettings", "list-schemas", capture=True).stdout.splitlines()
    if "org.gnome.Ptyxis" not in schemas:
        print("  Ptyxis unavailable. Saved palette for later use.")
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


def developer_files():
    return {
        "config.jsonc": CONF / "fastfetch/config.jsonc",
        "starship.toml": Path(os.environ.get("STARSHIP_CONFIG") or CONF / "starship.toml").expanduser(),
        "neon-haze.lua": CONF / "nvim/colors/neon-haze.lua",
        "activate.lua": CONF / "nvim/after/plugin/neon-haze.lua",
    }


def configure_shell(remove=False):
    rc = Path(os.environ.get("ZDOTDIR") or HOME) / ".zshrc"
    if remove:
        edit_theme_file(rc, lambda text: re.sub(
            r"(?ms)^# >>> Neon Haze 2049 >>>\n.*?^# <<< Neon Haze 2049 <<<\n?", "", text))
        return
    shell_setup.install()
    try:
        require_managed(rc, file_only=True)
    except ValueError:
        print("Skipped redirected or unmanaged path:", rc)
        return
    old = rc.read_text() if rc.exists() else ""
    if "# >>> Neon Haze 2049 >>>" in old:
        return
    block = (ASSETS / "developer/shell.zsh").read_text()
    content = old + ("\n" if old and not old.endswith("\n") else "") + block
    run("zsh", "-fn", input=content)
    write(rc, content)


def configure_developer(theme=None):
    """Keep the first original across switches and never discard later edits."""
    for name, path in developer_files().items():
        state = STATE / "neon-haze-2049/developer" / name
        saved = state / "original"
        managed = state / "installed"
        if theme is None and not managed.exists():
            continue
        try:
            for candidate in (path, saved, managed):
                require_managed(candidate, file_only=True)
        except ValueError:
            print("Skipped redirected or unmanaged path:", path)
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
                replace_file(path, lambda tmp: shutil.copy2(saved, tmp))
            archive_theme_file(state)
            continue
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        if BACKUP is not None and not managed.exists() and not saved.exists() and path.exists():
            replace_file(saved, lambda tmp: shutil.copy2(path, tmp))
        layout = saved if saved.exists() else path
        original = layout.read_text(encoding="utf-8") if layout.exists() else ""
        content = render_developer(theme, name, original)
        write(path, content)
        replace_file(managed, lambda tmp: tmp.write_text(content, encoding="utf-8"), preserve_mode=True)


def vscode_settings_files():
    yield CONF / "Code/User/settings.json"
    yield HOME / ".var/app" / VSCODE_FLATPAK / "config/Code/User/settings.json"


def vscode_installations():
    native, flatpak = vscode_settings_files()
    if shutil.which("code"):
        yield ("code",), native, None
    if (shutil.which("flatpak") and
            run("flatpak", "info", VSCODE_FLATPAK, check=False, capture=True).returncode == 0):
        # The app's own cache is visible inside its sandbox without a new override.
        cache = HOME / ".var/app" / VSCODE_FLATPAK / "cache"
        yield ("flatpak", "run", VSCODE_FLATPAK), flatpak, cache


def configure_vscode(theme, *, reuse=False):
    installations = list(vscode_installations())
    if not installations:
        print("VS Code not installed; theme sources are in assets/vscode.")
        return
    changes = {"workbench.colorTheme": theme.label,
               "editor.fontFamily": "'JetBrainsMono Nerd Font', monospace",
               "terminal.integrated.fontFamily": "'JetBrainsMono Nerd Font', monospace"}
    for command, manifest, cache in installations:
        require_managed(manifest, file_only=True)
        text = manifest.read_text() if manifest.exists() else "{}\n"
        updated = patch_jsonc(text, changes)
        if not reuse or "jarvis." + theme.slug not in run(*command, "--list-extensions", capture=True).stdout.lower().splitlines():
            install_vsix(theme, command=command, cache=cache)
        if updated != text:
            write(manifest, updated)


def install_vsix(theme, *, command=("code",), cache=None):
    # Install a real VSIX through the supported CLI, not a copied cache.
    if cache is not None:
        require_managed(cache)
        cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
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
        run(*command, "--install-extension", str(vsix))


def firefox_profiles():
    roots = [CONF/"mozilla/firefox", HOME/".mozilla/firefox", HOME/"snap/firefox/common/.mozilla/firefox",
             HOME/".var/app/org.mozilla.firefox/config/mozilla/firefox",
             HOME/".var/app/org.mozilla.firefox/.mozilla/firefox"]
    for root in dict.fromkeys(roots):
        ini = root / "profiles.ini"
        if not ini.is_file() or root.resolve() != root or ini.resolve() != ini:
            continue
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read(ini)
        for section in cfg.sections():
            if not section.startswith("Profile") or not cfg.has_option(section, "Path"):
                continue
            # Avoid absolute or escaping profiles; only modify ordinary local profile dirs.
            if cfg.get(section, "IsRelative", fallback="0") != "1":
                continue
            profile = root / cfg.get(section, "Path")
            if profile.resolve() != profile or not profile.is_relative_to(root) or not profile.is_dir():
                continue
            yield profile


FIREFOX_IMPORT = '@import url("neon-haze.css");'


def firefox_import(text):
    """Keep user rules intact and place Neon after Rewaita in the import block."""
    text = re.sub(r'(?m)^[ \t]*' + re.escape(FIREFOX_IMPORT) + r'[ \t]*(?:\r?\n|$)', '', text)
    leading = re.match(r'\ufeff?(?:\s*@charset\s+"[^"]+"\s*;)?', text, re.IGNORECASE)
    pos = leading.end()
    statement = re.compile(r'(?:\s|/\*.*?\*/)*@import\s+[^;]+;', re.IGNORECASE | re.DOTALL)
    while match := statement.match(text, pos):
        pos = match.end()
    before, after = text[:pos], text[pos:]
    return before + ("\n" if before else "") + FIREFOX_IMPORT + "\n" + after.lstrip("\r\n")


def configure_firefox(theme):
    count = 0
    palette = (theme.assets / "browsers/firefox/neon-haze.css").read_text()
    rules = (ASSETS / "browsers/firefox/toolbar.css").read_text()
    for profile in dict.fromkeys(firefox_profiles()):
        chrome = profile / "chrome"
        css = chrome / "userChrome.css"
        js = profile / "user.js"
        target = chrome / "neon-haze.css"
        if any(path.is_symlink() for path in (chrome, css, js, target)):
            print("Skipped redirected Firefox files:", profile.name)
            continue
        text = js.read_text() if js.exists() else ""
        pref = "toolkit.legacyUserProfileCustomizations.stylesheets"
        values = re.findall(r'(?m)^\s*user_pref\s*\(\s*"' + re.escape(pref) + r'"\s*,\s*(true|false)\s*\)', text)
        if values and values[-1] == "false":
            print(f"Firefox {profile.name}: user.js disables {pref}. Enable it and retry.")
            continue
        write(target, palette + "\n" + rules)
        original = css.read_text() if css.exists() else ""
        updated = firefox_import(original)
        if updated != original:
            write(css, updated)
        if not values:
            write(js, text.rstrip() + '\nuser_pref("' + pref + '", true);\n')
        count += 1
    if count:
        print(f"Firefox: updated {count} profile(s). Fully quit Firefox and reopen it.")
    else:
        print("No Firefox profiles updated. Check about:profiles and user.js.")
    return count


def configure_browsers(theme):
    configure_firefox(theme)
    dest = DATA / "neon-haze-2049/chromium"
    put(theme.assets / "browsers/chromium/manifest.json", dest / "manifest.json")
    print("Chrome/Chromium: choose Load unpacked in chrome://extensions and select", dest)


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
    # A prior keyfile can point at the same wallpaper/logo filenames we overwrite.
    previous = [Path(target), *(Path("/usr/local/share/neon-haze-2049") / name
                                for name in ("wallpaper.png", "wallpaper.jpg", "gdm-logo.png"))]
    for path in previous:
        require_canonical(path)
    if BACKUP is not None:
        existing = [str(path) for path in previous if path.exists() and not path.is_symlink()]
        if existing:
            dest = "/var/backups/neon-haze-2049/" + STAMP
            run("sudo", "mkdir", "-p", dest)
            run("sudo", "cp", "-a", *existing, dest + "/")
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
    for path in (interface, background, terminal, shell, WM_PREFS):
        snapshot_dconf(path)

    managed = {e["uuid"] for e in read_json(CONFIG / "extensions.json")}
    enabled = enabled_extensions()
    keep = [uuid for uuid in enabled if uuid not in managed]
    if keep != enabled:
        run("gsettings", "set", "org.gnome.shell", "enabled-extensions", repr(keep))

    keys = [interface + key for key in appearance["org.gnome.desktop.interface"]]
    marker = STATE / "neon-haze-2049/window-buttons.json"
    if marker.is_file():
        require_managed(marker, file_only=True)
        record = read_json(marker)
        key = WM_PREFS + "button-layout"
        if run("dconf", "read", key, capture=True).stdout.strip() == record["installed"]:
            if record["original"]:
                run("dconf", "write", key, record["original"])
            else:
                keys.append(key)
        archive_theme_file(marker)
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
    try:
        require_managed(path)
        require_canonical(BACKUP)
        dest = BACKUP / backup_slot(path, "removed")
        require_canonical(dest)
    except ValueError:
        print("Skipped redirected or unmanaged path:", path)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(path), str(dest))


def edit_theme_file(path, transform):
    if not path.is_file():
        return
    try:
        require_managed(path, file_only=True)
    except ValueError:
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
    gtk_compat.clean(sys.modules[__name__])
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
        archive_theme_file(appdata / "themes/dark" / label)
    prefs = appdata / "prefs.json"
    if prefs.is_file() and not prefs.is_symlink():
        current = read_json(prefs)
        selected = [key for key in ("dark-theme", "dark_theme") if current.get(key) in labels]
        if selected:
            for key in selected:
                current[key] = "default"
            edit_theme_file(prefs, lambda _: json.dumps(current, indent=2) + "\n")
    for name in ("global", APP, "io.github.gillesdegottex.FMIT"):
        edit_theme_file(DATA / "flatpak/overrides" / name, lambda s, item=name: clean_overrides(s, item))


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
        for style in panels.STYLES:
            panel = DATA / "themes" / panel_theme_name(theme, style)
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


def uninstall(dry_run, *, prompt=None):
    print("Reset GNOME appearance, fonts, icons, cursor, wallpaper and Ptyxis.")
    print("Disable bundled extensions and archive those recorded as installed by Neon.")
    print("Remove GTK, Firefox, Chromium, Starship, Fastfetch, Neovim and VS Code themes. Keep unrelated settings.")
    print("Remove managed GDM settings if present (sudo). Keep installed apps.")
    print("Backup:", BACKUP)
    if dry_run:
        print("No changes made.")
        return
    if os.geteuid() == 0:
        raise SystemExit("Run as a normal user, not root.")
    if not sys.stdin.isatty():
        raise SystemExit("Confirm uninstallation in a terminal.")
    try:
        answer = (prompt or input)("Type UNINSTALL to confirm or press Enter to cancel: ").strip()
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer != "UNINSTALL":
        print("Cancelled.")
        return
    require_canonical(BACKUP)
    BACKUP.mkdir(mode=0o700, parents=True)
    reset_desktop()
    cursor.clean(sys.modules[__name__])
    clean_gtk()
    clean_assets()
    configure_developer()
    configure_shell(remove=True)
    try:
        clean_vscode()
    except ValueError as error:
        print("VS Code settings left in place:", error)
    clean_gdm()
    print("Done. Restart apps and sign back in to GNOME.")
    print("Reset any active Chromium theme under Settings > Appearance.")


def clean_vscode():
    fonts = {"'JetBrainsMono Nerd Font', monospace"}
    managed = {"workbench.colorTheme": {Theme(k).label for k in THEMES},
               "editor.fontFamily": fonts, "terminal.integrated.fontFamily": fonts}
    for manifest in vscode_settings_files():
        edit_theme_file(manifest,
                        lambda text: patch_jsonc(text, managed, remove_matching=True) if text.strip() else text)
    for command, _, _ in vscode_installations():
        installed = run(*command, "--list-extensions", check=False, capture=True)
        for name in (f"jarvis.{Theme(k).slug}" for k in THEMES):
            if name in installed.stdout.lower().splitlines():
                result = run(*command, "--uninstall-extension", name, check=False)
                if result.returncode:
                    print("Could not uninstall VS Code theme:", name)


def clean_backups(dry_run, *, prompt=None):
    root = STATE / "neon-haze-2049/backups"
    from scripts.snapshots import entries
    try:
        targets = entries(STATE)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print(f"{len(targets)} backup(s) in {root}")
    for path in targets:
        print("  ", path.name)
    if dry_run or not targets:
        print("No changes made.")
        return
    if os.geteuid() == 0 or not sys.stdin.isatty():
        raise SystemExit("Confirm cleanup in a terminal as a normal user.")
    try:
        answer = (prompt or input)("Type DELETE to delete the listed backups: ")
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer.strip() != "DELETE":
        print("Cancelled.")
        return
    for path in targets:
        shutil.rmtree(path)
    print(f"{len(targets)} backup(s) deleted.")


def install(theme, choice, *, mode="full", dry_run=False, no_backup=False,
            gdm=False, skip_browsers=False, style="capsules"):
    """Apply a plan validated by the neon command."""
    if no_backup:
        print("WARNING: Backups disabled. Overwritten settings may be lost.")
    with theme_operation(no_backup) as skipped:
        _execute(theme, choice, mode, dry_run, gdm, skip_browsers, style)
        if dry_run:
            return
        if skipped:
            print("Backup:", BACKUP or "disabled")
            return partial_result(skipped)
        print(colored("  ✓ Done", theme.highlight, True), " · Backup:", BACKUP or "disabled")
        if mode == "full":
            print("  Restart apps and sign back in to GNOME.")


def _execute(theme, choice, mode, dry_run, gdm, skip_browsers, style):
    partial = mode != "full"
    if mode in ("full", "wallpaper"):
        print("  Wallpaper ·", theme.wallpaper_label(choice))
    plan = ("Starship, Fastfetch and Neovim" if mode == "dev" else
            "Wallpaper only" if mode == "wallpaper" else
            "Papirus-Dark icons and cursor" if mode == "icons" else
            "Browsers" if mode == "browsers" else "Full install")
    print(colored(f"  ◆ {theme.label}  /  {plan}", theme.accent, True))
    if not partial:
        print("  Top bar ·", panels.STYLES[style])
        print("  GNOME · GTK · Flatpak · Ptyxis · VS Code · Starship · Fastfetch · Neovim" +
              ("" if skip_browsers else " · Browsers"))
    def step(title, action, *params):
        print(colored("  ▸ ", theme.accent) + title, flush=True)
        return action(*params)

    if not partial or mode == "icons":
        print("  Packages ·", detect_manager() or "unknown distribution")
    if mode == "dev" or not partial:
        print("  Zsh · Oh My Zsh · plugins · Starship · eza")
    if dry_run:
        print("No changes made. GDM:", "opt-in" if gdm and mode != "browsers" else "skipped")
        return
    if os.geteuid() == 0:
        raise SystemExit("Run as your normal GNOME user, not root.")
    if not partial:
        check_desktop()
    if (not partial or mode == "icons") and not hasattr(tarfile, "data_filter"):
        raise SystemExit("Upgrade Python 3 to extract icons safely.")
    if BACKUP is not None:
        require_canonical(BACKUP)
        BACKUP.mkdir(mode=0o700, parents=True)
    if mode == "dev" or not partial:
        step("Setting up Zsh, Oh My Zsh, plugins, Starship and eza", configure_shell)
    if mode == "dev":
        step("Configuring Starship, Fastfetch and Neovim", configure_developer, theme)
    elif mode == "wallpaper":
        step("Applying wallpaper", apply_wallpaper, install_wallpaper(theme, choice))
    elif mode == "icons":
        step("Installing Papirus-Dark and cursor", install_icons, theme)
        apply_icons(theme)
    elif mode == "browsers":
        step("Configuring browsers", configure_browsers, theme)
    else:
        step("Checking packages", install_packages)
        step("Installing icons, cursor and fonts", install_assets, theme)
        wallpaper = install_wallpaper(theme, choice)
        step("Configuring GTK and Flatpak", install_rewaita, theme)
        step("Applying GNOME appearance", apply_appearance, wallpaper, theme)
        step("Configuring extensions", install_extensions, theme, style)
        step("Configuring VS Code", configure_vscode, theme)
        step("Configuring Starship, Fastfetch and Neovim", configure_developer, theme)
        if not skip_browsers:
            step("Configuring browsers", configure_browsers, theme)
        if gdm:
            step("Configuring login screen", configure_gdm, theme, wallpaper)
