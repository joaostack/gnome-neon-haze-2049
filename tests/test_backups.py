import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import cli, install as app


class BackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        self.root = home / "state/neon-haze-2049/backups"
        self.old = self.root / "20260203-102030-123456"
        self.old.mkdir(parents=True)
        self.target = home / "personal"
        self.target.mkdir()
        env = patch.multiple(app, HOME=home, STATE=home / "state", DATA=home / "data",
                             CONF=home / "config", BACKUP=self.root / "next")
        env.start()
        self.addCleanup(env.stop)

    def test_preview_and_cancel(self):
        with patch("builtins.input", return_value="cancel") as answer, \
                patch.object(app.sys.stdin, "isatty", return_value=True), patch.object(app.os, "geteuid", return_value=1000):
            app.clean_backups(True)
            answer.assert_not_called()
            app.clean_backups(False)
            self.assertTrue(self.old.exists())

    def test_only_timestamp_directories(self):
        alias = self.root / "20260303-102030-123456"
        alias.symlink_to(self.target)
        (self.root / "notes").mkdir()
        (self.old / "link").symlink_to(self.target)
        with patch("builtins.input", return_value="DELETE"), patch.object(app.sys.stdin, "isatty", return_value=True), \
                patch.object(app.os, "geteuid", return_value=1000):
            app.clean_backups(False)
        self.assertFalse(self.old.exists())
        self.assertTrue(self.target.exists())
        self.assertTrue(alias.is_symlink())
        self.assertTrue((self.root / "notes").exists())

    def test_no_backup_wallpaper(self):
        argv = ["neon", "wallpaper", "dune", "--no-backup"]
        with patch.object(app.sys, "argv", argv), patch.object(app.os, "geteuid", return_value=1000), \
                patch.object(app, "run") as run:
            run.return_value.stdout = "true"
            self.assertEqual(cli.main(), 0)
            self.assertEqual(cli.main(), 0)
            self.assertEqual([c.args[1] for c in run.call_args_list], ["writable", "set"] * 4)
        self.assertTrue(self.old.exists())
        self.assertIsNotNone(app.BACKUP)
        self.assertFalse(app.BACKUP.exists())
        self.assertTrue((app.DATA / "neon-haze-2049/dune.jpg").exists())

    def test_no_backup_developer(self):
        with patch.object(app, "BACKUP", None), patch.dict(app.os.environ, STARSHIP_CONFIG=""):
            app.CONF.mkdir()
            (app.CONF / "starship.toml").write_text("add_newline = false")
            app.configure_developer(app.Theme("mist"))
            app.configure_developer(app.Theme("pacific"))
            self.assertFalse(list(app.STATE.rglob("original")))
            self.assertIn("PACIFIC", (app.CONF / "starship.toml").read_text())

    def test_fastfetch_repeated_switch(self):
        layout = "// NEON HAZE 2049\n$2NOIR  $3//  $4ONLINE    #ffb86c NEON HAZE / 2049"
        for key in ("mist", "pacific", "classic", "tokyo"):
            theme = app.Theme(key)
            layout = app.render_developer(theme, "config.jsonc", layout)
            self.assertIn("$4ONLINE", layout)
            self.assertIn(theme.accent, layout)
            self.assertIn(theme.label.upper(), layout)

    def test_no_backup_gdm(self):
        with patch.object(app, "BACKUP", None), patch.object(Path, "exists", return_value=True), \
                patch.object(Path, "read_text", return_value="system-db:gdm"), patch.object(app, "run") as run:
            app.configure_gdm(app.Theme("lunar"), Path("/tmp/lunar.jpg"))
            self.assertFalse(any("cp" in c.args for c in run.call_args_list))

    def test_incompatible_modes(self):
        for args in (["backup", "--clean"], ["uninstall"]):
            with patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                cli.main([*args, "--no-backup"])
            self.assertEqual(error.exception.code, 2)
