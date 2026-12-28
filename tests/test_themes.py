import configparser
import json
import re
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts import cli
from test_install import ROOT, installer


class ThemeTests(unittest.TestCase):
    def test_dashboard_routing(self):
        with patch.object(installer.sys.stdin, "isatty", return_value=True), \
                patch.object(installer.sys.stdout, "isatty", return_value=True), \
                patch("scripts.picker.launch") as launch:
            for command in ("install", "apply", "customize", "wallpaper"):
                cli.main([command, "--dry-run"])
                launch.assert_called_with(dry_run=True, section=command, theme=None)

    def test_bar_styles(self):
        for name in installer.THEMES:
            theme = installer.Theme(name)
            variants = {installer.panels.stylesheet(theme, style) for style in installer.panels.STYLES}
            self.assertEqual(len(installer.panels.STYLES), 19)
            self.assertEqual(len(variants), 19)
            for css in variants:
                self.assertNotRegex(css, r"@[A-Z]+@")
                self.assertIn("screen-sharing-indicator", css)
                self.assertIn("screen-recording-indicator", css)

    def test_technical_and_professional_contrast(self):
        def luminance(color):
            channels = [n / 255 for n in bytes.fromhex(color[1:])]
            linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
            return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722)))

        for key in ("cipher", "trace", "red", "slate", "cobalt", "alpine",
                    "walnut", "harbor", "oxford", "shoji", "span"):
            theme = installer.Theme(key)
            colors = installer.developer_palette(theme)
            for role in ("fg", "muted", "amber", "cyan", "red", "green", "blue", "pink"):
                with self.subTest(theme=key, role=role):
                    ratio = (luminance(colors[role]) + 0.05) / (luminance(theme.bg) + 0.05)
                    self.assertGreaterEqual(ratio, 4.5)

    def test_color_support(self):
        with patch.object(installer.sys.stdout, "isatty", return_value=True), \
                patch.dict(installer.os.environ, {"TERM": "xterm-256color"}, clear=True):
            self.assertIn("38;2;255;184;108", installer.colored("A", "#ffb86c"))
            installer.os.environ["NO_COLOR"] = "1"
            self.assertEqual(installer.colored("A", "#ffb86c"), "A")

    def test_papirus_variants(self):
        colors = ["orange", "green", "blue", "pink", "violet", "red", "teal",
                  "orange", "green", "teal", "violet", "pink",
                  "green", "orange", "red", "blue", "blue", "teal",
                  "orange", "blue", "red", "green", "violet", "teal"]
        for key, color in zip(installer.THEMES, colors, strict=True):
            t = installer.Theme(key)
            interface = installer.read_json(t.config / "appearance.json")["org.gnome.desktop.interface"]
            self.assertEqual(interface["icon-theme"], repr(f"Papirus-Dark-NeonHaze-{color.title()}"))
            self.assertEqual(interface["cursor-size"], "24")
            self.assertIn(t.accent, (t.assets / f"ptyxis/{t.palette}.palette").read_text().lower())
            self.assertIn(t.accent, (t.assets / "rewaita" / (t.label + ".css")).read_text().lower())

    def test_partial_conflicts(self):
        for flags in (["--browsers-only", "--gdm"], ["--browsers-only", "--skip-browsers"],
                      ["--icons-only", "--skip-browsers"], ["--dev-only", "--wallpaper", "default"],
                      ["--dev-only", "--icons-only"]):
            result = subprocess.run([str(ROOT / "neon"), "install", "classic", "--dry-run", *flags],
                                    input="", capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)

    def test_unattended(self):
        with patch.object(installer.sys.stdin, "isatty", return_value=False):
            with patch("sys.stderr"):
                self.assertEqual(cli.main(["install"]), 1)

    def test_cli(self):
        for key in installer.THEMES:
            label = installer.Theme(key).label
            out = subprocess.check_output([str(ROOT / "neon"), "install",
                                           key, "--dry-run", "--skip-browsers"], text=True)
            self.assertIn(label, out)
            self.assertIn("No changes made", out)
            self.assertNotIn("browsers", out)

    def test_theme_files(self):
        for key in installer.THEMES:
            t = installer.Theme(key)
            read = installer.read_json
            profile = read(t.config / "appearance.json")
            self.assertEqual(profile["ptyxis-profile"]["palette"], repr(t.palette))
            self.assertTrue((t.assets / f"ptyxis/{t.palette}.palette").is_file())
            self.assertTrue(t.wallpaper_source("default").is_file())
            prefs = read(t.assets / "rewaita/prefs.json")
            self.assertEqual(prefs["dark-theme"], t.label + ".css")
            self.assertEqual(prefs["accent"], profile["org.gnome.desktop.interface"]["accent-color"])
            self.assertIn(t.accent, (t.assets / "rewaita" / prefs["dark-theme"]).read_text().lower())
            self.assertIn("dash-max-icon-size=48", (t.config / "extensions/dash-to-dock.ini").read_text())
            self.assertIn(t.accent, (t.assets / "browsers/firefox/neon-haze.css").read_text())
            self.assertEqual(read(t.assets / "browsers/chromium/manifest.json")["name"], t.label)
            self.assertIn("accent-color=" + prefs["accent"], (t.config / "gdm/90-neon-haze").read_text())

    def test_blur_on_all_presets(self):
        for key in installer.THEMES:
            with self.subTest(theme=key):
                t = installer.Theme(key)
                config = t.config / "extensions"
                blur = configparser.ConfigParser(interpolation=None)
                blur.read(config / "blur-my-shell.ini")
                for section in ("panel", "dash-to-dock", "overview", "applications"):
                    self.assertTrue(blur.getboolean(section, "blur"))
                for section in ("panel", "dash-to-dock"):
                    self.assertTrue(blur.getboolean(section, "override-background"))
                    self.assertTrue(blur.getboolean(section, "static-blur"))
                self.assertFalse(blur.getboolean("panel", "override-background-dynamically"))
                app = blur["applications"]
                self.assertFalse(app.getboolean("enable-all"))
                self.assertFalse(app.getboolean("dynamic-opacity"))
                self.assertEqual(app["whitelist"], "['org.gnome.Ptyxis']")
                self.assertNotIn("org.gnome.Ptyxis", app["blacklist"])
                self.assertTrue(0 < app.getint("opacity") < 255)
                pipelines = blur["/"]["pipelines"]
                for effect in ("effect_neon_haze_panel_tint", "effect_dock_color"):
                    match = re.search(r"'id': <'" + effect +
                                      r"'>, 'params': <\{'color': <\(([^)]+)\)>", pipelines)
                    self.assertIsNotNone(match)
                    rgba = [float(v) for v in match.group(1).split(",")]
                    self.assertEqual(len(rgba), 4)
                    self.assertTrue(0 < rgba[3] < 1)
                dock = configparser.ConfigParser()
                dock.read(config / "dash-to-dock.ini")
                self.assertEqual(dock.getint("/", "dash-max-icon-size"), 48)
                self.assertTrue(dock.getboolean("/", "apply-custom-theme"))
                self.assertTrue(0 < dock.getfloat("/", "background-opacity") < 1)
                profile = installer.read_json(t.config / "appearance.json")["ptyxis-profile"]
                self.assertTrue(0 < float(profile["opacity"]) < 1)

    def test_panel_capsules_all_presets(self):
        with tempfile.TemporaryDirectory() as temp, \
                patch.object(installer, "DATA", Path(temp)), \
                patch.object(installer, "backup"), \
                patch.object(installer, "load_dconf") as load:
            for key in installer.THEMES:
                t = installer.Theme(key)
                installer.install_panel_theme(t)
                folder = Path(temp) / "themes" / installer.panel_theme_name(t)
                css = (folder / "gnome-shell/gnome-shell.css").read_text()
                self.assertTrue((folder / installer.PANEL_MARKER).is_file())
                self.assertIn("#panel, #panel:overview", css)
                self.assertIn("background-color: transparent !important", css)
                self.assertIn("border-radius: 999px", css)
                self.assertIn(installer.panel_rgba(t.bg, 0.88), css)
                self.assertIn(t.accent, css)
                self.assertNotRegex(css, r"@[A-Z]+@")
                load.assert_any_call("/org/gnome/shell/extensions/user-theme/",
                                     f"[/]\nname='{installer.panel_theme_name(t)}'\n")
                load.assert_any_call("/org/gnome/shell/extensions/blur-my-shell/",
                                     "[panel]\nblur=false\n")
                load.reset_mock()

    def test_vscode_switch(self):
        def check_archive(command, flag, path):
            with zipfile.ZipFile(path) as archive:
                package = json.loads(archive.read("extension/package.json"))
                theme = package["contributes"]["themes"][0]
                data = json.loads(archive.read("extension/" + theme["path"].removeprefix("./")))
                self.assertEqual(data["name"], theme["label"])

        with tempfile.TemporaryDirectory() as temp, \
                patch.object(installer, "CONF", Path(temp)), \
                patch.object(installer, "backup"), \
                patch.object(installer.shutil, "which", side_effect=lambda name: name if name == "code" else None), \
                patch.object(installer, "run", side_effect=check_archive):
            for key in reversed(installer.THEMES):
                t = installer.Theme(key)
                installer.configure_vscode(t)
                settings = installer.read_json(Path(temp) / "Code/User/settings.json")
                self.assertEqual(settings["workbench.colorTheme"], t.label)

    def test_papirus_dependency(self):
        with patch.object(installer, "papirus_available", side_effect=[False, True, True]), \
                patch.object(installer, "detect_manager", return_value="dnf"), \
                patch.object(installer, "package_installed", return_value=False), \
                patch.object(installer.shutil, "which", return_value="/usr/bin/dnf"), \
                patch.object(installer, "run") as run:
            installer.ensure_papirus()
            installer.ensure_papirus()
            run.assert_called_once_with("sudo", "dnf", "install", "-y", "papirus-icon-theme")

    def test_matrix_icons_only(self):
        with tempfile.TemporaryDirectory() as temp, \
                patch.object(installer, "DATA", Path(temp)), \
                patch.object(installer, "BACKUP", Path(temp) / "backup"), \
                patch.object(installer, "snapshot_dconf"), \
                patch.object(installer, "settings") as settings, \
                patch.object(installer.os, "geteuid", return_value=1000), \
                patch.object(installer.sys, "argv", ["neon", "install", "matrix", "--icons-only"]):
            base = Path(temp) / "icons/Papirus-Dark"
            (base / "48x48/apps").mkdir(parents=True)
            (base / "index.theme").write_text("existing")
            self.assertEqual(cli.main(), 0)
            settings.assert_called_once_with("org.gnome.desktop.interface", {
                "icon-theme": "'Papirus-Dark-NeonHaze-Green'",
                "cursor-theme": "'Matrix-Black-Cursor'",
                "cursor-size": "24",
            })
            icons = Path(temp) / "icons"
            self.assertEqual({p.name for p in icons.iterdir()},
                             {"Papirus-Dark", "Papirus-Dark-NeonHaze-Green", "Matrix-Black-Cursor", "default"})
            self.assertEqual((base / "index.theme").read_text(), "existing")
            self.assertFalse((base / installer.ICON_MARKER).exists())
            variant = icons / "Papirus-Dark-NeonHaze-Green"
            self.assertIn("Inherits=Papirus-Dark", (variant / "index.theme").read_text())
            self.assertTrue((variant / "48x48/places/folder.svg").is_file())
            for name in ("default", "left_ptr", "text", "pointer", "wait", "nwse-resize"):
                data = (icons / "Matrix-Black-Cursor/cursors" / name).read_bytes()
                self.assertEqual(data[:4], b"Xcur")
                self.assertIn(bytes.fromhex("90fa50ff"), data)

    def test_wallpaper_options(self):
        theme = installer.Theme("matrix")
        self.assertEqual(installer.choose_wallpaper(theme, None), "default")
        self.assertEqual(installer.choose_wallpaper(theme, "signal"), "signal")
        with self.assertRaises(ValueError):
            installer.choose_wallpaper(theme, "eclipse")

    def test_classic_wallpaper_default_and_original(self):
        theme = installer.Theme("classic")
        self.assertEqual(theme.default_file, "cyberpunk.jpg")
        self.assertEqual(theme.wallpaper_source("default"), ROOT / "assets/cyberpunk.jpg")
        self.assertEqual(theme.wallpaper_source("original"), ROOT / "assets/wallpaper.jpg")
        self.assertEqual(installer.choose_wallpaper(theme, "original"), "original")
        self.assertIn("assets/desktop-preview.png", (ROOT / "README.md").read_text())
        self.assertTrue((ROOT / "assets/desktop-preview.png").is_file())

    def test_gdm_wallpaper_uses_real_extension(self):
        original_read = Path.read_text
        commands = []
        def read(path, *args, **kwargs):
            if path == Path("/etc/dconf/profile/gdm"):
                return "system-db:gdm"
            return original_read(path, *args, **kwargs)
        def run(*args, **kwargs):
            commands.append(args)
            if args[-1] == "/etc/dconf/db/gdm.d/90-neon-haze" and args[1] == "install":
                self.assertIn("wallpaper.jpg", Path(args[-2]).read_text())
        with patch.object(Path, "exists", return_value=True), \
                patch.object(Path, "read_text", read), patch.object(installer, "run", side_effect=run):
            installer.configure_gdm(installer.Theme("classic"), ROOT / "assets/cyberpunk.jpg")
        self.assertTrue(any(args[-1] == "/usr/local/share/neon-haze-2049/wallpaper.jpg"
                            for args in commands))

    def test_document_and_monitor_fonts(self):
        for key in installer.THEMES:
            theme = installer.Theme(key)
            interface = installer.read_json(theme.config / "appearance.json")["org.gnome.desktop.interface"]
            self.assertEqual(interface["document-font-name"], "'Space Grotesk Medium 11'")
            monitor = configparser.ConfigParser(interpolation=None)
            monitor.read(theme.config / "extensions/astra-monitor.ini")
            self.assertEqual(monitor["/"]["headers-font-family"], "'Space Grotesk'")
            self.assertEqual(monitor.getint("/", "headers-font-size"), 11)

    def test_new_theme_icons(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(installer, "DATA", Path(temp)), \
                patch.object(installer, "ensure_papirus"), patch.object(installer, "BACKUP", None), \
                patch.object(installer.shutil, "which", return_value=None):
            for key in installer.ICON_SOURCES:
                theme = installer.Theme(key)
                installer.install_icons(theme)
                installer.install_icons(theme)
                interface = installer.read_json(theme.config / "appearance.json")["org.gnome.desktop.interface"]
                cursor = interface["cursor-theme"].strip("'")
                self.assertTrue((Path(temp) / "icons" / cursor / "cursors/left_ptr").is_file())

    def test_unsplash_credits(self):
        credits = installer.read_json(ROOT / "assets/unsplash.json")
        paths = {installer.Theme(k).wallpaper_source(w).relative_to(ROOT).as_posix()
                 for k in installer.THEMES for w in installer.Theme(k).wallpapers}
        originals = installer.read_json(ROOT / "assets/original-wallpapers.json")
        photo_paths = {photo["file"] for photo in credits.values()}
        original_paths = {art["file"] for art in originals.values()}
        self.assertEqual(paths, photo_paths | original_paths)
        self.assertFalse(photo_paths & original_paths)
        self.assertEqual(len({photo["photo"] for photo in credits.values()}), len(photo_paths))
        for art in originals.values():
            self.assertTrue((ROOT / art["source"]).is_file())
            self.assertTrue(art["creator"])
            self.assertEqual(art["license"], "MIT")
        for photo in credits.values():
            self.assertTrue(photo["source"].startswith("https://unsplash.com/photos/"))
            self.assertTrue(photo["source"].endswith(photo["photo"]))
            self.assertTrue(photo["photographer"])

    def test_stack_protocol_wallpaper_and_palette(self):
        theme = installer.Theme("stack")
        self.assertEqual(theme.label, "Stack Protocol")
        self.assertEqual(theme.bg, "#101925")
        self.assertEqual(theme.accent, "#66e3f2")
        self.assertEqual(theme.highlight, "#ffbd7a")
        self.assertEqual(installer.ICON_SOURCES[theme.name], "abyss")
        source = theme.assets / "wallpaper.svg"
        self.assertIn("STACK PROTOCOL", source.read_text())
        self.assertEqual(theme.wallpaper_source("default").read_bytes()[:3], b"\xff\xd8\xff")
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Optional Pillow dependency missing")
        with Image.open(theme.wallpaper_source("default")) as image:
            self.assertEqual(image.size, (3840, 2160))
            image.verify()

    def test_wallpaper_only(self):
        with tempfile.TemporaryDirectory() as temp, \
                patch.object(installer, "DATA", Path(temp)), \
                patch.object(installer, "snapshot_dconf"), \
                patch.object(installer.os, "geteuid", return_value=1000), \
                patch.object(installer, "run") as run, patch("builtins.print"):
            run.return_value.stdout = "true"
            for key in installer.THEMES:
                theme = installer.Theme(key)
                for name in theme.wallpapers:
                    argv = ["neon", "wallpaper", key, "--wallpaper", name]
                    with patch.object(installer, "BACKUP", Path(temp) / key / name), \
                            patch.object(installer.sys, "argv", argv):
                        self.assertEqual(cli.main(), 0)
                    self.assertEqual(run.call_count, 4)
                    for setting in ("picture-uri", "picture-uri-dark"):
                        run.assert_any_call("gsettings", "set", "org.gnome.desktop.background",
                                            setting, run.call_args.args[-1])
                    run.reset_mock()
            images = list((Path(temp) / "neon-haze-2049").glob("*.jpg"))
            self.assertEqual(len(images), sum(len(installer.Theme(k).wallpapers) for k in installer.THEMES))
            jpg = Path(temp) / "neon-haze-2049/cyberpunk.jpg"
            self.assertEqual(jpg.read_bytes(), (ROOT / "assets/cyberpunk.jpg").read_bytes())
            self.assertEqual(jpg.read_bytes()[:3], b"\xff\xd8\xff")
            self.assertEqual((Path(temp) / "neon-haze-2049/neon-haze-noir-original.jpg").read_bytes(),
                             (ROOT / "assets/wallpaper.jpg").read_bytes())
            for image in images:
                with image.open("rb") as stream:
                    self.assertEqual(stream.read(3), b"\xff\xd8\xff")
