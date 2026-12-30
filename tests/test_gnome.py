import io
import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from test_install import installer as app


class GnomeTests(unittest.TestCase):
    def test_window_buttons_respect_layout_and_restore(self):
        from scripts import snapshots
        for before, after in [("appmenu:close", "appmenu:minimize,maximize,close"),
                              ("close:appmenu", "close,maximize,minimize:appmenu"),
                              (":minimize,close", ":minimize,maximize,close"),
                              ("minimize:maximize,close", "minimize:maximize,close")]:
            with (self.subTest(layout=before), tempfile.TemporaryDirectory() as temp,
                  patch.multiple(app, HOME=Path(temp), STATE=Path(temp) / "state",
                                 BACKUP=Path(temp) / "backup"),
                  patch.object(app, "run") as run, patch.object(app, "settings", return_value=set()) as settings):
                run.return_value = subprocess.CompletedProcess([], 0, repr(before))
                app.apply_window_buttons()
                if before == after:
                    settings.assert_not_called()
                    continue
                settings.assert_called_once_with("org.gnome.desktop.wm.preferences",
                                                 {"button-layout": repr(after)})
                self.assertTrue((app.BACKUP / "dconf/org_gnome_desktop_wm_preferences.ini").is_file())
                self.assertEqual(dict(snapshots.scopes())[app.WM_PREFS], {("/", "button-layout")})
                run.return_value.stdout = repr(after)
                app.apply_window_buttons()
                self.assertEqual(settings.call_count, 1)
                with patch.object(app, "enabled_extensions", return_value=[]):
                    app.reset_desktop()
                run.assert_any_call("dconf", "write", app.WM_PREFS + "button-layout", repr(before))

    def test_locked_window_layout_reports_partial_result(self):
        with (tempfile.TemporaryDirectory() as temp, patch.object(app, "STATE", Path(temp)),
              patch.object(app, "run") as run, patch("sys.stderr", new=io.StringIO()),
              app.theme_operation(no_backup=True) as skipped):
            run.side_effect = [subprocess.CompletedProcess([], 0, s)
                               for s in ("'appmenu:close'", "", "false")]
            app.apply_window_buttons()
            self.assertEqual(skipped, {"org.gnome.desktop.wm.preferences button-layout"})
            self.assertFalse((app.STATE / "neon-haze-2049/window-buttons.json").exists())

    def test_first_snapshot_survives_repeated_loads(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(app, "BACKUP", Path(temp)), \
                patch.object(app, "run") as run:
            run.return_value.stdout = "original"
            app.load_dconf("/org/example/", "first")
            run.return_value.stdout = "changed"
            app.load_dconf("/org/example/", "second")
            self.assertEqual((Path(temp) / "dconf/org_example.ini").read_text(), "original")
            self.assertEqual([c.args[1] for c in run.call_args_list], ["dump", "load", "load"])

    def test_empty_extension_list(self):
        with patch.object(app, "run") as run:
            run.return_value.stdout = "@as []\n"
            self.assertEqual(app.enabled_extensions(), [])

    def test_invalid_download_response(self):
        with patch.object(app.urllib.request, "urlopen", return_value=io.BytesIO(b'null')):
            with self.assertRaises(RuntimeError):
                app.extension_info("demo@example.org", "51")

    def test_archive_validation_before_install(self):
        uuid = "demo@example.org"
        for versions, script, valid in [(["50", "51"], True, True), (["50"], True, False),
                                        ("51", True, False), (["51"], False, False)]:
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                archive.writestr("metadata.json", json.dumps({"uuid": uuid, "shell-version": versions}))
                if script:
                    archive.writestr("extension.js", "")
            data.seek(0)
            with self.subTest(versions=versions, script=script), tempfile.TemporaryDirectory() as temp, \
                    patch.object(app, "STATE", Path(temp)), patch.object(app, "run") as run, \
                    patch.object(app, "extension_info", return_value={"download_url": "/download-extension/demo"}), \
                    patch.object(app.urllib.request, "urlopen", return_value=data):
                if valid:
                    app.install_extension(uuid, "51")
                    run.assert_called_once()
                    self.assertEqual(run.call_args.args[:2], ("gnome-extensions", "install"))
                else:
                    with self.assertRaises(RuntimeError):
                        app.install_extension(uuid, "51")
                    run.assert_not_called()
                marker = Path(temp) / "neon-haze-2049/installed-extensions" / uuid
                self.assertEqual(marker.exists(), valid)

    def test_ptyxis_filters_unknown_keys(self):
        schema = "org.gnome.Ptyxis"
        outputs = [schema, "font-name\ndefault-profile-uuid", "'demo'", "palette"]
        with patch.object(app, "run", side_effect=[subprocess.CompletedProcess([], 0, s) for s in outputs]), \
                patch.object(app, "settings") as settings:
            app.configure_ptyxis({schema: {"font-name": "font", "extra": "x"},
                                  "ptyxis-profile": {"palette": "dark", "extra": "x"}})
            self.assertEqual([c.args for c in settings.call_args_list], [
                (schema, {"font-name": "font"}),
                ("org.gnome.Ptyxis.Profile:/org/gnome/Ptyxis/Profiles/demo/", {"palette": "dark"}),
            ])

    def test_locked_icon_theme_does_not_block_cursor(self):
        schema = "org.gnome.desktop.interface"
        answers = [subprocess.CompletedProcess([], 0, s) for s in ("false\n", "true\n", "")]
        with patch.object(app, "run", side_effect=answers) as run, patch("sys.stderr", new=io.StringIO()) as log:
            skipped = app.settings(schema, {"icon-theme": "'Papirus'", "cursor-size": "24"})
        self.assertEqual(skipped, {"icon-theme"})
        self.assertIn("icon-theme (not writable)", log.getvalue())
        self.assertEqual([c.args for c in run.call_args_list], [
            ("gsettings", "writable", schema, "icon-theme"),
            ("gsettings", "writable", schema, "cursor-size"),
            ("gsettings", "set", schema, "cursor-size", "24"),
        ])

    def test_write_failure_after_probe_does_not_skip_next_key(self):
        ok = subprocess.CompletedProcess([], 0, "true")
        failure = subprocess.CalledProcessError(1, ["gsettings", "set"], stderr="Key changed")
        with patch.object(app, "run", side_effect=[ok, failure, ok, ok]) as run, patch("sys.stderr", new=io.StringIO()) as log:
            self.assertEqual(app.settings("schema", {"first": "1", "second": "2"}), {"first"})
        self.assertIn("Key changed", log.getvalue())
        self.assertEqual(run.call_args.args, ("gsettings", "set", "schema", "second", "2"))

    def test_partial_switch_continues_and_next_switch_starts_clean(self):
        from scripts import cli, quick
        backup = app.BACKUP
        output = io.StringIO()
        argv = ["apply", "classic", "--only", "desktop", "panel", "--no-backup"]
        with (patch.object(app.os, "geteuid", return_value=1000),
              patch.object(app, "check_desktop"), patch.object(app, "papirus_available", return_value=True),
              patch.object(quick, "desktop", side_effect=lambda *_: app.settings("schema", {"icon-theme": "'A'"})),
              patch.object(quick, "panel") as panel, patch.object(app, "run") as run,
              patch("sys.stdout", output), patch("sys.stderr", output)):
            run.return_value.stdout = "false"
            self.assertEqual(cli.main(argv), 3)
            panel.assert_called_once()
            self.assertIn("partially applied", output.getvalue())
            self.assertNotIn("Theme applied.", output.getvalue())
            self.assertEqual(app.BACKUP, backup)
            run.return_value.stdout = "true"
            self.assertEqual(cli.main(argv), 0)
            self.assertIn("Theme applied.", output.getvalue())

    def test_failed_color_probe_leaves_rewaita_files_alone(self):
        error = subprocess.CalledProcessError(1, ["gsettings", "writable"], stderr="Missing key")
        with (patch.object(app, "BACKUP", None), patch.object(app, "has_accent", return_value=False),
              patch.object(app, "run", side_effect=error) as run, patch.object(app, "put") as put,
              patch.object(app, "write") as write,
              patch.object(app.gtk_compat, "apply_flatpaks") as flatpaks,
              patch.object(app, "edit_theme_file"), patch("sys.stderr", new=io.StringIO()) as log):
            app.apply_rewaita(app.Theme("classic"))
        flatpaks.assert_called_once()
        self.assertIn("Missing key", log.getvalue())
        run.assert_called_once()
        put.assert_not_called()
        write.assert_not_called()
