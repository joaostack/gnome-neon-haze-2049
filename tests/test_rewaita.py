import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_install import installer


class RewaitaTests(unittest.TestCase):
    def test_modern_rewaita_fresh_install_switch_and_cleanup(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            conf = home / "config"
            data = home / ".var/app" / installer.APP / "data"
            for version in ("3", "4"):
                folder = conf / f"gtk-{version}.0"
                folder.mkdir(parents=True)
                (folder / "gtk.css").write_text('@import url("gtk-persistant.css");\n.mine {}\n')
                (folder / "gtk-persistant.css").write_text("/* personal */")
                (folder / "rewaita.css").touch()

            def run(*args, **kwargs):
                self.assertNotEqual(args[:2], ("flatpak", "run"))
                version = installer.APP + "\t1.1.9\n" if args[-1] == "--columns=application,version" else ""
                return subprocess.CompletedProcess(args, 0, version)

            with (patch.multiple(installer, HOME=home, CONF=conf, DATA=home / "data",
                                 BACKUP=home / "backup", run=run),
                  patch.object(installer, "settings", return_value=set()),
                  patch.object(installer.gtk_compat, "native_modern", return_value=True)):
                installer.install_rewaita(installer.Theme("classic"))
                prefs = data / "prefs.json"
                self.assertEqual(installer.read_json(prefs)["dark_theme"], "Neon Haze Noir.css")
                installer.write(prefs, '{"dark_theme":"default","custom":123}')
                installer.apply_rewaita(installer.Theme("violet"))
                current = installer.read_json(prefs)
                self.assertEqual(current["dark_theme"], "Violet Orbit.css")
                self.assertFalse(current["sharp_corners"])
                self.assertFalse(current["modify_gnome_shell"])
                self.assertFalse(current["firefox_theme"])
                self.assertEqual(current["custom"], 123)
                self.assertNotIn("dark-theme", current)
                self.assertTrue((data / "themes/dark/Violet Orbit.css").is_file())
                self.assertFalse((data / "dark").exists())
                for version in ("3", "4"):
                    folder = conf / f"gtk-{version}.0"
                    css = (folder / "gtk.css").read_text()
                    self.assertNotIn(installer.gtk_compat.IMPORT, css)
                    self.assertEqual(css.count('url("rewaita.css")'), 1)
                    self.assertIn('.mine {}', css)
                    self.assertIn('url("gtk-persistant.css")', css)
                    self.assertEqual((folder / "gtk-persistant.css").read_text(), "/* personal */")
                    palette = (folder / "rewaita.css").read_text()
                    self.assertIn("@define-color accent_bg_color #ba98ff;", palette)
                    self.assertEqual(":root" in palette, version == "4")
                    self.assertIn("0 0 0 2px @accent_bg_color", palette)
                    self.assertTrue(current["window_borders"])
                installer.clean_gtk()
                self.assertEqual(installer.read_json(prefs)["dark_theme"], "default")
                self.assertFalse((data / "themes/dark/Violet Orbit.css").exists())
                self.assertEqual((conf / "gtk-4.0/gtk.css").read_text(),
                                 '@import url("gtk-persistant.css");\n.mine {}\n')

    def test_rewaita_layout_version_boundary(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(installer, "run") as run:
            for version, modern in [("1.1.8c", False), ("1.1.9", True), ("1.1.10", True)]:
                run.return_value.stdout = installer.APP + "\t" + version + "\n"
                self.assertEqual(installer.modern_rewaita(Path(temp), {}), modern)
            run.return_value.stdout = ""
            self.assertTrue(installer.modern_rewaita(Path(temp), {"dark_theme": "default"}))

    def test_accent_slots(self):
        # Rewaita's GNOME accent map in utils.get_accent_color.
        slots = {"orange": "orange-1", "green": "green-1", "purple": "purple-2",
                 "blue": "blue-1", "pink": "purple-1", "teal": "blue-2", "red": "red-1"}
        for key in installer.THEMES:
            with self.subTest(theme=key):
                t = installer.Theme(key)
                prefs = installer.read_json(t.assets / "rewaita/prefs.json")
                slot = slots[prefs["accent"].strip("'")]
                css = (t.assets / "rewaita" / prefs["dark-theme"]).read_text()
                values = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-f]+);", css))
                self.assertEqual(values[slot], t.accent)

    def test_violet_from_orange_and_light_mode(self):
        theme = installer.Theme("violet")
        active = {"accent-color": "'orange'", "color-scheme": "'default'"}
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            conf = home / ".config"
            override = home / "data/flatpak/overrides/global"
            override.parent.mkdir(parents=True)
            override.write_text("[Context]\nfilesystems=downloads;xdg-config/gtk-4.0/gtk.css:ro;\n")

            def run(*args, **kwargs):
                if args[:2] == ("gsettings", "list-keys"):
                    return subprocess.CompletedProcess(args, 0, stdout="accent-color\ncolor-scheme")
                if args[:2] == ("gsettings", "writable"):
                    return subprocess.CompletedProcess(args, 0, stdout="true")
                if args[:2] == ("gsettings", "set"):
                    active[args[3]] = args[4]
                if args[:2] == ("flatpak", "run"):
                    self.assertEqual(active, {"accent-color": "'purple'", "color-scheme": "'prefer-dark'"})
                    self.assertEqual(args[-1], "--theme=violet-orbit")
                    (conf / "gtk-3.0/rewaita.css").write_text("@define-color accent-bg-color #ba98ff;")
                    (conf / "gtk-4.0/rewaita.css").write_text("@define-color accent_bg_color #BA98FF;")
                return subprocess.CompletedProcess(args, 0, stdout="")

            with patch.multiple(installer, HOME=home, CONF=conf, DATA=home / "data",
                                BACKUP=home / "backup", run=run), \
                    patch.object(installer.shutil, "which", return_value="flatpak"):
                installer.install_rewaita(theme)
                self.assertTrue((home / "backup/dconf/org_gnome_desktop_interface.ini").is_file())
                self.assertEqual(override.read_text(), "[Context]\nfilesystems=downloads;\n")
                self.assertTrue((home / "backup/files/data/flatpak/overrides/global").is_file())

    def test_stale_accent_even_when_toggle_matches(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(installer, "CONF", Path(temp)):
            for version, name in (("3", "accent-bg-color"), ("4", "accent_bg_color")):
                path = Path(temp) / f"gtk-{version}.0/rewaita.css"
                path.parent.mkdir()
                path.write_text(":root { --active-toggle-bg-color: #ba98ff; }\n"
                                f"@define-color {name} #ffaa66;")
                with self.assertRaisesRegex(RuntimeError, f"gtk-{version}.0.*#ba98ff.*#ffaa66"):
                    installer.validate_rewaita(installer.Theme("violet"))
                path.write_text(f"@define-color {name} #ba98ff;")

    def test_preset_on_older_gnome(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            theme = installer.Theme("violet")
            with patch.multiple(installer, HOME=home, CONF=home / "config", DATA=home / "data",
                                BACKUP=home / "backup"), patch.object(installer, "has_accent", return_value=False), \
                    patch.object(installer, "validate_rewaita"), patch.object(installer, "snapshot_dconf"), \
                    patch.object(installer, "settings", return_value=set()) as settings, patch.object(installer, "run") as run:
                run.return_value = subprocess.CompletedProcess([], 0, "")
                installer.install_rewaita(theme)
                settings.assert_called_once_with("org.gnome.desktop.interface", {"color-scheme": "'prefer-dark'"})
                command = next(c.args for c in run.call_args_list if c.args[:2] == ("flatpak", "run"))
                self.assertIn("--env=XDG_CURRENT_DESKTOP=Generic", command)
                prefs = installer.read_json(home / ".var/app" / installer.APP / "data/prefs.json")
                self.assertEqual(prefs["accent"], "'purple'")
