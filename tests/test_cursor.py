import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import cursor, install as app


class CursorTests(unittest.TestCase):
    def test_apply_switch_cleanup_preserves_user_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            data = home / "data"
            state = home / "state"
            with patch.multiple(app, HOME=home, DATA=data, STATE=state,
                                CONF=home / "config", BACKUP=state / "backup"), \
                    patch.object(cursor.shutil, "which", return_value="/usr/bin/flatpak"):
                override = cursor.targets(app)["flatpak"][0]
                override.parent.mkdir(parents=True)
                override.write_text("[Context]\nfilesystems=downloads;\n[Environment]\nXCURSOR_THEME=Personal\nXCURSOR_PATH=/custom/icons\nOTHER=keep\n")
                default = cursor.targets(app)["native"][0]
                default.parent.mkdir(parents=True)
                default.write_text("[Icon Theme]\nInherits=Adwaita\n# keep\n")
                for theme in ("classic", "matrix"):
                    interface = app.read_json(app.Theme(theme).config / "appearance.json")["org.gnome.desktop.interface"]
                    name = interface["cursor-theme"].strip("'")
                    ptr = data / "icons" / name / "cursors/left_ptr"
                    ptr.parent.mkdir(parents=True)
                    ptr.touch()
                    cursor.apply(app, interface)
                    self.assertEqual(cursor.values(default.read_text(), "Icon Theme")["Inherits"], name)
                    env = cursor.values(override.read_text(), "Environment")
                    self.assertEqual(env["XCURSOR_THEME"], name)
                    self.assertEqual(env["XCURSOR_PATH"], cursor.FLATPAK_PATH + ":/custom/icons")
                    self.assertEqual(env["OTHER"], "keep")
                self.assertIn("filesystems=downloads;", override.read_text())
                cursor.clean(app)
                self.assertEqual(cursor.values(default.read_text(), "Icon Theme")["Inherits"], "Adwaita")
                self.assertEqual(cursor.values(override.read_text(), "Environment"),
                                 {"XCURSOR_THEME": "Personal", "XCURSOR_PATH": "/custom/icons", "OTHER": "keep"})
                self.assertIn("# keep", default.read_text())
                self.assertFalse(cursor.journal(app).exists())

    def test_keep_explicit_changes_and_section_boundaries(self):
        initial = "[Context]\nfilesystems=downloads;\n[Environment]\nXCURSOR_SIZE=24\nOTHER=1\n[Session Bus Policy]\nname=talk\n"
        changed = cursor.edit(initial, "Environment", {"XCURSOR_SIZE": None, "XCURSOR_THEME": "Test"})
        self.assertNotIn("XCURSOR_SIZE", changed)
        self.assertEqual(cursor.values(changed, "Environment"), {"XCURSOR_THEME": "Test", "OTHER": "1"})
        self.assertIn("[Session Bus Policy]\nname=talk", changed)

    def test_native_only_and_no_extra_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            with patch.multiple(app, HOME=home, DATA=home / "data", STATE=home / "state",
                                CONF=home / "config", BACKUP=home / "backup"), \
                    patch.object(cursor.shutil, "which", return_value=None):
                interface = app.read_json(app.Theme("classic").config / "appearance.json")["org.gnome.desktop.interface"]
                ptr = app.DATA / "icons/NeonHaze-2049-Cursor/cursors/left_ptr"
                ptr.parent.mkdir(parents=True)
                ptr.touch()
                cursor.apply(app, interface)
                self.assertFalse(cursor.targets(app)["flatpak"][0].exists())
                self.assertIn("Inherits=NeonHaze-2049-Cursor", cursor.targets(app)["native"][0].read_text())
                cursor.clean(app)
                self.assertFalse(cursor.targets(app)["native"][0].exists())
