"""Testes do núcleo sem câmera: suavização, calibração e gestos.

Rodam com unittest (python -m unittest) e também com pytest.
Landmarks sintéticos no formato MediaPipe (21 pontos, x/y 0..1).
"""
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gesture_lightgun.calibration import Calibration
from gesture_lightgun.config import Config
from gesture_lightgun.gestures import (GestureConfig, GestureEvent,
                                       GestureMachine, hand_state,
                                       is_gun_hand, pinch_ratio)
from gesture_lightgun.smoothing import AimSmoother, OneEuroFilter


def make_hand(pinch=False, fist=False, thumbs_up=False, v_sign=False,
              gun=False, dy=0.0):
    """Mão sintética: pulso embaixo, dedos para cima (y menor = cima)."""
    lm = [(0.5, 0.8)] * 21
    lm[0] = (0.5, 0.8)                      # pulso
    lm[3] = (0.42, 0.62)                    # polegar (junta)
    lm[4] = (0.40, 0.55)                    # polegar (ponta)
    fingers = {5: (0.45, 0.60), 9: (0.50, 0.59),
               13: (0.55, 0.60), 17: (0.59, 0.62)}   # bases
    pips = {6: (0.45, 0.48), 10: (0.50, 0.46),
            14: (0.55, 0.48), 18: (0.59, 0.52)}
    tips_open = {8: (0.45, 0.38), 12: (0.50, 0.35),
                 16: (0.55, 0.39), 20: (0.59, 0.44)}
    tips_folded = {8: (0.45, 0.66), 12: (0.50, 0.65),
                   16: (0.55, 0.66), 20: (0.59, 0.67)}
    for i, p in {**fingers, **pips}.items():
        lm[i] = p
    folded = fist or thumbs_up
    for i in tips_open:
        lm[i] = tips_folded[i] if folded else tips_open[i]
    if v_sign:  # indicador+médio abertos, anelar+mínimo fechados
        lm[16], lm[20] = tips_folded[16], tips_folded[20]
    if thumbs_up:
        lm[3], lm[4] = (0.50, 0.60), (0.50, 0.44)
    if pinch:  # polegar encosta na ponta do indicador
        lm[4] = (0.46, 0.40)
    if gun:  # 👉 indicador estendido, resto dobrado, polegar-martelo
        lm[12], lm[16], lm[20] = (tips_folded[12], tips_folded[16],
                                  tips_folded[20])
        lm[3], lm[4] = (0.42, 0.58), (0.40, 0.50)
    return [(x, y + dy) for x, y in lm]


class TestSmoothing(unittest.TestCase):
    def test_constant_stays(self):
        f = OneEuroFilter()
        for i in range(10):
            self.assertAlmostEqual(f(0.5, i / 30), 0.5, places=6)

    def test_step_converges_without_overshoot(self):
        f = OneEuroFilter(min_cutoff=1.0, beta=0.02)
        f(0.0, 0.0)
        values = [f(1.0, i / 60) for i in range(1, 120)]
        self.assertTrue(all(0 <= v <= 1.0 for v in values))
        self.assertGreater(values[-1], 0.98)

    def test_fast_move_has_less_lag_than_slow_filter(self):
        fast = OneEuroFilter(min_cutoff=1.0, beta=0.5)
        slow = OneEuroFilter(min_cutoff=1.0, beta=0.0)
        for f in (fast, slow):
            f(0.0, 0.0)
        vf = [fast(1.0, i / 60) for i in range(1, 30)][-1]
        vs = [slow(1.0, i / 60) for i in range(1, 30)][-1]
        self.assertGreater(vf, vs)

    def test_deadzone_holds_still(self):
        s = AimSmoother(deadzone=0.01)
        first = s.update(0.500, 0.500, 0.0)
        for i in range(1, 30):
            self.assertEqual(s.update(0.501, 0.499, i / 60), first)

    def test_prediction_moves_ahead(self):
        plain = AimSmoother(deadzone=0.0, predict_ms=0)
        pred = AimSmoother(deadzone=0.0, predict_ms=50)
        for i in range(30):
            x = i * 0.01
            a = plain.update(x, 0.5, i / 60)
            b = pred.update(x, 0.5, i / 60)
        self.assertGreater(b[0], a[0])


class TestCalibration(unittest.TestCase):
    def test_corners_map_to_screen_corners(self):
        corners = [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)]
        cal = Calibration(corners)
        for cam, scr in zip(corners, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            u, v = cal.map(*cam)
            self.assertAlmostEqual(u, scr[0], places=6)
            self.assertAlmostEqual(v, scr[1], places=6)

    def test_center_maps_to_center(self):
        cal = Calibration([(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)])
        u, v = cal.map(0.5, 0.5)
        self.assertAlmostEqual(u, 0.5, places=6)
        self.assertAlmostEqual(v, 0.5, places=6)

    def test_trapezoid_perspective(self):
        # Caixa mais estreita em cima (câmera abaixo da TV, p.ex.)
        cal = Calibration([(0.3, 0.1), (0.7, 0.1), (0.9, 0.9), (0.1, 0.9)])
        u, v = cal.map(0.5, 0.5)
        self.assertAlmostEqual(u, 0.5, places=6)
        # Perspectiva: com o topo estreito, o meio geométrico da caixa
        # cai abaixo do meio da tela (a parte larga "pesa" mais).
        self.assertGreater(v, 0.5)

    def test_clamp_allows_slightly_offscreen(self):
        cal = Calibration([(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)])
        u, _ = cal.map(1.5, 0.5)
        self.assertAlmostEqual(u, 1.05, places=6)

    def test_save_load_roundtrip(self):
        cal = Calibration([(0.2, 0.15), (0.8, 0.15), (0.85, 0.85),
                           (0.15, 0.85)])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cal.json"
            cal.save(path)
            loaded = Calibration.load(path)
        self.assertEqual(loaded.camera_corners, cal.camera_corners)

    def test_degenerate_corners_raise(self):
        with self.assertRaises((ValueError, Exception)):
            Calibration([(0.5, 0.5)] * 4)


class TestGestures(unittest.TestCase):
    def test_pinch_ratio_small_when_pinched(self):
        self.assertLess(pinch_ratio(make_hand(pinch=True)), 0.32)
        self.assertGreater(pinch_ratio(make_hand()), 0.48)

    def test_pinch_fires_once_until_rearmed(self):
        g = GestureMachine()
        self.assertEqual(g.update(make_hand(), 0.0), [])
        self.assertEqual(g.update(make_hand(pinch=True), 0.1),
                         [GestureEvent.SHOOT])
        # Segurando a pinça não repete o tiro.
        self.assertEqual(g.update(make_hand(pinch=True), 0.5), [])
        # Abrir rearma; pinçar de novo atira (após o cooldown).
        g.update(make_hand(), 0.6)
        self.assertEqual(g.update(make_hand(pinch=True), 0.8),
                         [GestureEvent.SHOOT])

    def test_shoot_cooldown_blocks_double_fire(self):
        g = GestureMachine()
        g.update(make_hand(pinch=True), 0.0)
        g.update(make_hand(), 0.05)          # rearma rápido demais
        self.assertEqual(g.update(make_hand(pinch=True), 0.10), [])

    def test_swipe_down_open_hand_reloads(self):
        g = GestureMachine()
        g.update(make_hand(dy=0.0), 0.0)
        events = g.update(make_hand(dy=0.12), 0.05)  # desceu rápido
        self.assertIn(GestureEvent.RELOAD, events)

    def test_slow_move_does_not_reload(self):
        g = GestureMachine()
        g.update(make_hand(dy=0.0), 0.0)
        self.assertEqual(g.update(make_hand(dy=0.02), 0.5), [])

    def test_fist_hold_1s_clicks_once(self):
        # Padrão dos jogos: ✊ segurado 1s = clique, uma vez só.
        g = GestureMachine()
        self.assertEqual(g.update(make_hand(fist=True), 0.0), [])
        self.assertEqual(g.update(make_hand(fist=True), 0.9), [])
        self.assertEqual(g.update(make_hand(fist=True), 1.0),
                         [GestureEvent.CLICK])
        self.assertEqual(g.update(make_hand(fist=True), 2.5), [])

    def test_open_hand_still_never_clicks(self):
        # ✋ parada apontando nunca clica (reclamação do Rafael).
        g = GestureMachine()
        for i in range(151):  # 5 segundos parada
            self.assertEqual(g.update(make_hand(), i / 30), [])

    def test_opening_hand_cancels_fist_click(self):
        g = GestureMachine()
        g.update(make_hand(fist=True), 0.0)
        g.update(make_hand(fist=True), 0.8)
        g.update(make_hand(), 0.9)            # abriu: cancela
        self.assertEqual(g.update(make_hand(fist=True), 1.0), [])
        self.assertEqual(g.update(make_hand(fist=True), 1.9), [])
        self.assertEqual(g.update(make_hand(fist=True), 2.0),
                         [GestureEvent.CLICK])

    def test_fist_raised_high_goes_back(self):
        # ✊⬆ punho levantado pra cima segurado = voltar (Esc).
        g = GestureMachine()
        self.assertEqual(g.update(make_hand(fist=True, dy=-0.35), 0.0), [])
        self.assertEqual(g.update(make_hand(fist=True, dy=-0.35), 1.0),
                         [GestureEvent.BACK])

    def test_fist_progress_for_preview_ring(self):
        g = GestureMachine()
        g.update(make_hand(fist=True), 0.0)
        g.update(make_hand(fist=True), 0.5)
        kind, frac = g.hold_progress()
        self.assertIs(kind, GestureEvent.CLICK)
        self.assertAlmostEqual(frac, 0.5, places=6)
        self.assertEqual(hand_state(make_hand(fist=True)), "fist")
        self.assertEqual(hand_state(make_hand()), "open")

    def test_fist_mode_all_disables_pinch(self):
        g = GestureMachine(GestureConfig(fist_mode="all"))
        self.assertEqual(g.update(make_hand(pinch=True), 0.0), [])
        g.update(make_hand(fist=True), 0.1)
        self.assertEqual(g.update(make_hand(fist=True), 1.1),
                         [GestureEvent.CLICK])

    def test_thumbs_up_start_and_v_coin(self):
        g = GestureMachine()
        g.update(make_hand(thumbs_up=True), 0.0)
        self.assertEqual(g.update(make_hand(thumbs_up=True), 0.8),
                         [GestureEvent.START])
        g2 = GestureMachine()
        g2.update(make_hand(v_sign=True), 0.0)
        self.assertEqual(g2.update(make_hand(v_sign=True), 0.8),
                         [GestureEvent.COIN])

    def test_no_hand_resets_hold(self):
        g = GestureMachine()
        g.update(make_hand(fist=True), 0.0)
        g.update(None, 0.4)
        # Voltou a mão: a contagem recomeça, não dispara na hora.
        self.assertEqual(g.update(make_hand(fist=True), 1.2), [])

    def test_gun_hand_detected_only_in_gun_shape(self):
        self.assertTrue(is_gun_hand(make_hand(gun=True)))
        self.assertEqual(hand_state(make_hand(gun=True)), "gun")
        for kwargs in ({}, {"fist": True}, {"v_sign": True},
                       {"thumbs_up": True}, {"pinch": True}):
            self.assertFalse(is_gun_hand(make_hand(**kwargs)), kwargs)

    def test_recoil_flick_up_shoots_once_and_rearms(self):
        g = GestureMachine()
        self.assertEqual(g.update(make_hand(gun=True), 0.0), [])
        # Flick rápido pra cima = recuo, tiro imediato.
        self.assertEqual(g.update(make_hand(gun=True, dy=-0.08), 0.05),
                         [GestureEvent.SHOOT])
        # Continuando a subir não repete (desarmado).
        self.assertEqual(g.update(make_hand(gun=True, dy=-0.16), 0.10), [])
        # Voltou pra posição de mira (parou) = rearma; flick de novo atira.
        g.update(make_hand(gun=True, dy=-0.14), 0.30)
        self.assertEqual(g.update(make_hand(gun=True, dy=-0.22), 0.35),
                         [GestureEvent.SHOOT])

    def test_gun_hand_still_or_slow_never_shoots(self):
        g = GestureMachine()
        for i in range(151):  # 5s mirando parada
            self.assertEqual(g.update(make_hand(gun=True), i / 30), [])
        # Subindo devagar (mirando pra cima) também não atira.
        self.assertEqual(g.update(make_hand(gun=True, dy=-0.02), 5.5), [])

    def test_open_hand_flick_up_does_not_shoot(self):
        g = GestureMachine()
        g.update(make_hand(), 0.0)
        self.assertEqual(g.update(make_hand(dy=-0.10), 0.05), [])

    def test_shoot_modes(self):
        # pinch: recuo desligado, pinça atira.
        g = GestureMachine(GestureConfig(shoot_mode="pinch"))
        g.update(make_hand(gun=True), 0.0)
        self.assertEqual(g.update(make_hand(gun=True, dy=-0.08), 0.05), [])
        g2 = GestureMachine(GestureConfig(shoot_mode="pinch"))
        self.assertEqual(g2.update(make_hand(pinch=True), 0.0),
                         [GestureEvent.SHOOT])
        # recoil: pinça desligada, flick atira.
        g3 = GestureMachine(GestureConfig(shoot_mode="recoil"))
        self.assertEqual(g3.update(make_hand(pinch=True), 0.0), [])
        g3.update(make_hand(gun=True), 0.1)
        self.assertEqual(g3.update(make_hand(gun=True, dy=-0.08), 0.15),
                         [GestureEvent.SHOOT])

    def test_open_hand_still_no_events(self):
        g = GestureMachine()
        for i in range(30):
            self.assertEqual(g.update(make_hand(), i / 30), [])


class TestConfig(unittest.TestCase):
    def test_roundtrip(self):
        cfg = Config(camera=2, aim_point="palm")
        cfg.gestures.pinch_on = 0.25
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg.save(path)
            loaded = Config.load(path)
        self.assertEqual(loaded.camera, 2)
        self.assertEqual(loaded.aim_point, "palm")
        self.assertEqual(loaded.gestures.pinch_on, 0.25)


if __name__ == "__main__":
    unittest.main()
