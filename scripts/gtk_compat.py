"""Palette-only GTK compatibility, including isolated Flatpak config homes."""
import ctypes
import json
import re
from pathlib import Path

MARKER = "/* Neon Haze 2049 managed GTK palette */"
CSS_NAME = "neon-haze-compat.css"
IMPORT = f'@import url("{CSS_NAME}"); /* Neon Haze 2049 */\n'
RC_BEGIN = "# >>> Neon Haze 2049 GTK2 >>>"
RC_END = "# <<< Neon Haze 2049 GTK2 <<<"
APP_ID = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){2,}")
RC_MARKER = "# Neon Haze 2049 managed GTK2 palette"


def palette(theme):
    source = (theme.assets / "rewaita" / (theme.label + ".css")).read_text()
    colors = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6});", source))
    colors.update({"accent-bg-color": theme.accent, "accent-color": theme.accent,
                   "accent-fg-color": "#151921"})
    return colors


def stylesheet(theme, *, modern=False, widgets=True, gtk4=False):
    colors = palette(theme)
    aliases = {
        "theme-bg-color": colors["window-bg-color"],
        "theme-fg-color": colors["window-fg-color"],
        "theme-base-color": colors["view-bg-color"],
        "theme-text-color": colors["view-fg-color"],
        "theme-selected-bg-color": colors["accent-bg-color"],
        "theme-selected-fg-color": colors["accent-fg-color"],
        "theme-unfocused-bg-color": colors["window-bg-color"],
        "theme-unfocused-fg-color": colors["window-fg-color"],
        "theme-unfocused-base-color": colors["view-bg-color"],
        "theme-unfocused-text-color": colors["view-fg-color"],
        "theme-unfocused-selected-bg-color": colors["accent-bg-color"],
        "theme-unfocused-selected-fg-color": colors["accent-fg-color"],
        "borders": colors["headerbar-border-color"],
        "unfocused-borders": colors["headerbar-border-color"],
        "link-color": colors["accent-color"],
    }
    lines = [MARKER]
    for name, value in (colors | aliases).items():
        lines.append(f"@define-color {name} {value};")
        if "-" in name:
            lines.append(f"@define-color {name.replace('-', '_')} {value};")
    if modern:
        lines.extend([":root {", *(f"  --{k}: {v};" for k, v in colors.items()), "}"])
    if widgets:
        # Only common GTK nodes; retain the toolkit's sizes, borders and radii.
        lines.extend([
            "window.background, dialog { background-color: @window_bg_color; color: @window_fg_color; }",
            "headerbar, .titlebar { background-color: @headerbar_bg_color; color: @headerbar_fg_color; }",
            "popover contents, menu { background-color: @popover_bg_color; color: @popover_fg_color; }",
            "entry, textview text, .view { background-color: @view_bg_color; color: @view_fg_color; }",
            "selection, row:selected { background-color: @accent_bg_color; color: @accent_fg_color; }",
            "button.suggested-action { background-color: @accent_bg_color; color: @accent_fg_color; }",
        ])
    # The modern Rewaita CLI cannot render its extra options. Honor the
    # existing window-borders preference in both native and sandbox palettes.
    prefs = json.loads((theme.assets / "rewaita/prefs.json").read_text())
    if prefs.get("window", False):
        # A shadow ring avoids changing window geometry or rounding.
        normal = (":not(.maximized):not(.fullscreen):not(.tiled)"
                  ":not(.tiled-top):not(.tiled-right):not(.tiled-bottom):not(.tiled-left)")
        selectors = [f"window.{kind}{normal}" for kind in ("csd", "solid-csd")]
        if not gtk4:
            selectors = [selector + " decoration" for selector in selectors]
        lines.extend([
            ", ".join(selectors) + " {",
            "  box-shadow: 0 0 0 2px @accent_bg_color, 0 8px 24px rgba(0,0,0,0.32);",
            "}",
        ])
    return "\n".join(lines) + "\n"


def gtk2_stylesheet(theme):
    c = palette(theme)
    lines = [RC_MARKER, 'style "neon-haze-2049" {']
    states = {
        "NORMAL": (c["window-bg-color"], c["window-fg-color"]),
        "ACTIVE": (c["headerbar-bg-color"], c["window-fg-color"]),
        "PRELIGHT": (c["card-bg-color"], c["window-fg-color"]),
        "SELECTED": (c["accent-bg-color"], c["accent-fg-color"]),
        "INSENSITIVE": (c["window-bg-color"], c["dark-1"]),
    }
    for state, (bg, fg) in states.items():
        base = c["view-bg-color"] if state == "NORMAL" else bg
        for key, value in (("bg", bg), ("fg", fg), ("base", base), ("text", fg)):
            lines.append(f'  {key}[{state}] = "{value}"')
    lines.extend(["}", 'class "GtkWidget" style "neon-haze-2049"'])
    return "\n".join(lines) + "\n"


def native_modern():
    try:
        return ctypes.CDLL("libgtk-4.so.1").gtk_get_minor_version() >= 16
    except OSError:
        return False


def runtime_modern(app, runtime):
    if not runtime:
        return False
    result = app.run("flatpak", "info", "--show-location", runtime, check=False, capture=True)
    if result.returncode or not result.stdout.strip():
        return False
    root = Path(result.stdout.strip()) / "files"
    for pattern in ("lib*/libgtk-4.so.1.*", "lib*/*/libgtk-4.so.1.*"):
        for file in root.glob(pattern):
            match = re.fullmatch(r"libgtk-4\.so\.1\.(\d+)\.\d+", file.name)
            if match and int(match[1]) >= 1600:
                return True
    return False


def flatpaks(app):
    if not app.shutil.which("flatpak"):
        return
    result = app.run("flatpak", "list", "--app", "--columns=application,runtime",
                     check=False, capture=True)
    if result.returncode:
        print("  Could not list installed Flatpaks; skipping their GTK palettes.")
        return
    seen = set()
    for line in result.stdout.splitlines():
        parts = line.split()
        if parts and APP_ID.fullmatch(parts[0]) and parts[0] not in seen:
            seen.add(parts[0])
            yield parts[0], parts[1] if len(parts) > 1 else ""


def changed(app, path, content):
    app.require_managed(path, file_only=True)
    if not path.exists() or path.read_text() != content:
        app.write(path, content)


def owned(app, path, content, marker):
    app.require_managed(path, file_only=True)
    if path.exists() and not path.read_text().startswith(marker):
        raise ValueError(f"Unmanaged palette already exists: {path}")
    changed(app, path, content)


def css_folder(app, folder, content):
    css = folder / "gtk.css"
    palette_file = folder / CSS_NAME
    app.require_managed(css, file_only=True)
    old = css.read_text() if css.exists() else ""
    owned(app, palette_file, content, MARKER)
    if IMPORT not in old:
        changed(app, css, IMPORT + old)


def apply_rewaita_css(app, theme):
    """Keep existing GTK rules and persistent customizations on a local render."""
    for version in ("3", "4"):
        folder = app.CONF / f"gtk-{version}.0"
        css = folder / "gtk.css"
        app.require_managed(css, file_only=True)
        old = css.read_text() if css.exists() else ""
        # The local GTK3 palette already includes the compatibility aliases.
        if version == "3":
            old = old.replace(IMPORT, "")
        modern = version == "4" and native_modern()
        changed(app, folder / "rewaita.css", stylesheet(
            theme, modern=modern, widgets=not modern, gtk4=version == "4"))
        if not old.strip() and (folder / "gtk-persistant.css").is_file():
            old = '@import url("gtk-persistant.css");\n' + old
        if not re.search(r"""(?m)^\s*@import\s+(?:url\(\s*)?["']?rewaita\.css["']?\s*\)?\s*;""", old):
            old = '@import url("rewaita.css");\n' + old
        changed(app, css, old)


def rc_block(text):
    return re.sub(r"(?ms)^" + re.escape(RC_BEGIN) + r"\n.*?^" +
                  re.escape(RC_END) + r"\n?", "", text)


def apply(app, theme, *, rendered=False):
    rc = app.HOME / ".gtkrc-2.0"
    rc_palette = app.CONF / "neon-haze-2049/gtk2.rc"
    app.require_managed(rc, file_only=True)
    old = rc.read_text() if rc.exists() else ""
    owned(app, rc_palette, gtk2_stylesheet(theme), RC_MARKER)
    prefix = rc_block(old)
    block = RC_BEGIN + "\ninclude " + json.dumps(str(rc_palette), ensure_ascii=False) + "\n" + RC_END + "\n"
    changed(app, rc, prefix + ("\n" if prefix and not prefix.endswith("\n") else "") + block)
    if not rendered:
        # Older Rewaita releases need aliases on GTK3 and a fallback on GTK4 < 4.16.
        css_folder(app, app.CONF / "gtk-3.0", stylesheet(theme))
        if not native_modern():
            changed(app, app.CONF / "gtk-4.0/rewaita.css", stylesheet(theme, gtk4=True))
    apply_flatpaks(app, theme)


def apply_flatpaks(app, theme):
    """Render each sandbox palette independently of native GNOME/Rewaita."""
    cache = {}
    for app_id, runtime in flatpaks(app):
        try:
            if runtime not in cache:
                cache[runtime] = runtime_modern(app, runtime)
            conf = app.HOME / ".var/app" / app_id / "config"
            for version in ("3", "4"):
                css_folder(app, conf / f"gtk-{version}.0", stylesheet(
                    theme, modern=version == "4" and cache[runtime], gtk4=version == "4"))
            print(f"  GTK palette: {app_id}")
        except (OSError, ValueError) as error:
            print(f"  Skipped GTK palette for {app_id}: {error}")


def folders(app):
    yield app.CONF / "gtk-3.0"
    root = app.HOME / ".var/app"
    if root.is_symlink() or not root.is_dir():
        return
    for folder in sorted(root.iterdir()):
        if APP_ID.fullmatch(folder.name) and folder.is_dir() and not folder.is_symlink():
            for version in ("3", "4"):
                target = folder / "config" / f"gtk-{version}.0"
                if (target / CSS_NAME).is_file():
                    yield target


def files(app):
    yield app.HOME / ".gtkrc-2.0"
    yield app.CONF / "neon-haze-2049/gtk2.rc"
    for folder in folders(app):
        if folder != app.CONF / "gtk-3.0":
            yield folder / "gtk.css"
        yield folder / CSS_NAME


def clean(app):
    rc_palette = app.CONF / "neon-haze-2049/gtk2.rc"
    for folder in folders(app):
        path = folder / CSS_NAME
        try:
            app.require_managed(path, file_only=True)
            if path.is_file() and path.read_text().startswith(MARKER):
                app.edit_theme_file(folder / "gtk.css", lambda s: s.replace(IMPORT, ""))
                app.archive_theme_file(path)
        except ValueError:
            continue
    try:
        app.require_managed(rc_palette, file_only=True)
        if rc_palette.is_file() and rc_palette.read_text().startswith(RC_MARKER):
            app.edit_theme_file(app.HOME / ".gtkrc-2.0", rc_block)
            app.archive_theme_file(rc_palette)
    except ValueError:
        pass
