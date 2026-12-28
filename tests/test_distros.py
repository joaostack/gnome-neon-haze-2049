import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_install import installer as app


class DistroTests(unittest.TestCase):
    def test_detection(self):
        cases = [("fedora", "", "dnf"), ("nobara", "fedora", "dnf"),
                 ("ubuntu", "debian", "apt-get"), ("debian", "", "apt-get"),
                 ("linuxmint", "ubuntu debian", "apt-get"), ("arch", "", "pacman"),
                 ("manjaro", "arch", "pacman"), ("unknown", "archlinux-other", None)]
        for name, like, expected in cases:
            with self.subTest(name=name), patch.object(app.platform, "freedesktop_os_release",
                    return_value={"ID": name, "ID_LIKE": like}):
                self.assertEqual(app.detect_manager(), expected)

    def test_package_commands(self):
        for manager, query, package in (("dnf", "rpm", "dconf"), ("apt-get", "dpkg-query", "dconf-cli"),
                                        ("pacman", "pacman", "dconf")):
            for icons_only in (True, False):
                with self.subTest(manager=manager, icons_only=icons_only), \
                        patch.object(app, "detect_manager", return_value=manager), \
                        patch.object(app.shutil, "which", return_value=manager), \
                        patch.object(app, "papirus_available", return_value=False), \
                        patch.object(app, "run", return_value=subprocess.CompletedProcess([], 1, "")) as run:
                    app.install_packages(icons_only)
                    calls = [call.args for call in run.call_args_list]
                    self.assertTrue(any(c[0] == query for c in calls))
                    install = calls[-1]
                    self.assertEqual(install[:2], ("sudo", manager))
                    self.assertIn("papirus-icon-theme", install)
                    self.assertNotIn("-Sy", install)
                    if icons_only:
                        self.assertEqual(install, ("sudo", *app.INSTALL[manager], "papirus-icon-theme"))
                    else:
                        self.assertIn(package, install)
                        if manager == "apt-get":
                            self.assertNotIn("ptyxis", install)

    def test_installed_and_removed_apt_packages(self):
        for status in ("installed", "config-files"):
            with patch.object(app, "run", return_value=subprocess.CompletedProcess([], 0, status)):
                self.assertEqual(app.package_installed("apt-get", "flatpak"), status == "installed")

    def test_unknown_distro(self):
        with patch.object(app, "detect_manager", return_value=None), patch.object(app, "run") as run:
            with self.assertRaises(SystemExit):
                app.install_packages()
            run.assert_not_called()

    def test_wrong_desktop(self):
        with patch.dict(os.environ, XDG_CURRENT_DESKTOP="KDE"), self.assertRaises(SystemExit):
            app.check_desktop()

    def test_older_gnome_without_ptyxis(self):
        with patch.object(app, "run", return_value=subprocess.CompletedProcess([], 0, "")), \
                patch.object(app, "snapshot_dconf"), patch.object(app, "settings") as settings, \
                patch.object(app, "apply_wallpaper"), patch.object(Path, "is_file", return_value=False):
            app.apply_appearance(Path("/wallpaper"), app.Theme("violet"))
            settings.assert_called_once()
            values = settings.call_args.args[1]
            self.assertNotIn("accent-color", values)
            self.assertEqual(values["gtk-theme"], "'Adwaita-dark'")

    def test_snap_firefox(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, "HOME", Path(tmp)), \
                patch.object(app, "CONF", Path(tmp) / ".config"):
            root = Path(tmp) / "snap/firefox/common/.mozilla/firefox"
            (root / "default").mkdir(parents=True)
            (root / "profiles.ini").write_text("[Profile0]\nIsRelative=1\nPath=default\n")
            self.assertEqual(list(app.firefox_profiles()), [root / "default"])

    def test_ubuntu_dock_and_unavailable_extension(self):
        def run(*args, **kwargs):
            if args[:2] == ("gsettings", "writable"):
                return subprocess.CompletedProcess(args, 0, "true")
            output = "GNOME Shell 46" if args[0] == "gnome-shell" else "['keep@example.org']"
            return subprocess.CompletedProcess(args, 0, output)

        entries = [{"uuid": "dash-to-dock@micxgx.gmail.com"}, {"uuid": "missing@example.org"}]
        with patch.dict(os.environ, XDG_CURRENT_DESKTOP="ubuntu:GNOME"), \
                patch.object(app, "read_json", return_value=entries), \
                patch.object(Path, "is_file", lambda p: p.parent.name == "ubuntu-dock@ubuntu.com"), \
                patch.object(app, "extension_info", side_effect=RuntimeError("unsupported")) as info, \
                patch.object(app, "run", side_effect=run) as calls, \
                patch.object(app, "load_dconf"), patch.object(app, "snapshot_dconf"):
            app.install_extensions(app.Theme("classic"))
            info.assert_called_once_with("missing@example.org", "46")
            calls.assert_any_call("gsettings", "set", "org.gnome.shell", "enabled-extensions", "['keep@example.org']")

    def test_firefox_after_rewaita(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            root = home / ".config/mozilla/firefox"
            profile = root / "default-release"
            chrome = profile / "chrome"
            chrome.mkdir(parents=True)
            (root / "profiles.ini").write_text("[Profile0]\nIsRelative=1\nPath=default-release\n")
            css = chrome / "userChrome.css"
            original = ('@charset "UTF-8";\n' + app.FIREFOX_IMPORT +
                        '\n@import url("rewaita.css");\n@import url("userChrome-persistant.css");\n'
                        '#my-toolbar { color: green; }\n')
            css.write_text(original)
            js = profile / "user.js"
            js.write_text('// toolkit.legacyUserProfileCustomizations.stylesheets\nuser_pref("other", 1);')
            with patch.multiple(app, HOME=home, CONF=home / ".config", DATA=home / "data", BACKUP=home / "backup"):
                app.configure_browsers(app.Theme("span"))
                first = css.read_text()
                self.assertEqual((home / "backup/files" / css.relative_to(home)).read_text(), original)
                self.assertLess(first.index("rewaita.css"), first.index(app.FIREFOX_IMPORT))
                self.assertLess(first.index(app.FIREFOX_IMPORT), first.index("#my-toolbar"))
                self.assertTrue(first.startswith("@charset"))
                app.configure_browsers(app.Theme("matrix"))
                self.assertEqual(css.read_text(), first)
                self.assertEqual(first.count(app.FIREFOX_IMPORT), 1)
                self.assertEqual(js.read_text().count('stylesheets", true'), 1)
                self.assertIn('user_pref("other", 1)', js.read_text())
                current = (chrome / "neon-haze.css").read_text()
                self.assertIn(app.Theme("matrix").accent, current)
                self.assertIn("#navigator-toolbox #nav-bar", current)
                js.write_text('user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", false);')
                app.configure_browsers(app.Theme("classic"))
                self.assertEqual((chrome / "neon-haze.css").read_text(), current)
