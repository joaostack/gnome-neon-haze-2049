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
