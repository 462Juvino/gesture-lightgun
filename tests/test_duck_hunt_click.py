"""Regressão Duck Hunt/RetroBat (v0.12): clique que o jogo enxerga."""
import time
import unittest
from unittest import mock

from gesture_lightgun.focus import classify_focus, focus_hint
from gesture_lightgun.outputs.base import Output
from gesture_lightgun.outputs.windows_sendinput import (
    MOUSEEVENTF_ABSOLUTE, MOUSEEVENTF_MOVE, MOUSEEVENTF_VIRTUALDESK,
    absolute_coords, button_flags)


class _Rec(Output):
    name = "rec"

    def __init__(self):
        self.events = []

    def move(self, x, y):
        self.events.append(("move", x, y))

    def button(self, button, pressed):
        self.events.append((button, pressed, time.monotonic()))

    def key(self, key):
        self.events.append(("key", key))


class ClickHoldTest(unittest.TestCase):
    def test_click_holds_long_enough_for_emulator_frame(self):
        out = _Rec()
        out.click("left")
        (_, down, t0), (_, up, t1) = out.events
        self.assertTrue(down)
        self.assertFalse(up)
        # >= 2 frames a 60fps: down+up instantâneo some p/ o RetroArch
        self.assertGreaterEqual(t1 - t0, 0.05)

    def test_click_hold_is_configurable(self):
        out = _Rec()
        with mock.patch("gesture_lightgun.outputs.base.time.sleep") as sl:
            out.click("right", hold_s=0.2)
        sl.assert_called_once_with(0.2)


class WindowsAtomicClickTest(unittest.TestCase):
    def test_button_carries_absolute_position(self):
        flags = button_flags("left", True)
        self.assertTrue(flags & MOUSEEVENTF_ABSOLUTE)
        self.assertTrue(flags & MOUSEEVENTF_VIRTUALDESK)
        self.assertTrue(flags & MOUSEEVENTF_MOVE)
        self.assertTrue(flags & 0x0002)  # LEFTDOWN

    def test_absolute_coords_center_and_clamp(self):
        self.assertEqual(absolute_coords(0.5, 0.5), (32767, 32767))
        self.assertEqual(absolute_coords(-1, 2), (0, 65535))


class FocusDiagnosticTest(unittest.TestCase):
    def test_preview_and_console_are_not_the_game(self):
        self.assertEqual(
            classify_focus("Gesture Lightgun - preview (q sai)"),
            "preview")
        self.assertEqual(classify_focus("Windows PowerShell"), "preview")

    def test_game_window_and_hint(self):
        self.assertEqual(classify_focus("RetroArch Duck Hunt"), "jogo")
        self.assertIn("clique no JOGO", focus_hint("Mao na Mira"))
        self.assertIn("RetroArch", focus_hint("RetroArch Duck Hunt"))
        self.assertEqual(classify_focus(None), "desconhecido")


if __name__ == "__main__":
    unittest.main()
