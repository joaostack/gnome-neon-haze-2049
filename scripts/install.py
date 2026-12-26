#!/usr/bin/env python3
"""Install Neon Haze 2049 on Fedora Workstation, without replacing user data."""
import argparse
import ast
import configparser
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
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
GTK_FILES = ("gtk.css", "rewaita.css", "gtk-persistant.css")
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
BACKUP = STATE / "neon-haze-2049" / "backups" / STAMP


class Theme:
    def __init__(self, name):
        self.matrix = name == "matrix"
        self.root = ROOT / "themes/matrix" if self.matrix else ROOT
        self.assets = self.root / "assets"
        self.config = self.root / "config"
        self.label = "Matrix Black" if self.matrix else "Neon Haze Noir"
        self.slug = "matrix-black" if self.matrix else "neon-haze-noir"
        self.palette = "Matrix-Black" if self.matrix else "NeonHaze-Noir"
        self.wallpapers = (("default", "relay", "signal") if self.matrix
                           else ("default", "monsoon", "eclipse"))
        self.accent = "#50fa90" if self.matrix else "#ffb86c"


def choose_theme(requested):
    if requested:
        return requested
    if not sys.stdin.isatty():
        return "classic"
    print("\n  NEON HAZE 2049  /  GNOME\n")
    print("  1  Clássico (padrão)   · Neon Haze Noir, âmbar e ciano")
    print("  2  Matrix Black        · Preto fosco e verde fósforo\n")
    while True:
        try:
            choice = input("Escolha [1]: ").strip()
        except (EOFError, KeyboardInterrupt):
            raise SystemExit("\nInstalação cancelada.") from None
        if choice in ("", "1", "2"):
            return "matrix" if choice == "2" else "classic"
        print("Opção inválida. Digite 1 ou 2.")


def choose_wallpaper(theme, requested, interactive):
    if requested:
        if requested not in theme.wallpapers:
            raise ValueError(f"{theme.label}: choose from {', '.join(theme.wallpapers)}")
        return requested
    if not interactive:
        return "default"
    print(f"\n  {theme.label} / Wallpaper")
    for number, name in enumerate(theme.wallpapers, 1):
        print(f"  {number}  {name.title() if number > 1 else 'Original (padrão)'}")
    while True:
        try:
            choice = input("Wallpaper [1]: ").strip() or "1"
        except (EOFError, KeyboardInterrupt):
            raise SystemExit("\nInstalação cancelada.") from None
        if choice in ("1", "2", "3"):
            return theme.wallpapers[int(choice) - 1]
        print("Opção inválida. Digite 1, 2 ou 3.")


def install_wallpaper(theme, choice):
    if choice == "default":
        source = theme.assets / "wallpaper.png"
        name = "matrix.png" if theme.matrix else "wallpaper.png"
    else:
        source = theme.assets / "wallpapers" / f"{choice}.png"
        name = f"{theme.slug}-{choice}.png"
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
    if not (path.exists() or path.is_symlink()):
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
    name = path.strip("/").replace("/", "_")
    target = BACKUP / "dconf" / (name + ".ini")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text(run("dconf", "dump", path, capture=True).stdout)
    run("dconf", "load", path, input=contents)


def snapshot_dconf(path):
    target = BACKUP / "dconf" / (path.strip("/").replace("/", "_") + ".ini")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text(run("dconf", "dump", path, capture=True).stdout)


def settings(schema, values):
    for key, value in values.items():
        run("gsettings", "set", schema, key, value)


def install_packages():
    packages = ["gnome-shell", "gnome-shell-extension-places-menu", "adw-gtk3-theme",
                "ptyxis", "flatpak", "dconf", "fontconfig", "python3-gobject"]
    missing = [p for p in packages if run("rpm", "-q", p, check=False,
                                        capture=True).returncode]
    if missing:
        run("sudo", "dnf", "install", "-y", *missing)


def install_icons(theme):
    icons = DATA / "icons"
    icons.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        bundle = "icons.tar.xz" if theme.matrix else "icons.tar.gz"
        with tarfile.open(theme.assets / bundle) as archive:
            archive.extractall(temp, filter="data")
        for source in Path(temp).iterdir():
            dest = icons / source.name
            if dest.exists() or dest.is_symlink():
                backup(dest)
                # Keep the old copy rather than merging stale files or unlinking user data.
                old = BACKUP / "replaced-icons" / source.name
                old.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dest), str(old))
            shutil.move(str(source), str(dest))
            if shutil.which("gtk-update-icon-cache"):
                run("gtk-update-icon-cache", "-f", "-t", str(dest), check=False, capture=True)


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
    run("flatpak", "run", *("--nofilesystem=" + p for p in browser_paths),
        "--nofilesystem=~/.local/share/themes", APP, f"--theme={theme.slug}")
    # Some versions rewrite default preferences while starting the CLI.
    prefs.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    for ver in ("3", "4"):
        css = (CONF / f"gtk-{ver}.0/rewaita.css").read_text()
        if re.search(r"\*\s*\{\s*border-radius:\s*0(?:px)?\s*;", css):
            raise RuntimeError("Rewaita produced sharp corners; stop and inspect preferences.")
        if theme.accent not in css.lower():
            raise RuntimeError("Rewaita did not generate the expected accent.")


def extension_info(uuid, major):
    query = urllib.parse.urlencode({"uuid": uuid, "shell_version": major})
    with urllib.request.urlopen(EGO + "/extension-info/?" + query, timeout=30) as response:
        info = json.load(response)
    if info.get("uuid") != uuid or not info.get("download_url", "").startswith("/download-extension/"):
        raise RuntimeError(f"No compatible official extension for {uuid}")
    return info


def install_extensions(theme):
    major = re.search(r"\d+", run("gnome-shell", "--version", capture=True).stdout).group()
    wanted = read_json(CONFIG / "extensions.json")
    enabled = []
    for entry in wanted:
        uuid = entry["uuid"]
        exists = any((base / uuid / "metadata.json").is_file() for base in
                     (DATA / "gnome-shell/extensions", Path("/usr/share/gnome-shell/extensions")))
        if not exists:
            info = extension_info(uuid, major)
            with tempfile.TemporaryDirectory() as temp:
                file = Path(temp) / "extension.zip"
                with urllib.request.urlopen(EGO + info["download_url"], timeout=60) as response:
                    with file.open("wb") as out:
                        shutil.copyfileobj(response, out)
                with zipfile.ZipFile(file) as archive:
                    meta = json.loads(archive.read("metadata.json"))
                    if meta["uuid"] != uuid or major not in [str(v).split(".")[0] for v in meta["shell-version"]]:
                        raise RuntimeError(f"Incompatible extension archive: {uuid}")
                run("gnome-extensions", "install", str(file))
        enabled.append(uuid)
    snapshot_dconf("/org/gnome/shell/")
    for file in sorted((CONFIG / "extensions").glob("*.ini")):
        override = theme.config / "extensions" / file.name
        source = override if override.exists() else file
        load_dconf(f"/org/gnome/shell/extensions/{file.stem}/", source.read_text())
    # Merge enabled extensions; do not remove unrelated entries.
    raw = run("gsettings", "get", "org.gnome.shell", "enabled-extensions", capture=True).stdout.strip()
    existing = ast.literal_eval(raw.removeprefix("@as "))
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
    settings("org.gnome.desktop.interface", c["org.gnome.desktop.interface"])
    apply_wallpaper(wallpaper)
    settings("org.gnome.Ptyxis", c["org.gnome.Ptyxis"])
    uuid = run("gsettings", "get", "org.gnome.Ptyxis", "default-profile-uuid", capture=True).stdout.strip().strip("'")
    if uuid:
        settings(f"org.gnome.Ptyxis.Profile:/org/gnome/Ptyxis/Profiles/{uuid}/", c["ptyxis-profile"])


def patch_jsonc(text, updates):
    """Replace root-level string settings without stripping existing comments."""
    decoder = json.JSONDecoder()
    # JSONC token scanner: quoted strings, comments, punctuation and scalar tokens.
    tokens = list(re.finditer(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|[{}\[\]:,]|[^\s{}\[\]:,]+', text))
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
                if not value.group().startswith('"'):
                    raise ValueError(f"Existing {key} is not a string")
                changes.append((value.start(), value.end(), json.dumps(updates[key])))
                seen.add(key)
    if close is None: raise ValueError("Expected JSONC object")
    missing = {k:v for k,v in updates.items() if k not in seen}
    if missing:
        prior = [m for m in tokens if m.end() <= close]
        comma = "" if prior[-1].group() in ("{", ",") else ","
        block = comma + "\n" + ",\n".join("  "+json.dumps(k)+": "+json.dumps(v) for k,v in missing.items()) + "\n"
        changes.append((close, close, block))
    for a,b,value in sorted(changes, reverse=True):
        text = text[:a] + value + text[b:]
    return text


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
    roots = [CONF/"mozilla/firefox", HOME/".mozilla/firefox",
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
    if Path(target).exists():
        run("sudo", "cp", "-a", target, target + ".backup-" + STAMP)
    run("sudo", "install", "-D", "-m", "0644", str(ASSETS/"gdm-logo.png"),
        "/usr/local/share/neon-haze-2049/gdm-logo.png")
    run("sudo", "install", "-D", "-m", "0644", str(wallpaper),
        "/usr/local/share/neon-haze-2049/wallpaper.png")
    run("sudo", "install", "-D", "-m", "0644", str(theme.config / "gdm/90-neon-haze"), target)
    run("sudo", "dconf", "update")
    print("GDM appearance configuration installed; takes effect on the next greeter session.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dry-run", action="store_true", help="describe changes without writing")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--wallpaper-only", action="store_true", help="only change the desktop wallpaper")
    p.add_argument("--wallpaper", help="default, classic: monsoon/eclipse, matrix: relay/signal")
    mode.add_argument("--icons-only", action="store_true", help="install only icons and cursor")
    mode.add_argument("--browsers-only", action="store_true", help="only install browser themes")
    p.add_argument("--skip-browsers", action="store_true")
    p.add_argument("--gdm", action="store_true", help="opt in to supported GDM appearance settings")
    p.add_argument("--theme", choices=("classic", "matrix"), help="select a theme without the menu")
    args = p.parse_args()
    if args.icons_only and args.gdm:
        p.error("--icons-only cannot be combined with --gdm")
    if args.wallpaper_only and args.gdm:
        p.error("--wallpaper-only cannot be combined with --gdm")
    if args.wallpaper and (args.icons_only or args.browsers_only):
        p.error("--wallpaper requires desktop installation or --wallpaper-only")
    theme = Theme(choose_theme(args.theme))
    if not (args.icons_only or args.browsers_only):
        try:
            choice = choose_wallpaper(theme, args.wallpaper, not args.theme and sys.stdin.isatty())
        except ValueError as error:
            p.error(str(error))
        print("Wallpaper:", choice)
    plan = ("desktop wallpaper" if args.wallpaper_only else
            "icons and cursor" if args.icons_only else
            "browser themes" if args.browsers_only else
            "Fedora packages, fonts, cursor/icons, wallpaper, Rewaita, Flatpak, GNOME extensions, Ptyxis, VS Code"
            + ("" if args.skip_browsers else " and browsers"))
    print(f"Neon Haze 2049 / {theme.label}:", plan)
    if args.dry_run:
        print("No changes made. GDM:", "opt-in" if args.gdm and not args.browsers_only else "skipped")
        return
    if os.geteuid() == 0:
        raise SystemExit("Run as your normal GNOME user, not root.")
    BACKUP.mkdir(parents=True)
    if args.wallpaper_only:
        apply_wallpaper(install_wallpaper(theme, choice))
        return
    if args.icons_only:
        install_icons(theme)
        apply_icons(theme)
    elif args.browsers_only:
        configure_browsers(theme)
    else:
        if not Path("/etc/fedora-release").exists():
            raise SystemExit("This installer is designed for Fedora Workstation.")
        install_packages()
        install_assets(theme)
        wallpaper = install_wallpaper(theme, choice)
        install_rewaita(theme)
        apply_appearance(wallpaper, theme)
        install_extensions(theme)
        configure_vscode(theme)
        if not args.skip_browsers: configure_browsers(theme)
        if args.gdm: configure_gdm(theme, wallpaper)
    print("Completed. Backups:", BACKUP)
    print("Restart themed apps; log out/in for GNOME extensions.")


if __name__ == "__main__":
    main()
