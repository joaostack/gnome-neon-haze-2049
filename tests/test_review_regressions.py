"""Regression coverage for path safety, external XDG, and optional integrations."""
import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts import install as app, snapshots


def shell_command(*args, **kwargs):
    output = "true" if args[:2] == ("gsettings", "writable") else "GNOME Shell 51.2"
    return subprocess.CompletedProcess(args, 0, output)


class ReviewRegressionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.conf = self.base / "external-config"
        self.data = self.base / "external-data"
        self.state = self.base / "external-state"
        self.backup = self.state / "neon-haze-2049/backups/20261227-010000-000000"
        env = patch.multiple(app, HOME=self.home, CONF=self.conf, DATA=self.data,
                             STATE=self.state, BACKUP=self.backup)
        env.start()
        self.addCleanup(env.stop)
        self.conf.mkdir()

    def test_write_and_put_refuse_symlink_targets_and_parents(self):
        personal = self.home / "personal"
        personal.write_text("preserve")
        dest = self.conf / "theme.css"
        dest.symlink_to(personal)
        source = self.home / "source"
        source.write_text("theme")
        for backup in (self.backup, None):
            with self.subTest(backup=backup), patch.object(app, "BACKUP", backup):
                with self.assertRaises(ValueError):
                    app.write(dest, "changed")
                with self.assertRaises(ValueError):
                    app.put(source, dest)
                self.assertTrue(dest.is_symlink())
                self.assertEqual(personal.read_text(), "preserve")
        folder = self.home / "real-dir"
        folder.mkdir()
        (self.conf / "linked").symlink_to(folder, target_is_directory=True)
        with self.assertRaises(ValueError):
            app.write(self.conf / "linked/surprise", "no")
        self.assertFalse((folder / "surprise").exists())

    def test_external_config_and_state_round_trip(self):
        target = self.conf / "starship.toml"
        target.write_text("original")
        with patch.dict(app.os.environ, STARSHIP_CONFIG=""), \
                patch.object(app.os, "geteuid", return_value=1000), \
                patch.object(app.sys.stdin, "isatty", return_value=True), \
                patch.object(app, "run", return_value=subprocess.CompletedProcess([], 0, "")):
            app.write(target, "updated")
            saved = self.backup / "files-xdg/config/starship.toml"
            self.assertEqual(saved.read_text(), "original")
            fresh = self.backup.with_name("20261227-020000-000000")
            with patch.object(app, "BACKUP", fresh):
                snapshots.restore(self.backup.name, True)
                self.assertEqual(target.read_text(), "updated")
                snapshots.restore(self.backup.name, False, prompt=lambda _: "RESTORE")
                self.assertEqual(target.read_text(), "original")
                self.assertEqual((fresh / "files-xdg/config/starship.toml").read_text(), "updated")

    def test_legacy_home_backup_layout_preserved(self):
        target = self.home / "settings.json"
        target.write_text("old")
        app.write(target, "new")
        self.assertEqual((self.backup / "files/settings.json").read_text(), "old")

    def test_backup_root_redirect_is_rejected_before_write(self):
        target = self.conf / "settings.json"
        target.write_text("original")
        redirected = self.base / "redirected"
        redirected.mkdir()
        self.state.symlink_to(redirected, target_is_directory=True)
        with self.assertRaises(ValueError):
            app.write(target, "new")
        self.assertEqual(target.read_text(), "original")
        with self.assertRaises(ValueError):
            app.write(self.conf / "new.css", "new")
        self.assertFalse((self.conf / "new.css").exists())
        self.assertEqual(list(redirected.iterdir()), [])

    def test_monitor_replacement_only_when_available(self):
        astra = "monitor@astraext.github.io"
        vitals = "Vitals@CoreCoding.com"
        entries = [{"uuid": astra}]
        for fails in (True, False):
            with self.subTest(fails=fails), patch.object(app, "read_json", return_value=entries), \
                    patch.object(app, "enabled_extensions", return_value=[vitals, "keep@example.org"]), \
                    patch.object(app, "install_extension", side_effect=RuntimeError("unavailable") if fails else None), \
                    patch.object(app, "snapshot_dconf"), patch.object(app, "load_dconf"), \
                    patch.object(app, "run", side_effect=shell_command) as run, \
                    patch.object(Path, "is_file", return_value=False):
                app.install_extensions(app.Theme("classic"))
                expected = [vitals, "keep@example.org"] if fails else ["keep@example.org", astra]
                run.assert_any_call("gsettings", "set", "org.gnome.shell", "enabled-extensions", repr(expected))

    def test_incompatible_existing_astra_keeps_vitals(self):
        astra = "monitor@astraext.github.io"
        vitals = "Vitals@CoreCoding.com"
        metadata = self.data / "gnome-shell/extensions" / astra / "metadata.json"
        metadata.parent.mkdir(parents=True)
        metadata.write_text(json.dumps({"uuid": astra, "shell-version": ["50"]}))
        original = app.read_json
        def read(path):
            return [{"uuid": astra}] if path == app.CONFIG / "extensions.json" else original(path)
        with patch.object(app, "read_json", side_effect=read), \
                patch.object(app, "enabled_extensions", return_value=[vitals]), \
                patch.object(app, "install_extension") as install, patch.object(app, "load_dconf"), \
                patch.object(app, "snapshot_dconf"), \
                patch.object(app, "run", side_effect=shell_command) as run:
            app.install_extensions(app.Theme("classic"))
            install.assert_not_called()
            run.assert_any_call("gsettings", "set", "org.gnome.shell", "enabled-extensions", repr([vitals]))

    def test_atomic_write_does_not_modify_other_hardlink(self):
        target = self.conf / "setting.css"
        target.write_text("original")
        other = self.home / "personal.css"
        other.hardlink_to(target)
        target.chmod(0o640)
        app.write(target, "new")
        self.assertEqual(other.read_text(), "original")
        self.assertEqual(target.read_text(), "new")
        self.assertEqual(target.stat().st_mode & 0o777, 0o640)

    def test_gdm_backup_includes_assets_before_install(self):
        calls = []
        original = Path.read_text
        def read(path, *args, **kwargs):
            if path == Path("/etc/dconf/profile/gdm"):
                return "system-db:gdm"
            return original(path, *args, **kwargs)
        with patch.object(Path, "exists", return_value=True), patch.object(Path, "is_symlink", return_value=False), \
                patch.object(Path, "read_text", read), patch.object(app, "run", side_effect=lambda *a, **k: calls.append(a)):
            app.configure_gdm(app.Theme("classic"), self.home / "new.jpg")
        copy = next(args for args in calls if args[:3] == ("sudo", "cp", "-a"))
        for suffix in ("90-neon-haze", "wallpaper.jpg", "wallpaper.png", "gdm-logo.png"):
            self.assertTrue(any(arg.endswith(suffix) for arg in copy))
        self.assertLess(calls.index(copy), next(i for i, args in enumerate(calls) if args[:2] == ("sudo", "install")))

    def test_flatpak_vscode_install_backup_and_cleanup(self):
        manifest = self.home / ".var/app" / app.VSCODE_FLATPAK / "config/Code/User/settings.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text('{"editor.tabSize":4}')
        prefix = ("flatpak", "run", app.VSCODE_FLATPAK)
        commands = []
        def run(*args, **kwargs):
            commands.append(args)
            if args[:3] == prefix and args[3] == "--install-extension":
                archive = Path(args[-1])
                self.assertTrue(archive.is_relative_to(self.home / ".var/app" / app.VSCODE_FLATPAK / "cache"))
                with zipfile.ZipFile(archive) as vsix:
                    self.assertIn("extension/package.json", vsix.namelist())
            return subprocess.CompletedProcess(args, 0, stdout="jarvis.matrix-black\n")
        with patch.object(app.shutil, "which", side_effect=lambda name: name if name == "flatpak" else None), \
                patch.object(app, "run", side_effect=run):
            app.configure_vscode(app.Theme("matrix"))
            self.assertEqual(json.loads(manifest.read_text())["workbench.colorTheme"], "Matrix Black")
            self.assertIn(manifest, list(snapshots.files()))
            self.assertEqual((self.backup / app.backup_slot(manifest)).read_text(), '{"editor.tabSize":4}')
            app.clean_vscode()
            self.assertEqual(json.loads(manifest.read_text()), {"editor.tabSize": 4})
            self.assertIn((*prefix, "--uninstall-extension", "jarvis.matrix-black"), commands)


if __name__ == "__main__":
    unittest.main()
