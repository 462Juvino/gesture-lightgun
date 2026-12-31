"""Testes da trava da mão principal (v0.7), sem câmera.

Cenários que quebravam na v0.6 (valia hands[0]): cruzar as mãos,
a mão da mira sumir e a outra aparecer perto, outra mão colada na
mira. A outra mão só recarrega/pausa; mira e menu são da travada.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from gesture_lightgun.cli import build_parser
from gesture_lightgun.config import Config
from gesture_lightgun.gestures import (GestureConfig, GestureEvent,
                                       GestureMachine)
from gesture_lightgun.hand_lock import (HandObservation, MainHandLock,
                                        anatomical_side,
                                        normalize_preferred)
from test_core import make_hand


def shift(lm, dx=0.0, dy=0.0):
    return [(x + dx, y + dy) for x, y in lm]


def obs(lm, side=None, score=0.95):
    return HandObservation(lm, side, score)


def raised(side="right", dx=0.0, fist=False):
    """Mão levantada (palma y=0.29) p/ calibração inicial."""
    return obs(shift(make_hand(fist=fist), dx, -0.30), side)


def lock_right(lock=None):
    """Trava a direita levantada em x~0.5 e devolve (lock, resultado)."""
    lock = lock or MainHandLock()
    result = lock.update([raised("right")], 0.0)
    assert result.state == "waiting" and result.main is None
    result = lock.update([raised("right")], 0.35)
    assert result.just_locked and result.side == "right"
    return lock, result


class TestInitialCalibration(unittest.TestCase):
    def test_raise_and_hold_locks_brief_raise_does_not(self):
        lock = MainHandLock()
        # Mão baixa (palma y=0.59) não trava; sem mão também não.
        low = obs(shift(make_hand(), 0, 0.0), "right")
        self.assertEqual(lock.update([low], 0.0).state, "waiting")
        self.assertEqual(lock.update([], 0.1).state, "waiting")
        # Levantou mas baixou antes de segurar: não trava.
        lock.update([raised("right")], 0.2)
        self.assertEqual(lock.update([], 0.3).state, "waiting")
        lock.update([raised("right")], 0.4)
        result = lock.update([raised("right")], 0.75)
        self.assertTrue(result.just_locked)
        self.assertEqual(result.side, "right")

    def test_preferred_side_only_that_hand_locks(self):
        lock = MainHandLock("esquerda")
        # Direita levantada sozinha, segurada: nunca trava.
        for t in (0.0, 0.4, 1.0):
            result = lock.update([raised("right", dx=-0.2)], t)
            self.assertEqual(result.state, "waiting")
            self.assertIsNone(result.main)
        # Esquerda entra (mesmo mais baixa que a direita): trava ela.
        both = [raised("right", dx=-0.2),
                obs(shift(make_hand(), 0.2, -0.22), "left")]
        lock.update(both, 1.1)
        result = lock.update(both, 1.5)
        self.assertTrue(result.just_locked)
        self.assertEqual(result.side, "left")
        self.assertIsNotNone(result.other)  # direita vira a "outra"

    def test_auto_both_raised_same_height_waits(self):
        lock = MainHandLock()
        both = [raised("right", dx=-0.2), raised("left", dx=0.2)]
        for t in (0.0, 0.4, 1.0):
            self.assertEqual(lock.update(both, t).state, "waiting")
        # Uma se destaca (sobe mais): trava essa.
        both[1] = obs(shift(make_hand(), 0.2, -0.42), "left")
        lock.update(both, 1.1)
        result = lock.update(both, 1.5)
        self.assertTrue(result.just_locked)
        self.assertEqual(result.side, "left")


class TestNeverSteals(unittest.TestCase):
    def test_crossing_hands_main_follows_locked_side(self):
        lock, _ = lock_right()
        # Direita (mira) vai da esquerda p/ direita; esquerda cruza
        # ao contrário. Ordem da lista alterna (MediaPipe não garante).
        for i in range(1, 21):
            frac = i / 20
            right = obs(shift(make_hand(fist=True),
                              -0.3 + 0.6 * frac, -0.1), "right")
            left = obs(shift(make_hand(), 0.3 - 0.6 * frac, -0.1),
                       "left")
            hands = [right, left] if i % 2 else [left, right]
            result = lock.update(hands, 0.35 + i / 30)
            self.assertEqual(result.state, "locked")
            self.assertAlmostEqual(result.main.palm[0],
                                   0.2 + 0.6 * frac, places=6)
            self.assertAlmostEqual(result.other.palm[0],
                                   0.8 - 0.6 * frac, places=6)

    def test_main_disappears_other_near_never_steals_then_reacquires(self):
        lock, _ = lock_right()
        # Mira some; a esquerda ocupa EXATAMENTE o lugar dela e fica.
        squatter = obs(shift(make_hand(), 0.0, -0.30), "left")
        for t in (0.5, 1.0, 3.0, 10.0):
            result = lock.update([squatter], t)
            self.assertEqual(result.state, "lost")
            self.assertIsNone(result.main)
            self.assertIsNone(result.other)  # sozinha não faz nada
        # A mesma (direita) reaparece em outro lugar: retoma dela.
        back = obs(shift(make_hand(fist=True), 0.35, 0.05), "right")
        result = lock.update([squatter, back], 10.1)
        self.assertEqual(result.state, "locked")
        self.assertTrue(result.just_reacquired)
        self.assertAlmostEqual(result.main.palm[0], 0.85, places=6)
        self.assertAlmostEqual(result.other.palm[0], 0.50, places=6)

    def test_other_close_to_aim_does_not_steal(self):
        lock, _ = lock_right()
        # Principal anda p/ direita; outra fica colada onde ela estava.
        main = obs(shift(make_hand(fist=True), 0.25, -0.1), "right")
        other = obs(shift(make_hand(), 0.02, -0.28), "left")
        result = lock.update([other, main], 0.4)
        self.assertAlmostEqual(result.main.palm[0], 0.75, places=6)
        self.assertAlmostEqual(result.other.palm[0], 0.52, places=6)

    def test_low_score_side_is_unknown_continuity_only(self):
        lock, _ = lock_right()
        # Rótulo "left" sem confiança, perto da mira: continuidade aceita
        # (é a principal com rótulo ruim, não a outra mão).
        near = obs(shift(make_hand(fist=True), 0.05, -0.28), "left",
                   score=0.4)
        result = lock.update([near], 0.4)
        self.assertEqual(result.state, "locked")
        # Sem lado e longe: não aceita (espera a mesma).
        far = obs(shift(make_hand(), -0.4, 0.1), None)
        result = lock.update([far], 0.45)
        self.assertEqual(result.state, "lost")
        self.assertIsNone(result.main)

    def test_unlabeled_lock_follows_continuity_through_crossing(self):
        lock = MainHandLock()
        lock.update([obs(shift(make_hand(), -0.3, -0.3))], 0.0)
        result = lock.update([obs(shift(make_hand(), -0.3, -0.3))], 0.35)
        self.assertTrue(result.just_locked)
        self.assertIsNone(result.side)
        # Duas mãos sem rótulo cruzando: segue a trajetória prevista.
        for i in range(1, 21):
            frac = i / 20
            mine = obs(shift(make_hand(), -0.3 + 0.6 * frac, -0.3))
            other = obs(shift(make_hand(), 0.3 - 0.6 * frac, -0.05))
            result = lock.update([other, mine], 0.35 + i / 30)
            self.assertAlmostEqual(result.main.palm[0],
                                   0.2 + 0.6 * frac, places=6)


class TestRecalibrateAndConfig(unittest.TestCase):
    def test_recalibrate_switches_hand(self):
        lock, _ = lock_right()
        lock.recalibrate()
        self.assertEqual(lock.state, "waiting")
        lock.update([raised("left", dx=0.2)], 1.0)
        result = lock.update([raised("left", dx=0.2)], 1.4)
        self.assertTrue(result.just_locked)
        self.assertEqual(result.side, "left")
        # Agora a direita é a outra: não rouba.
        result = lock.update([raised("right", dx=-0.2)], 1.5)
        self.assertEqual(result.state, "lost")
        self.assertIsNone(result.main)

    def test_config_and_cli_main_hand(self):
        self.assertEqual(Config(main_hand="direita").main_hand, "right")
        self.assertEqual(Config(main_hand="left").main_hand, "left")
        self.assertEqual(Config().main_hand, "auto")
        with self.assertRaises(ValueError):
            Config(main_hand="meio")
        args = build_parser().parse_args(["--main-hand", "esquerda"])
        self.assertEqual(normalize_preferred(args.main_hand), "left")

    def test_anatomical_side_mirror(self):
        # Teste real Rafael: câmera espelhada, levantou a DIREITA e o
        # MediaPipe falou "left" -> inverte p/ o usuário.
        self.assertEqual(anatomical_side("Left", mirrored=True), "right")
        self.assertEqual(anatomical_side("Right", mirrored=True), "left")
        self.assertEqual(anatomical_side("Right", mirrored=False),
                         "right")
        self.assertIsNone(anatomical_side(None, mirrored=True))

    def test_reacquired_log_debounce_flicker_vs_real(self):
        lock, _ = lock_right()
        # Piscou: some 0,1s e volta várias vezes -> nunca "voltou".
        t = 0.4
        for _ in range(5):
            result = lock.update([], t)
            self.assertEqual(result.state, "lost")
            result = lock.update([raised("right")], t + 0.1)
            self.assertEqual(result.state, "locked")
            self.assertFalse(result.just_reacquired)
            t += 0.3
        # Sumiu de verdade (>0,5s): volta uma vez, loga uma vez.
        lock.update([], t)
        result = lock.update([raised("right")], t + 2.0)
        self.assertTrue(result.just_reacquired)
        result = lock.update([raised("right")], t + 2.1)
        self.assertFalse(result.just_reacquired)


class TestGesturesWithLockedHand(unittest.TestCase):
    """Integração trava+gestos do jeito que o app liga os dois."""

    def _step(self, lock, gestures, hands, t):
        result = lock.update(hands, t)
        main = result.main.landmarks if result.main else None
        other = result.other.landmarks if result.other else None
        return result, gestures.update(main, t, other)

    def test_fist_aims_open_shoots_other_only_reloads(self):
        lock, _ = lock_right()
        g = GestureMachine()
        fist = obs(shift(make_hand(fist=True), 0, -0.1), "right")
        far_other = obs(shift(make_hand(), 0.4, -0.1), "left")
        _, events = self._step(lock, g, [far_other, fist], 0.4)
        self.assertEqual(events, [])  # punho mirando
        # Outra abre/fecha sozinha: não atira.
        _, events = self._step(
            lock, g, [obs(shift(make_hand(fist=True), 0.4, -0.1),
                          "left"), fist], 0.5)
        self.assertEqual(events, [])
        # Outra encosta no punho: recarga (papel dela).
        near_other = obs(shift(make_hand(), 0.1, -0.1), "left")
        self._step(lock, g, [near_other, fist], 0.6)
        _, events = self._step(lock, g, [near_other, fist], 0.75)
        self.assertEqual(events, [GestureEvent.RELOAD])
        # Principal abriu: atira.
        opened = obs(shift(make_hand(), 0, -0.1), "right")
        _, events = self._step(lock, g, [far_other, opened], 1.0)
        self.assertEqual(events, [GestureEvent.SHOOT])

    def test_menu_click_only_from_main_hand(self):
        lock, _ = lock_right()
        g = GestureMachine(GestureConfig(context="menu"))
        main_open = obs(shift(make_hand(), 0, -0.1), "right")
        other_open = obs(shift(make_hand(), 0.35, -0.1), "left")
        self._step(lock, g, [other_open, main_open], 0.4)
        self._step(lock, g, [other_open, main_open], 0.7)  # armou
        # Outra fecha: nada. Principal fecha: clique.
        other_fist = obs(shift(make_hand(fist=True), 0.35, -0.1), "left")
        _, events = self._step(lock, g, [other_fist, main_open], 0.8)
        self.assertEqual(events, [])
        main_fist = obs(shift(make_hand(fist=True), 0, -0.1), "right")
        self._step(lock, g, [other_open, main_fist], 0.9)
        _, events = self._step(lock, g, [other_open, main_fist], 1.3)
        self.assertEqual(events, [GestureEvent.CLICK])

    def test_pause_chest_with_both_and_lost_hand_no_gestures(self):
        lock, _ = lock_right()
        g = GestureMachine()
        # 🙏 duas abertas juntas no peito (principal + outra).
        main = obs(make_hand(), "right")
        other = obs(shift(make_hand(), 0.08, 0), "left")
        self._step(lock, g, [other, main], 0.4)
        _, events = self._step(lock, g, [other, main], 3.0)
        self.assertEqual(events, [GestureEvent.PAUSE])
        # Principal some: outra fazendo punho->abrir não atira nada.
        g2 = GestureMachine()
        fist = obs(shift(make_hand(fist=True), 0, -0.1), "right")
        self._step(lock, g2, [fist], 3.1)
        other_fist = obs(shift(make_hand(fist=True), 0, -0.1), "left")
        result, events = self._step(lock, g2, [other_fist], 3.2)
        self.assertEqual(result.state, "lost")
        other_open = obs(shift(make_hand(), 0, -0.1), "left")
        _, events = self._step(lock, g2, [other_open], 3.4)
        self.assertEqual(events, [])
        # Mesma mão volta já aberta: não atira sozinha (sem punho antes).
        # Sumiu só 0,4s (< debounce): retoma sem logar "voltou".
        back_open = obs(shift(make_hand(), 0.2, -0.1), "right")
        result, events = self._step(lock, g2, [back_open], 3.6)
        self.assertEqual(result.state, "locked")
        self.assertFalse(result.just_reacquired)
        self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main()
