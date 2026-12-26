import importlib.util
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("installer", ROOT/"scripts/install.py")
installer=importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)

class TestInstaller(unittest.TestCase):
    def test_dry_run(self):
        result=subprocess.check_output(["bash",str(ROOT/"install.sh"),"--dry-run","--gdm"],text=True)
        self.assertIn("No changes made",result)

    def test_rounding(self):
        prefs=json.loads((ROOT/"assets/rewaita/prefs.json").read_text())
        self.assertFalse(prefs["sharp"])
        self.assertFalse(prefs["modify-gnome-shell"])
        self.assertFalse(prefs["firefox-theme"])

    def test_dock_48(self):
        self.assertIn("dash-max-icon-size=48",(ROOT/"config/extensions/dash-to-dock.ini").read_text())

    def test_extension_inventory(self):
        extensions=json.loads((ROOT/"config/extensions.json").read_text())
        self.assertEqual(len(extensions),14)
        ids={x["uuid"] for x in extensions}
        self.assertIn("monitor@astraext.github.io",ids)
        self.assertNotIn("Vitals@CoreCoding.com",ids)
        self.assertIn("blur-my-shell@aunetx",ids)
        self.assertIn(installer.USER_THEME,ids)

    def test_private_config_excluded(self):
        for p in (ROOT/"config/extensions").glob("*.ini"):
            self.assertIsNone(re.search(r"/home/|/run/media/|joaostack|192\.168\.|recently-installed-apps=|storage-main=|preferred-monitor-by-connector=",p.read_text(),re.I),p.name)

    def test_chromium_manifest(self):
        d=json.loads((ROOT/"assets/browsers/chromium/manifest.json").read_text())
        self.assertEqual(d["manifest_version"],3)
        self.assertIn("theme",d)
        for forbidden in ("permissions","host_permissions","background","content_scripts"):
            self.assertNotIn(forbidden,d)

    def test_jsonc_preserves_comments(self):
        source='{"other": {"nested": 1}, // keep me\n "editor.fontFamily": "old",\n}'
        result=installer.patch_jsonc(source,{"editor.fontFamily":"new","workbench.colorTheme":"Noir"})
        self.assertIn("// keep me",result)
        self.assertIn('"editor.fontFamily": "new"',result)
        self.assertIn('"workbench.colorTheme": "Noir"',result)
        self.assertIn('"other": {"nested": 1}',result)

    def test_jsonc_empty(self):
        result=installer.patch_jsonc('{}',{"first":"new"})
        self.assertEqual(json.loads(result),{"first":"new"})

    def test_icons_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            with tarfile.open(ROOT/"assets/icons.tar.gz") as archive:
                archive.extractall(temp,filter="data")
            for name in ("Papirus-Dark-NeonHaze-Orange","NeonHaze-2049-Cursor"):
                self.assertTrue((Path(temp)/name/"index.theme").exists())
            self.assertTrue((Path(temp)/"Papirus-Dark-NeonHaze-Orange/LICENSE").exists())
            self.assertTrue((Path(temp)/"NeonHaze-2049-Cursor/COPYING").exists())

    def test_gdm_no_auth_changes(self):
        s=(ROOT/"config/gdm/90-neon-haze").read_text()
        self.assertIn("logo=",s)
        for forbidden in ("disable-user-list","automatic-login","timed-login"):
            self.assertNotIn(forbidden,s)

if __name__=="__main__":
    unittest.main()
