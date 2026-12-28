import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import cli, quick, snapshots
from scripts import install as app
from scripts.catalog import ROOT, Theme


class CliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "state/neon-haze-2049/backups"
        self.old = self.root / "20261201-123456-000000"
        self.new = self.root / "20261202-123456-000000"
        self.conf = self.home / "config"
        self.conf.mkdir()
        for mocked in (
            patch.multiple(app, HOME=self.home, CONF=self.conf, DATA=self.home / "data",
                           STATE=self.home / "state", BACKUP=self.new),
            patch.dict(os.environ, STARSHIP_CONFIG=""),
            patch.object(os, "geteuid", return_value=1000),
        ):
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_developer_only_and_automatic_backup(self):
        target = self.conf / "starship.toml"
        target.write_text("add_newline = true")
        with patch.object(app, "run") as commands:
            self.assertEqual(cli.main(["apply", "trace", "--only", "dev"]), 0)
            commands.assert_not_called()
        self.assertIn("TRACE", target.read_text())
        self.assertEqual((self.new / "files/config/starship.toml").read_text(), "add_newline = true")

    def test_dry_run_and_invalid_combination(self):
        with patch.object(app, "run") as commands:
            for argv in (["apply", "matrix"], ["install", "red"], ["customize", "red", "--only", "panel"],
                         ["backup"], ["wallpaper", "classic", "--wallpaper", "monsoon"], ["uninstall"]):
                self.assertEqual(cli.main([*argv, "--dry-run"]), 0)
            with patch("sys.stderr"):
                self.assertEqual(cli.main(["apply", "red", "--wallpaper", "signal"]), 1)
            for mode in ("dev", "browsers", "icons"):
                self.assertEqual(cli.main(["install", "classic", f"--{mode}-only", "--dry-run"]), 0)
            commands.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_panel_only_does_not_install_extensions(self):
        with patch.object(app, "run", return_value=subprocess.CompletedProcess([], 0, "@as []")) as run, \
                patch.object(app, "check_desktop"):
            quick.apply(Theme("classic"), ["panel"])
            commands = [call.args[:2] for call in run.call_args_list]
            self.assertEqual(commands.count(("dconf", "load")), 3)
            self.assertTrue(set(commands) <= {("dconf", "load"), ("dconf", "dump"), ("gsettings", "get")})

    def test_missing_papirus_fails_before_writes(self):
        with patch.object(app, "check_desktop"), patch.object(app, "papirus_available", return_value=False), \
                self.assertRaises(ValueError):
            quick.apply(Theme("classic"), ["desktop"])
        self.assertFalse(self.new.exists())

    def test_restore_allowlist_and_safety_snapshot(self):
        source = self.old / "files/config/starship.toml"
        source.parent.mkdir(parents=True)
        source.write_text("old")
        (self.old / "files/.profile").write_text("ignored")
        target = self.conf / "starship.toml"
        target.write_text("current")
        dump = self.old / "dconf/org_gnome_desktop_interface.ini"
        dump.parent.mkdir()
        dump.write_text("[/]\nfont-name='old'\nunrelated=true\n")
        result = subprocess.CompletedProcess([], 0, "[/]\nfont-name='now'\nunrelated=false\n")
        with patch.object(app, "run", return_value=result) as run, patch.object(sys.stdin, "isatty", return_value=True), \
                patch("builtins.input", side_effect=["cancel", "RESTORE"]):
            snapshots.restore(self.old.name, True)
            snapshots.restore(self.old.name, False)
            self.assertEqual(target.read_text(), "current")
            self.assertFalse(self.new.exists())
            snapshots.restore(self.old.name, False)
            writes = [c.args for c in run.call_args_list if c.args[1] in ("write", "reset")]
            self.assertEqual(writes, [("dconf", "write", snapshots.INTERFACE + "font-name", "'old'")])
        self.assertEqual(target.read_text(), "old")
        self.assertEqual((self.new / "files/config/starship.toml").read_text(), "current")
        self.assertFalse((self.home / ".profile").exists())

    def test_reject_redirects_and_traversal(self):
        self.old.mkdir(parents=True)
        (self.old / "files").symlink_to(self.home)
        (self.conf / "starship.toml").touch()
        for key in ("../outside", self.old.name):
            with self.assertRaises(ValueError):
                snapshots.restore(key, True)

    def test_checkout_independent_launcher(self):
        link = self.home / "neon"
        link.symlink_to(ROOT / "neon")
        result = subprocess.run([sys.executable, "-S", str(link), "themes"], cwd=self.home,
                                text=True, capture_output=True, check=True)
        self.assertIn("Oxford Ink", result.stdout)
        self.assertIn("Span Silver", result.stdout)

    def test_dirty_tree_cannot_update(self):
        with patch.object(app, "run", return_value=subprocess.CompletedProcess([], 0, " M README.md")) as run, \
                self.assertRaises(ValueError):
            cli.update(False)
        run.assert_called_once()


class PickerTests(unittest.IsolatedAsyncioTestCase):
    def picker(self, **kwargs):
        try:
            from scripts.tui import Neon
        except ModuleNotFoundError as error:
            if error.name != "textual":
                raise
            self.skipTest("Optional Textual dependency missing")
        return Neon(**kwargs)

    async def test_search_and_dry_run(self):
        picker = self.picker(dry_run=True)
        async with picker.run_test(size=(42, 21)) as pilot:
            await pilot.press("slash", "z", "z")
            self.assertTrue(picker.query_one("#apply").disabled)
            await pilot.press("backspace", "backspace", "o", "x", "enter")
            self.assertEqual(picker.names, ["oxford"])
            await pilot.press("enter", "enter")
            self.assertEqual(picker.screen.theme.name, "oxford")
            await pilot.click("#review")
            await picker.workers.wait_for_complete()
            self.assertFalse(picker.screen.query_one("#confirm").display)
            self.assertIn("Oxford Ink", str(picker.screen.query_one("#output").content))

    async def test_cancel(self):
        picker = self.picker()
        async with picker.run_test() as pilot:
            await pilot.press("enter", "escape", "escape")
        self.assertIsNone(picker.return_value)

    async def test_keyboard(self):
        picker = self.picker()
        async with picker.run_test() as pilot:
            await pilot.press("down", "enter", "enter")
            self.assertEqual(picker.screen.arguments()[:2], ["apply", "matrix"])
            await pilot.press("escape", "f3")
            parts = picker.screen.query_one("#parts")
            self.assertGreater(parts.size.height, 3)
            parts.deselect_all()
            parts.select("panel")
            await pilot.pause()
            picker.screen.query_one("#bar").value = "halo"
            self.assertEqual(picker.screen.arguments(), ["customize", "matrix", "--only", "panel", "--top-bar", "halo"])

    async def test_dashboard_actions(self):
        picker = self.picker(dry_run=True)
        async with picker.run_test() as pilot:
            for key, section in (("f2", "install"), ("f4", "backups"), ("f5", "system"), ("f6", "wallpaper")):
                await pilot.press(key)
                self.assertEqual(picker.screen.section, section)
                if key == "f2":
                    picker.screen.query_one("#mode").value = "dev"
                    await pilot.pause()
                    self.assertEqual(picker.screen.arguments(), ["install", "classic", "--dev-only"])
                await pilot.press("escape")

    async def test_back_button_returns_to_dashboard(self):
        for size in ((100, 35), (42, 21)):
            with self.subTest(size=size):
                picker = self.picker(dry_run=True)
                async with picker.run_test(size=size) as pilot:
                    dashboard = picker.screen
                    for key in ("f2", "f3", "f4", "f5", "f6"):
                        await pilot.press(key)
                        self.assertIsNot(picker.screen, dashboard)
                        await pilot.click("#back")
                        await pilot.pause()
                        self.assertIs(picker.screen, dashboard)

    async def test_partial_switch_shows_warning(self):
        picker = self.picker()
        with patch("scripts.operations.Review.run_command", side_effect=[
            (0, "Review desktop"), (3, "Skipped icon-theme")
        ]):
            async with picker.run_test(size=(100, 35)) as pilot:
                await pilot.press("f3")
                await pilot.click("#review")
                await picker.workers.wait_for_complete()
                await pilot.click("#confirm")
                await picker.workers.wait_for_complete()
                self.assertIn("Partially applied", str(picker.screen.query_one("#status").content))
                self.assertIn("icon-theme", str(picker.screen.query_one("#output").content))

    async def test_review_back_preserves_options(self):
        picker = self.picker(dry_run=True)
        async with picker.run_test(size=(100, 35)) as pilot:
            dashboard = picker.screen
            await pilot.press("f3")
            options = picker.screen
            await pilot.click("#review")
            await picker.workers.wait_for_complete()
            self.assertIsNot(picker.screen, options)
            await pilot.click("#back")
            await pilot.pause()
            self.assertIs(picker.screen, options)
            await pilot.click("#back")
            await pilot.pause()
            self.assertIs(picker.screen, dashboard)

    async def test_top_bar_shortcut(self):
        picker = self.picker(dry_run=True)
        async with picker.run_test() as pilot:
            await pilot.press("f3", "enter", "down", "enter", "tab", "enter", "end", "enter")
            self.assertEqual(picker.screen.arguments(), ["customize", "classic", "--only", "top-bar", "--top-bar", "metro"])
            await pilot.click("#review")
            await picker.workers.wait_for_complete()
            self.assertIn("Metro", str(picker.screen.query_one("#output").content))
            self.assertFalse(picker.screen.query_one("#confirm").display)

    @unittest.skipIf(os.geteuid() == 0, "Live operations reject root")
    async def test_firefox_dashboard_isolated(self):
        picker = self.picker()
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            root = home / ".config/mozilla/firefox"
            chrome = root / "test/chrome"
            chrome.mkdir(parents=True)
            (root / "profiles.ini").write_text("[Profile0]\nIsRelative=1\nPath=test\n")
            (chrome / "userChrome.css").write_text('@import url("rewaita.css");\n')
            env = {"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"),
                   "XDG_STATE_HOME": str(home / "state"), "XDG_DATA_HOME": str(home / "data")}
            with patch.dict(os.environ, env):
                async with picker.run_test() as pilot:
                    await pilot.press("down", "f3", "enter", "end", "enter")
                    self.assertEqual(picker.screen.arguments(), ["customize", "matrix", "--only", "firefox"])
                    await pilot.click("#review")
                    await picker.workers.wait_for_complete()
                    self.assertFalse((chrome / "neon-haze.css").exists())
                    await pilot.click("#confirm")
                    await picker.workers.wait_for_complete()
                    self.assertIn(Theme("matrix").accent, (chrome / "neon-haze.css").read_text())
                    self.assertFalse((home / "data/neon-haze-2049/chromium").exists())
                    self.assertEqual(len(snapshots.entries(home / "state")), 1)
                    await pilot.press("escape", "escape", "f5")
                    self.assertEqual(picker.screen.section, "system")
