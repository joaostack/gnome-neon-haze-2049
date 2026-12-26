import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_install import ROOT, installer as app


class CleanupTests(unittest.TestCase):
    def test_menu_and_cancel(self):
        with patch.object(app.sys.stdin, "isatty", return_value=True), \
                patch.object(app.os, "geteuid", return_value=1000), \
                patch("builtins.input", side_effect=["0", ""]), patch("builtins.print"), \
                patch.object(app, "BACKUP") as backup, patch.object(app, "run") as run:
            self.assertEqual(app.choose_theme(None), "uninstall")
            app.uninstall(False)
            backup.mkdir.assert_not_called()
            run.assert_not_called()

    def test_cli_guardrails(self):
        for options, ok in [(("--dry-run",), True), ((), False),
                            (("--icons-only",), False), (("--theme", "matrix"), False)]:
            result = subprocess.run(["bash", str(ROOT / "install.sh"), "--uninstall", *options],
                                    input="LIMPAR\n", capture_output=True, text=True)
            self.assertEqual(result.returncode == 0, ok)
            if ok:
                self.assertIn("No changes made", result.stdout)

    def test_jsonc_preservation(self):
        changes = {"workbench.colorTheme": {"Matrix Black"}, "editor.fontFamily": {"test"}}
        text = '{"workbench.colorTheme":"Matrix Black", "other":1, "editor.fontFamily":"test"}'
        self.assertEqual(json.loads(app.patch_jsonc(text, changes, remove_matching=True)), {"other": 1})
        other = '{"workbench.colorTheme":"My Theme", // mine\n "inner":{"editor.fontFamily":"test"}}'
        self.assertEqual(app.patch_jsonc(other, changes, remove_matching=True), other)

    def test_flatpak_preserves_user_access(self):
        text = "[Context]\nfilesystems=downloads;xdg-config/gtk-4.0/gtk.css:ro;\n[Environment]\nTEST=1\n"
        self.assertEqual(app.clean_overrides(text, "global"), text.replace("xdg-config/gtk-4.0/gtk.css:ro;", ""))

    def test_scoped_removal_and_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            data, state, conf = home / "data", home / "state", home / "config"
            backup = state / "backup"
            with patch.multiple(app, HOME=home, DATA=data, STATE=state, CONF=conf, BACKUP=backup), \
                    patch.object(app.shutil, "which", return_value=None):
                entries = app.read_json(app.CONFIG / "extensions.json")
                managed, old = [e["uuid"] for e in entries if not e["system"]][:2]
                extensions = data / "gnome-shell/extensions"
                for uuid in (managed, old):
                    (extensions / uuid).mkdir(parents=True)
                record = state / "neon-haze-2049/installed-extensions" / managed
                record.parent.mkdir(parents=True)
                record.touch()
                panel = data / "themes" / app.panel_theme_name(app.Theme("classic"))
                panel.mkdir(parents=True)
                (panel / app.PANEL_MARKER).touch()
                personal_theme = data / "themes" / "Personal"
                personal_theme.mkdir()
                folder = data / "neon-haze-2049"
                folder.mkdir()
                (folder / "matrix.png").write_bytes(b"backup me")
                (folder / "personal.png").touch()
                (folder / "wallpaper.png").symlink_to(folder / "personal.png")
                gtk = conf / "gtk-4.0"
                gtk.mkdir(parents=True)
                (gtk / "gtk.css").write_text('@import url("rewaita.css");\n.mine {}')
                (gtk / "rewaita.css").write_text("#0b0e0c #50fa90")
                icons = data / "icons"
                for name in ("Hatter", "Hatter-Purple", "Hatter-Green", "candy-icons"):
                    (icons / name).mkdir(parents=True)
                (icons / "Hatter-Purple" / app.ICON_MARKER).touch()
                variant = icons / "Papirus-Dark-NeonHaze-Violet"
                variant.mkdir()
                (variant / app.ICON_MARKER).touch()
                (icons / "Papirus-Dark").mkdir()
                app.clean_gtk()
                app.clean_assets()
                self.assertFalse(panel.exists())
                self.assertTrue(personal_theme.is_dir())
                self.assertFalse(variant.exists())
                self.assertTrue((icons / "Papirus-Dark").exists())
                self.assertFalse((icons / "Hatter-Purple").exists())
                for name in ("Hatter", "Hatter-Green", "candy-icons"):
                    self.assertTrue((icons / name).exists())
                self.assertFalse((extensions / managed).exists())
                self.assertTrue((extensions / old).exists())
                self.assertTrue((folder / "personal.png").exists())
                self.assertTrue((folder / "wallpaper.png").is_symlink())
                self.assertEqual((gtk / "gtk.css").read_text(), ".mine {}")
                self.assertTrue((backup / "files/config/gtk-4.0/gtk.css").exists())
                self.assertEqual((backup / "removed/data/neon-haze-2049/matrix.png").read_bytes(), b"backup me")
