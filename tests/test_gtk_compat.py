import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import gtk_compat as gtk
from scripts import install as app


class GtkCompatibilityTests(unittest.TestCase):
    def test_all_palettes(self):
        for name in app.THEMES:
            theme = app.Theme(name)
            legacy = gtk.stylesheet(theme)
            modern = gtk.stylesheet(theme, modern=True, gtk4=True)
            self.assertIn(f"@define-color theme_selected_bg_color {theme.accent};", legacy)
            self.assertNotIn(":root", legacy)
            self.assertIn(f"--accent-bg-color: {theme.accent};", modern)
            self.assertIn(f'bg[SELECTED] = "{theme.accent}"', gtk.gtk2_stylesheet(theme))
            for css in (legacy, modern, gtk.stylesheet(theme, gtk4=True)):
                self.assertIn("0 0 0 2px @accent_bg_color", css)
                self.assertIn(":not(.maximized):not(.fullscreen):not(.tiled)", css)
                self.assertNotIn("border-radius:", css)
            self.assertIn(" decoration {", legacy)
            self.assertNotIn(" decoration {", modern)

    def test_flatpak_private_config_switch_cleanup(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            conf = home / "config"
            sober = home / ".var/app/org.vinegarhq.Sober/config/gtk-4.0"
            sober.mkdir(parents=True)
            (sober / "gtk.css").write_text("/* personal */\nbutton { margin: 2px; }\n")
            (home / ".gtkrc-2.0").write_text("# my gtk2 settings\n")
            result = subprocess.CompletedProcess([], 0, "org.vinegarhq.Sober\torg.gnome.Platform/x86_64/51\n")
            with patch.multiple(app, HOME=home, CONF=conf, DATA=home / "data",
                                STATE=home / "state", BACKUP=home / "backup"), \
                    patch.object(app.shutil, "which", return_value="flatpak"), \
                    patch.object(app, "run", return_value=result), \
                    patch.object(gtk, "native_modern", return_value=True), \
                    patch.object(gtk, "runtime_modern", return_value=True):
                gtk.apply(app, app.Theme("classic"))
                gtk.apply(app, app.Theme("stack"))
                css = (sober / "gtk.css").read_text()
                self.assertEqual(css.count(gtk.IMPORT), 1)
                self.assertIn("/* personal */", css)
                self.assertIn("--accent-bg-color: #66e3f2;", (sober / gtk.CSS_NAME).read_text())
                self.assertNotIn(":root", (sober.parent / "gtk-3.0" / gtk.CSS_NAME).read_text())
                self.assertIn(sober / "gtk.css", list(gtk.files(app)))
                self.assertIn("# my gtk2 settings", (home / ".gtkrc-2.0").read_text())
                self.assertFalse(any("override" in call.args for call in app.run.call_args_list))
                gtk.clean(app)
                self.assertEqual((sober / "gtk.css").read_text(), "/* personal */\nbutton { margin: 2px; }\n")
                self.assertFalse((sober / gtk.CSS_NAME).exists())
                self.assertEqual((home / ".gtkrc-2.0").read_text(), "# my gtk2 settings\n")

    def test_rewaita_and_other_flatpaks_when_gnome_colors_locked(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            conf = home / "config"
            rewaita = home / ".var/app" / app.APP / "config/gtk-4.0"
            other = home / ".var/app/org.vinegarhq.Sober/config/gtk-4.0"
            rewaita.mkdir(parents=True)
            (rewaita / "gtk.css").write_text("/* personal Rewaita CSS */\n")
            result = subprocess.CompletedProcess([], 0,
                f"{app.APP}\torg.gnome.Platform/x86_64/51\n"
                "org.vinegarhq.Sober\torg.gnome.Platform/x86_64/51\n")
            with (patch.multiple(app, HOME=home, CONF=conf, DATA=home / "data",
                                 STATE=home / "state", BACKUP=home / "backup"),
                  patch.object(app.shutil, "which", return_value="flatpak"),
                  patch.object(app, "run", return_value=result),
                  patch.object(app, "snapshot_dconf"),
                  patch.object(app, "has_accent", return_value=True),
                  patch.object(app, "settings", return_value={"accent-color"}),
                  patch.object(gtk, "runtime_modern", return_value=True)):
                app.apply_rewaita(app.Theme("classic"))
                app.apply_rewaita(app.Theme("violet"))
                for folder in (rewaita, other):
                    self.assertIn("--accent-bg-color: #ba98ff;", (folder / gtk.CSS_NAME).read_text())
                    self.assertEqual((folder / "gtk.css").read_text().count(gtk.IMPORT), 1)
                    self.assertIn("@define-color accent_bg_color #ba98ff;",
                                  (folder.parent / "gtk-3.0" / gtk.CSS_NAME).read_text())
                self.assertIn("/* personal Rewaita CSS */", (rewaita / "gtk.css").read_text())
                self.assertFalse((conf / "gtk-4.0/rewaita.css").exists())
                self.assertFalse(any("override" in call.args for call in app.run.call_args_list))
                gtk.clean(app)
                self.assertEqual((rewaita / "gtk.css").read_text(), "/* personal Rewaita CSS */\n")
                self.assertFalse((rewaita / gtk.CSS_NAME).exists())

    def test_legacy_runtime_and_redirects(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            cfg = home / "config"
            runtime = home / "runtime/files/lib/x86_64-linux-gnu"
            runtime.mkdir(parents=True)
            (runtime / "libgtk-4.so.1.1400.5").touch()
            with patch.multiple(app, HOME=home, CONF=cfg, DATA=home / "data", BACKUP=None), \
                    patch.object(app, "run", return_value=subprocess.CompletedProcess([], 0, str(home / "runtime"))):
                self.assertFalse(gtk.runtime_modern(app, "org.gnome.Platform/x86_64/46"))
                (runtime / "libgtk-4.so.1.1600.1").touch()
                self.assertTrue(gtk.runtime_modern(app, "org.gnome.Platform/x86_64/47"))
                personal = home / "personal.css"
                personal.write_text("keep")
                folder = cfg / "gtk-3.0"
                folder.mkdir(parents=True)
                (folder / gtk.CSS_NAME).symlink_to(personal)
                with self.assertRaises(ValueError):
                    gtk.css_folder(app, folder, gtk.stylesheet(app.Theme("classic")))
                self.assertEqual(personal.read_text(), "keep")

    def test_old_host_gtk4(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            with patch.multiple(app, HOME=home, CONF=home / "config", DATA=home / "data", BACKUP=None), \
                    patch.object(gtk, "native_modern", return_value=False), \
                    patch.object(app.shutil, "which", return_value=None):
                gtk.apply(app, app.Theme("violet"))
                css = (app.CONF / "gtk-4.0/rewaita.css").read_text()
                self.assertIn("@define-color accent_bg_color #ba98ff;", css)
                self.assertNotIn(":root", css)
