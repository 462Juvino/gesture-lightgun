"""Testes da mira por objeto colorido com frames sintéticos (sem câmera)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gesture_lightgun.cli import build_parser
from gesture_lightgun.color_tracking import (COLOR_PRESETS, ColorAimTracker,
                                             ObjectRecoil, find_color_blob,
                                             hsv_ranges, sample_center_color)
from gesture_lightgun.config import Config

# BGR de cada cor preset (objeto vivo sobre fundo cinza apagado).
BGR = {
    "vermelho": (0, 0, 255),
    "laranja": (0, 128, 255),
    "amarelo": (0, 255, 255),
    "verde": (0, 200, 0),
    "azul": (255, 80, 0),
    "rosa": (200, 120, 255),
}
W, H = 320, 240


def frame_with(color=None, cx=160, cy=120, size=60, bg=40):
    frame = np.full((H, W, 3), bg, np.uint8)
    if color:
        x0, y0 = cx - size // 2, cy - size // 2
        frame[y0:y0 + size, x0:x0 + size] = BGR[color]
    return frame


class TestColorBlob(unittest.TestCase):
    def test_each_preset_finds_centroid(self):
        for color in COLOR_PRESETS:
            blob, _ = find_color_blob(frame_with(color), color)
            self.assertIsNotNone(blob, color)
            self.assertAlmostEqual(blob.point[0], 0.5, delta=0.02, msg=color)
            self.assertAlmostEqual(blob.point[1], 0.5, delta=0.02, msg=color)
            self.assertGreater(blob.area_px, 1000, color)

    def test_centroid_follows_object_position(self):
        blob, _ = find_color_blob(frame_with("verde", cx=80, cy=60), "verde")
        self.assertAlmostEqual(blob.point[0], 80 / W, delta=0.02)
        self.assertAlmostEqual(blob.point[1], 60 / H, delta=0.02)

    def test_small_noise_ignored_and_largest_wins(self):
        frame = frame_with("vermelho", cx=220, cy=120, size=60)
        frame[10:16, 10:16] = BGR["vermelho"]      # pontinho de ruído
        frame[200:212, 20:32] = BGR["vermelho"]    # bloco menor
        blob, _ = find_color_blob(frame, "vermelho")
        self.assertAlmostEqual(blob.point[0], 220 / W, delta=0.02)

    def test_only_noise_returns_none(self):
        frame = frame_with()
        frame[10:16, 10:16] = BGR["azul"]
        blob, _ = find_color_blob(frame, "azul")
        self.assertIsNone(blob)

    def test_wrong_color_not_found(self):
        blob, _ = find_color_blob(frame_with("verde"), "vermelho")
        self.assertIsNone(blob)

    def test_red_hue_wraps_around(self):
        ranges = hsv_ranges("vermelho", tolerance=12)
        self.assertEqual(len(ranges), 2)  # 168..179 e 0..12
        # Vermelho puxado pro rosa (matiz ~175) também é achado.
        frame = frame_with()
        frame[90:150, 130:190] = (60, 0, 255)
        blob, _ = find_color_blob(frame, "vermelho")
        self.assertIsNotNone(blob)

    def test_tolerance_controls_acceptance(self):
        frame = frame_with("laranja")  # matiz 15
        blob, _ = find_color_blob(frame, "vermelho", tolerance=5)
        self.assertIsNone(blob)
        blob, _ = find_color_blob(frame, "vermelho", tolerance=20)
        self.assertIsNotNone(blob)


class TestColorCalibration(unittest.TestCase):
    def test_sample_center_then_track_custom(self):
        # Objeto de uma cor fora dos presets (roxo) no centro.
        frame = frame_with()
        frame[80:160, 120:200] = (180, 0, 140)
        hsv = sample_center_color(frame)
        self.assertEqual(len(hsv), 3)
        self.assertGreater(hsv[1], 60)
        blob, _ = find_color_blob(frame, custom_hsv=hsv)
        self.assertIsNotNone(blob)
        self.assertAlmostEqual(blob.point[0], 0.5, delta=0.03)

    def test_sample_ignores_gray_background(self):
        frame = frame_with("amarelo", size=40)  # menor que a caixa central
        hsv = sample_center_color(frame)
        blob, _ = find_color_blob(frame_with("amarelo"), custom_hsv=hsv)
        self.assertIsNotNone(blob)


class TestColorAimTracker(unittest.TestCase):
    def test_hold_last_position_briefly_then_release(self):
        tracker = ColorAimTracker(color="azul", hold_s=0.25)
        point, held = tracker.update(frame_with("azul"), 0.0)
        self.assertIsNotNone(point)
        self.assertFalse(held)
        # Sumiu: segura a mira por um instante...
        point2, held = tracker.update(frame_with(), 0.15)
        self.assertEqual(point2, point)
        self.assertTrue(held)
        # ...mas não para sempre.
        point3, held = tracker.update(frame_with(), 0.5)
        self.assertIsNone(point3)
        self.assertFalse(held)
        # Voltou: mira de novo na posição nova.
        point4, held = tracker.update(frame_with("azul", cx=80), 0.6)
        self.assertAlmostEqual(point4[0], 80 / W, delta=0.02)
        self.assertFalse(held)


class TestObjectRecoil(unittest.TestCase):
    def test_flick_up_shoots_once_and_rearms(self):
        recoil = ObjectRecoil()
        self.assertFalse(recoil.update((0.5, 0.6), 0.0))
        self.assertTrue(recoil.update((0.5, 0.52), 0.05))   # flick
        self.assertFalse(recoil.update((0.5, 0.44), 0.10))  # continua
        self.assertFalse(recoil.update((0.5, 0.46), 0.30))  # voltou, rearma
        self.assertTrue(recoil.update((0.5, 0.38), 0.35))   # flick de novo

    def test_still_or_slow_never_shoots(self):
        recoil = ObjectRecoil()
        for i in range(60):
            self.assertFalse(recoil.update((0.5, 0.5), i / 30))
        self.assertFalse(recoil.update((0.5, 0.48), 2.5))  # sobe devagar

    def test_lost_object_resets(self):
        recoil = ObjectRecoil()
        recoil.update((0.5, 0.6), 0.0)
        self.assertFalse(recoil.update(None, 0.05))
        # Reaparece bem acima: sem histórico, não é flick.
        self.assertFalse(recoil.update((0.5, 0.3), 0.10))


class TestColorConfigCli(unittest.TestCase):
    def test_defaults_keep_hand_mode(self):
        cfg = Config()
        self.assertEqual(cfg.aim_mode, "hand")
        self.assertEqual(cfg.object_color, "vermelho")
        self.assertIsNone(cfg.color_hsv)

    def test_config_roundtrip_color(self):
        cfg = Config(aim_mode="color", object_color="verde",
                     color_tolerance=18, color_hsv=[60, 200, 180])
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg.save(path)
            loaded = Config.load(path)
        self.assertEqual(loaded.aim_mode, "color")
        self.assertEqual(loaded.object_color, "verde")
        self.assertEqual(loaded.color_tolerance, 18)
        self.assertEqual(loaded.color_hsv, [60, 200, 180])

    def test_cli_flags_parse(self):
        args = build_parser().parse_args(
            ["--aim-mode", "color", "--color", "azul",
             "--color-tolerance", "18", "--calibrate-color"])
        self.assertEqual(args.aim_mode, "color")
        self.assertEqual(args.color, "azul")
        self.assertEqual(args.color_tolerance, 18)
        self.assertTrue(args.calibrate_color)


if __name__ == "__main__":
    unittest.main()
