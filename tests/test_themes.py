import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from test_install import ROOT, installer


class ThemeTests(unittest.TestCase):
    def test_menu(self):
        with patch.object(installer.sys.stdin, "isatty", return_value=True), \
                patch("builtins.input", side_effect=["", "1", "bad", "2", EOFError]), \
                patch("builtins.print"):
            self.assertEqual(installer.choose_theme(None), "classic")
            self.assertEqual(installer.choose_theme(None), "classic")
            self.assertEqual(installer.choose_theme(None), "matrix")
            with self.assertRaises(SystemExit):
                installer.choose_theme(None)

    def test_unattended(self):
        with patch.object(installer.sys.stdin, "isatty", return_value=False):
            self.assertEqual(installer.choose_theme(None), "classic")
            self.assertEqual(installer.choose_theme("matrix"), "matrix")

    def test_cli(self):
        for key, label in (("classic", "Neon Haze Noir"), ("matrix", "Matrix Black")):
            out = subprocess.check_output(["bash", str(ROOT / "install.sh"), "--theme",
                                           key, "--dry-run", "--skip-browsers"], text=True)
            self.assertIn(label, out)
            self.assertIn("No changes made", out)
            self.assertNotIn("browsers", out)

    def test_theme_files(self):
        for key in ("classic", "matrix"):
            t = installer.Theme(key)
            read = installer.read_json
            profile = read(t.config / "appearance.json")
            self.assertEqual(profile["ptyxis-profile"]["palette"], repr(t.palette))
            self.assertTrue((t.assets / f"ptyxis/{t.palette}.palette").is_file())
            self.assertTrue((t.assets / "wallpaper.png").is_file())
            prefs = read(t.assets / "rewaita/prefs.json")
            self.assertEqual(prefs["dark-theme"], t.label + ".css")
            self.assertEqual(prefs["accent"], profile["org.gnome.desktop.interface"]["accent-color"])
            self.assertIn(t.accent, (t.assets / "rewaita" / prefs["dark-theme"]).read_text().lower())
            self.assertIn("dash-max-icon-size=48", (t.config / "extensions/dash-to-dock.ini").read_text())
            self.assertIn(t.accent, (t.assets / "browsers/firefox/neon-haze.css").read_text())
            self.assertEqual(read(t.assets / "browsers/chromium/manifest.json")["name"], t.label)
            self.assertIn("accent-color=" + prefs["accent"], (t.config / "gdm/90-neon-haze").read_text())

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
                patch.object(installer.shutil, "which", return_value="code"), \
                patch.object(installer, "run", side_effect=check_archive):
            for key in ("matrix", "classic"):
                t = installer.Theme(key)
                installer.configure_vscode(t)
                settings = installer.read_json(Path(temp) / "Code/User/settings.json")
                self.assertEqual(settings["workbench.colorTheme"], t.label)

    def test_matrix_icons_only(self):
        with tempfile.TemporaryDirectory() as temp, \
                patch.object(installer, "DATA", Path(temp)), \
                patch.object(installer, "BACKUP", Path(temp) / "backup"), \
                patch.object(installer, "snapshot_dconf"), \
                patch.object(installer, "settings") as settings, \
                patch.object(installer.os, "geteuid", return_value=1000), \
                patch.object(installer.sys, "argv", ["install.py", "--theme", "matrix", "--icons-only"]):
            installer.main()
            settings.assert_called_once_with("org.gnome.desktop.interface", {
                "icon-theme": "'Tela-green-dark'",
                "cursor-theme": "'Matrix-Black-Cursor'",
                "cursor-size": "24",
            })
            icons = Path(temp) / "icons"
            self.assertEqual({p.name for p in icons.iterdir()},
                             {"Tela-green", "Tela-green-dark", "Matrix-Black-Cursor"})
            for name in ("org.gnome.Ptyxis", "org.gnome.Nautilus", "firefox", "code"):
                self.assertTrue((icons / f"Tela-green-dark/scalable/apps/{name}.svg").is_file())
            for name in ("default", "left_ptr", "text", "pointer", "wait", "nwse-resize"):
                data = (icons / "Matrix-Black-Cursor/cursors" / name).read_bytes()
                self.assertEqual(data[:4], b"Xcur")
                self.assertIn(bytes.fromhex("90fa50ff"), data)
