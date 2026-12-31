"""Testes do atalho na área de trabalho (v0.11): ícone próprio,
cria uma vez, Windows .lnk p/ o launcher, Linux .desktop."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gesture_lightgun.shortcut import (ensure_desktop_shortcut,
                                       icon_ico, icon_png,
                                       windows_shortcut_command)


class TestShortcut(unittest.TestCase):
    def test_icon_png_and_ico_headers(self):
        self.assertTrue(icon_png().startswith(b"\x89PNG"))
        ico = icon_ico()
        self.assertEqual(ico[:4], b"\x00\x00\x01\x00")  # ICO, 1 imagem
        self.assertIn(b"\x89PNG", ico)

    def test_linux_desktop_entry_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, home = Path(tmp) / "prog", Path(tmp) / "home"
            base.mkdir()
            created = ensure_desktop_shortcut(base, home, "linux")
            self.assertTrue(created.exists())
            text = created.read_text(encoding="utf-8")
            self.assertIn("Name=Mão na Mira", text)
            self.assertIn("Icon=", text)
            self.assertIn("mao-na-mira.png", text)
            self.assertTrue((home / ".local" / "share" / "applications"
                             / "mao-na-mira.desktop").exists())
            self.assertTrue((base / "assets" / "mao-na-mira.ico").exists())
            # Uma vez só: segunda chamada não recria.
            created.unlink()
            self.assertIsNone(ensure_desktop_shortcut(base, home, "linux"))
            self.assertFalse(created.exists())

    def test_windows_lnk_command_points_to_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, home = Path(tmp) / "prog", Path(tmp) / "home"
            base.mkdir()
            calls = []
            created = ensure_desktop_shortcut(
                base, home, "win32",
                runner=lambda cmd, **kw: calls.append(cmd))
            self.assertEqual(created.name, "Mão na Mira.lnk")
            script = calls[0][-1]
            self.assertIn("MaoNaMira.bat", script)
            self.assertIn("mao-na-mira.ico", script)
            self.assertIn("GetFolderPath('Desktop')", script)
            self.assertIsNone(ensure_desktop_shortcut(
                base, home, "win32",
                runner=lambda cmd, **kw: calls.append(cmd)))
            self.assertEqual(len(calls), 1)  # uma vez só


if __name__ == "__main__":
    unittest.main()
