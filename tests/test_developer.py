import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import shell_setup
from test_install import installer as app


class DeveloperTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.conf = self.home / ".config"
        self.conf.mkdir()
        settings = patch.multiple(app, HOME=self.home, CONF=self.conf,
                                  STATE=self.home / "state", BACKUP=self.home / "backup")
        settings.start()
        self.addCleanup(settings.stop)
        env = patch.dict(os.environ, STARSHIP_CONFIG="", ZDOTDIR=str(self.home))
        env.start()
        self.addCleanup(env.stop)

    def test_switch_and_restore(self):
        starship = self.conf / "starship.toml"
        starship.write_text("add_newline = false\n")
        for key in app.THEMES:
            theme = app.Theme(key)
            app.configure_developer(theme)
            files = app.developer_files()
            for name in ("starship.toml", "neon-haze.lua", "config.jsonc"):
                self.assertIn(theme.accent, files[name].read_text())
            self.assertEqual(json.loads(files["config.jsonc"].read_text())["logo"]["color"]["2"], theme.highlight)
        app.configure_developer()
        self.assertEqual(starship.read_text(), "add_newline = false\n")
        self.assertFalse(files["activate.lua"].exists())
        self.assertFalse(files["config.jsonc"].exists())

    def test_preserve_user_edits(self):
        app.configure_developer(app.Theme("classic"))
        target = self.conf / "starship.toml"
        target.write_text("custom")
        app.configure_developer(app.Theme("matrix"))
        app.configure_developer()
        self.assertEqual(target.read_text(), "custom")

    def test_recolor_existing_layout(self):
        original = 'palette = "neon_haze"\n[palettes.neon_haze]\namber = "#ffb86c"\n[time]\ndisabled = false\n'
        themed = app.render_developer(app.Theme("arctic"), "starship.toml", original)
        self.assertEqual(themed, original.replace("#ffb86c", "#74caff"))

    def test_shell_block_once(self):
        rc = self.home / ".zshrc"
        rc.write_text("export EDITOR=nvim\n")
        with patch.object(app, "run"), patch.object(shell_setup, "install"):
            app.configure_shell()
            app.configure_shell()
            self.assertEqual(rc.read_text().count("# >>> Neon Haze"), 1)
            app.configure_shell(remove=True)
            self.assertEqual(rc.read_text(), "export EDITOR=nvim\n")

    def test_package_fallback(self):
        for manager in shell_setup.MANAGERS:
            def which(cmd):
                return cmd if cmd in (manager, "git", "zsh", "sudo") else None
            with self.subTest(manager=manager), patch.object(shell_setup.shutil, "which", side_effect=which), \
                    patch.object(os, "geteuid", return_value=1000), \
                    patch.object(shell_setup.subprocess, "run") as run, patch.object(shell_setup, "clone_missing"), \
                    patch.object(shell_setup, "install_release") as release, patch.dict(os.environ):
                shell_setup.install()
                self.assertEqual([c.args[0] for c in release.call_args_list], ["starship", "eza"])
                self.assertEqual(run.call_args.args[0][:2], ["sudo", manager])

    def test_checksum_failure(self):
        asset = {"name": shell_setup.release_name("starship", shell_setup.platform.machine()),
                 "digest": "sha256:invalid",
                 "browser_download_url": "https://github.com/starship/starship/releases/download/v1/test"}
        responses = [io.BytesIO(json.dumps({"assets": [asset]}).encode()), io.BytesIO(b"wrong")]
        with patch.object(shell_setup.urllib.request, "urlopen", side_effect=responses), \
                self.assertRaisesRegex(SystemExit, "Checksum mismatch"):
            shell_setup.install_release("starship", self.home)
        self.assertFalse((self.home / "starship").exists())
