import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mediahaul import icon
from mediahaul.system import dependencies, launch, paths, shortcuts


class PathsTest(unittest.TestCase):
    def test_folders_are_absolute(self):
        for folder in (paths.config_dir(), paths.data_dir(), paths.default_download_dir()):
            self.assertTrue(folder.is_absolute(), folder)


class LaunchTest(unittest.TestCase):
    def test_app_command_runs_this_package(self):
        with tempfile.TemporaryDirectory() as folder:
            python = Path(folder) / "python"
            with mock.patch.object(launch, "IS_WINDOWS", False), \
                    mock.patch.object(launch, "gui_python", lambda: python):
                self.assertEqual(launch.app_command(), [str(python), "-m", "mediahaul"])
                (Path(folder) / "mediahaul").touch()  # the installed script: its own name, not python's
                self.assertEqual(launch.app_command(), [str(Path(folder) / "mediahaul")])

    def chooser(self, programs, desktop="GNOME"):
        def which(name):
            return f"/usr/bin/{name}" if name in programs else None

        with mock.patch.object(launch, "IS_WINDOWS", False), mock.patch.object(launch, "IS_MACOS", False), \
                mock.patch.object(launch.shutil, "which", which), \
                mock.patch.dict("os.environ", {"XDG_CURRENT_DESKTOP": desktop}):
            return launch.folder_chooser_command("/home/me/Videos", "Save to")

    def test_folder_chooser_uses_the_desktops_dialog(self):
        self.assertEqual(self.chooser({"zenity", "kdialog"})[:3],
                         ["/usr/bin/zenity", "--file-selection", "--directory"])
        # The path's own separator ends it, so the dialog opens inside the folder.
        self.assertIn(f"--filename={os.path.join('/home/me/Videos', '')}", self.chooser({"zenity"}))
        self.assertEqual(self.chooser({"zenity", "kdialog"}, "KDE")[-2:], ["--getexistingdirectory", "/home/me/Videos"])
        self.assertIsNone(self.chooser(set()))  # Tk's own dialog then
        with mock.patch.object(launch, "IS_WINDOWS", True):
            self.assertIsNone(launch.folder_chooser_command("C:\\", "Save to"))


class DependenciesTest(unittest.TestCase):
    def test_checks_cover_every_dependency(self):
        names = [check.name for check in dependencies.checks()]
        self.assertEqual(names, ["Python", "Tkinter", "yt-dlp", "JavaScript runtime", "FFmpeg"])

    def test_install_commands_are_given(self):
        self.assertTrue(dependencies.ffmpeg_install_command())
        self.assertTrue(dependencies.tk_install_command())


class IconTest(unittest.TestCase):
    def test_render_size(self):
        self.assertEqual(icon.render_icon(64).size, (64, 64))

    def test_icon_files_for_every_platform(self):
        with tempfile.TemporaryDirectory() as folder:
            files = icon.ensure_icon_files(Path(folder))
            for path in (files.png, files.ico, files.icns):
                self.assertGreater(path.stat().st_size, 0, path)


class LinuxShortcutTest(unittest.TestCase):
    def test_exec_line_quotes_paths_with_spaces(self):
        entry = shortcuts.desktop_entry(["/home/me/My Apps/python", "-m", "mediahaul"], Path("/i/icon.png"))
        self.assertIn('Exec="/home/me/My Apps/python" -m mediahaul\n', entry)
        self.assertIn(f"Icon={Path('/i/icon.png')}\n", entry)  # backslashes when the tests run on Windows

    def test_exec_line_escapes_reserved_characters(self):
        self.assertEqual(shortcuts._desktop_quote("100%"), "100%%")
        self.assertEqual(shortcuts._desktop_quote('a"$b'), '"a\\\\"\\\\$b"')

    @mock.patch.multiple(shortcuts, IS_WINDOWS=False, IS_MACOS=False)
    def test_install_and_uninstall(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict("os.environ", {"XDG_DATA_HOME": home}):
            path = shortcuts.install()
            self.assertEqual(path, Path(home) / "applications" / "mediahaul.desktop")
            self.assertIn("Name=MediaHaul", path.read_text())
            self.assertEqual(shortcuts.uninstall(), path)
            self.assertFalse(path.exists())
            self.assertIsNone(shortcuts.uninstall())


class WindowsShortcutTest(unittest.TestCase):
    def test_script_quotes_single_quotes(self):
        script = shortcuts.windows_shortcut_script(Path("C:/Start/MediaHaul.lnk"),
                                                   ["C:/O'Brien/pythonw.exe", "-m", "mediahaul"], Path("C:/i.ico"))
        self.assertIn("$s.TargetPath = 'C:/O''Brien/pythonw.exe'", script)
        self.assertIn("$s.Arguments = '-m mediahaul'", script)
        self.assertTrue(script.endswith("$s.Save()"))


class MacShortcutTest(unittest.TestCase):
    def test_bundle_is_recognised_as_ours(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder) / "MediaHaul.app"
            shortcuts._install_mac_app(app, ["/usr/bin/python3", "-m", "mediahaul"],
                                       icon.ensure_icon_files(Path(folder)).icns)
            self.assertTrue(shortcuts._is_our_mac_app(app))
            launcher = (app / "Contents" / "MacOS" / "MediaHaul").read_text()
            self.assertIn("exec /usr/bin/python3 -m mediahaul", launcher)

    def test_foreign_bundle_is_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder) / "MediaHaul.app"
            (app / "Contents").mkdir(parents=True)
            with self.assertRaises(RuntimeError):
                shortcuts._install_mac_app(app, ["python"], Path(folder) / "none.icns")
            self.assertTrue(app.exists())
