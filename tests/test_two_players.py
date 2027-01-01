"""Testes do modo 2 jogadores (players=2), sem câmera.

Identidade: calibração em sequência P1 -> P2, cada um no seu lado,
atribuição exclusiva (uma detecção nunca é dos dois), cruzar com
lados diferentes segue o lado, cruzar com a mesma mão segue a
continuidade. Mais config/CLI/teclas do P2 e a histerese
abrir/fechar com memória da zona morta.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from gesture_lightgun.app import _dispatch_p2
from gesture_lightgun.cli import build_parser
from gesture_lightgun.config import Config
from gesture_lightgun.gestures import (GestureConfig, GestureEvent,
                                       GestureMachine)
from gesture_lightgun.hand_lock import HandObservation
from gesture_lightgun.keys import (linux_key_name, normalize_key,
                                   windows_vk)
from gesture_lightgun.players import TwoPlayerHandLock
from gesture_lightgun.setup_ui import players_note_text
from test_core import make_hand


def hand_at(x, y=0.45, side="right", fist=True, score=0.95):
    """Mão com a palma em (x, y); y=0.29 é levantada p/ calibrar."""
    lm = [(px + x - 0.5, py + y - 0.59)
          for px, py in make_hand(fist=fist)]
    return HandObservation(lm, side, score)


def calibrate_both(lock=None, p1_side="right", p2_side="left"):
    """P1 trava à esquerda, depois P2 à direita. Devolve (lock, t)."""
    lock = lock or TwoPlayerHandLock()
    p1 = hand_at(0.25, 0.29, p1_side)
    result = lock.update([p1], 0.0)
    assert result.phase == "waiting_p1" and result.hands[0] is None
    result = lock.update([p1], 0.35)
    assert result.just_locked == (True, False), result
    assert result.phase == "waiting_p2"
    p2 = hand_at(0.75, 0.29, p2_side)
    result = lock.update([p1, p2], 0.4)
    assert result.hands[1] is None  # P2 ainda segurando p/ travar
    result = lock.update([p2, p1], 0.75)  # ordem não importa
    assert result.just_locked == (False, True), result
    assert result.phase == "playing"
    assert result.hands[0].palm[0] == 0.25
    assert result.hands[1].palm[0] == 0.75
    return lock, 0.75


class TestCalibrationSequence(unittest.TestCase):
    def test_p1_locks_first_then_p2_banner_and_phase(self):
        lock = TwoPlayerHandLock()
        result = lock.update([], 0.0)
        self.assertEqual(result.phase, "waiting_p1")
        self.assertIn("P1 (ESQUERDA)", result.banner())
        lock, _ = calibrate_both(lock)
        result = lock.update([hand_at(0.25), hand_at(0.75, side="left")],
                             0.8)
        self.assertEqual(result.phase, "playing")
        self.assertIsNone(result.banner())

    def test_home_half_wins_even_if_other_hand_higher(self):
        # Os dois levantam juntos: P2 mais alto, mas P1 trava a mão
        # da metade dele (esquerda), não a do P2.
        lock = TwoPlayerHandLock()
        p1 = hand_at(0.25, 0.40, "right")
        p2 = hand_at(0.75, 0.20, "left")
        lock.update([p2, p1], 0.0)
        result = lock.update([p2, p1], 0.35)
        self.assertTrue(result.just_locked[0])
        self.assertEqual(result.hands[0].palm[0], 0.25)
        self.assertEqual(result.sides[0], "right")

    def test_p2_never_locks_p1_hand(self):
        lock = TwoPlayerHandLock()
        p1 = hand_at(0.25, 0.29, "right")
        lock.update([p1], 0.0)
        lock.update([p1], 0.35)
        # Só a mão do P1 levantada: P2 continua esperando.
        for t in (0.4, 0.8, 1.5):
            result = lock.update([p1], t)
            self.assertEqual(result.phase, "waiting_p2")
            self.assertIsNone(result.hands[1])
            self.assertIsNotNone(result.hands[0])

    def test_main_hand_preference_applies_to_p1_only(self):
        lock = TwoPlayerHandLock("direita")
        left = hand_at(0.25, 0.29, "left")
        for t in (0.0, 0.4, 1.0):
            result = lock.update([left], t)
            self.assertEqual(result.phase, "waiting_p1")
        right = hand_at(0.25, 0.29, "right")
        lock.update([right], 1.1)
        result = lock.update([right], 1.45)
        self.assertTrue(result.just_locked[0])
        # P2 é auto: a esquerda dele trava normalmente.
        p2 = hand_at(0.75, 0.29, "left")
        lock.update([right, p2], 1.5)
        result = lock.update([right, p2], 1.85)
        self.assertTrue(result.just_locked[1])
        self.assertEqual(result.sides, ("right", "left"))

    def test_recalibrate_restarts_sequence(self):
        lock, t = calibrate_both()
        lock.recalibrate()
        result = lock.update([hand_at(0.75, 0.29, "left")], t + 0.1)
        self.assertEqual(result.phase, "waiting_p1")
        self.assertEqual(result.hands, (None, None))


class TestIdentityWhilePlaying(unittest.TestCase):
    def test_crossing_with_opposite_sides_follows_side(self):
        lock, t = calibrate_both()  # P1 direita, P2 esquerda
        for i in range(1, 21):
            frac = i / 20
            p1 = hand_at(0.25 + 0.5 * frac, 0.45, "right")
            p2 = hand_at(0.75 - 0.5 * frac, 0.45, "left")
            hands = [p1, p2] if i % 2 else [p2, p1]
            result = lock.update(hands, t + i / 30)
            self.assertAlmostEqual(result.hands[0].palm[0],
                                   0.25 + 0.5 * frac, places=6)
            self.assertAlmostEqual(result.hands[1].palm[0],
                                   0.75 - 0.5 * frac, places=6)

    def test_crossing_both_right_hands_follows_continuity(self):
        # Os dois com a direita: o rótulo não separa; a trajetória
        # (posição prevista pela velocidade) mantém quem é quem.
        lock, t = calibrate_both(p1_side="right", p2_side="right")
        for i in range(1, 31):
            frac = i / 30
            p1 = hand_at(0.25 + 0.5 * frac, 0.45, "right")
            p2 = hand_at(0.75 - 0.5 * frac, 0.45, "right")
            result = lock.update([p2, p1], t + i / 30)
            self.assertAlmostEqual(result.hands[0].palm[0],
                                   0.25 + 0.5 * frac, places=6)
            self.assertAlmostEqual(result.hands[1].palm[0],
                                   0.75 - 0.5 * frac, places=6)

    def test_one_hand_never_belongs_to_both(self):
        lock, t = calibrate_both(p1_side="right", p2_side="right")
        # P1 some; sobra só a mão do P2 (mesmo lado, perto dele):
        # P1 espera a dele, não rouba a do P2.
        for dt in (0.1, 0.5, 2.0):
            result = lock.update([hand_at(0.75, 0.45, "right")], t + dt)
            self.assertIsNone(result.hands[0])
            self.assertEqual(result.states[0], "lost")
            self.assertIsNotNone(result.hands[1])

    def test_lost_player_reacquires_same_side_elsewhere(self):
        lock, t = calibrate_both()  # P2 = esquerda
        p1 = hand_at(0.25, 0.45, "right")
        result = lock.update([p1], t + 0.1)
        self.assertEqual(result.states[1], "lost")
        # P2 reaparece do outro lado do quadro (cruzou): o lado
        # travado diz que é ele; P1 continua com a mão dele.
        p2_back = hand_at(0.15, 0.50, "left")
        result = lock.update([p2_back, p1], t + 1.0)
        self.assertTrue(result.just_reacquired[1])
        self.assertAlmostEqual(result.hands[1].palm[0], 0.15, places=6)
        self.assertAlmostEqual(result.hands[0].palm[0], 0.25, places=6)

    def test_each_player_shoots_with_own_hand(self):
        # Integração trava+gestos do jeito que o app liga: uma
        # GestureMachine por jogador, sem "outra mão" em 2P.
        lock, t = calibrate_both()
        g1, g2 = GestureMachine(), GestureMachine()
        p1_fist = hand_at(0.25, 0.45, "right", fist=True)
        p2_fist = hand_at(0.75, 0.45, "left", fist=True)
        result = lock.update([p1_fist, p2_fist], t + 0.1)
        self.assertEqual(g1.update(result.hands[0].landmarks, t + 0.1),
                         [])
        self.assertEqual(g2.update(result.hands[1].landmarks, t + 0.1),
                         [])
        # P2 abre: só o P2 atira. P1 abre depois: só o P1.
        p2_open = hand_at(0.75, 0.45, "left", fist=False)
        result = lock.update([p1_fist, p2_open], t + 0.3)
        self.assertEqual(g1.update(result.hands[0].landmarks, t + 0.3),
                         [])
        self.assertEqual(g2.update(result.hands[1].landmarks, t + 0.3),
                         [GestureEvent.SHOOT])
        p1_open = hand_at(0.25, 0.45, "right", fist=False)
        result = lock.update([p1_open, p2_open], t + 0.6)
        self.assertEqual(g1.update(result.hands[0].landmarks, t + 0.6),
                         [GestureEvent.SHOOT])
        self.assertEqual(g2.update(result.hands[1].landmarks, t + 0.6),
                         [])


class TestConfigCliKeys(unittest.TestCase):
    def test_defaults_keep_one_player(self):
        cfg = Config()
        self.assertEqual(cfg.players, 1)
        self.assertEqual(
            (cfg.p2_shoot_key, cfg.p2_reload_key,
             cfg.p2_start_key, cfg.p2_coin_key),
            ("x", "z", "2", "6"))

    def test_players_and_keys_validation(self):
        self.assertEqual(Config(players=2).players, 2)
        self.assertEqual(Config(players="2").players, 2)
        self.assertEqual(Config(p2_shoot_key="F9").p2_shoot_key, "f9")
        for kwargs in ({"players": 3}, {"players": 0},
                       {"players": "dois"}, {"p2_shoot_key": "ctrl"},
                       {"p2_coin_key": ""}):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                Config(**kwargs)

    def test_roundtrip_two_players(self):
        cfg = Config(players=2, p2_shoot_key="k")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg.save(path)
            loaded = Config.load(path)
        self.assertEqual(loaded.players, 2)
        self.assertEqual(loaded.p2_shoot_key, "k")

    def test_cli_players_and_p2_keys(self):
        args = build_parser().parse_args(
            ["--players", "2", "--p2-shoot-key", "f9",
             "--p2-start-key", "2", "--p2-coin-key", "6"])
        self.assertEqual(args.players, 2)
        self.assertEqual(args.p2_shoot_key, "f9")
        help_text = build_parser().format_help()
        self.assertIn("2º dispositivo", help_text)
        self.assertIn("NÃO cria a 2ª gun", help_text)

    def test_key_translation(self):
        self.assertEqual(normalize_key(" X "), "x")
        self.assertEqual(windows_vk("x"), ord("X"))
        self.assertEqual(windows_vk("6"), ord("6"))
        self.assertEqual(windows_vk("esc"), 0x1B)
        self.assertEqual(windows_vk("f12"), 0x7B)
        self.assertEqual(linux_key_name("x"), "KEY_X")
        self.assertEqual(linux_key_name("enter"), "KEY_ENTER")
        with self.assertRaises(ValueError):
            normalize_key("shift")

    def test_dispatch_p2_is_keys_only_never_click(self):
        class FakeOut:
            def __init__(self):
                self.keys = []

            def key(self, key):
                self.keys.append(key)

            def click(self, button="left"):
                raise AssertionError("P2 não clica: cursor é do P1")

            def move(self, x, y):
                raise AssertionError("P2 não move o mouse")

        out = FakeOut()
        cfg = Config(players=2, p2_shoot_key="k")
        for event in (GestureEvent.SHOOT, GestureEvent.RELOAD,
                      GestureEvent.START, GestureEvent.COIN,
                      GestureEvent.CLICK):
            _dispatch_p2(event, cfg, out)
        self.assertEqual(out.keys, ["k", "z", "2", "6", "k"])

    def test_setup_note_declares_limit(self):
        note = players_note_text(Config(players=2))
        self.assertIn("2º dispositivo", note)
        self.assertIn("não cria a 2ª gun", note)
        self.assertIn("cruzar as mãos pode trocar", note)
        self.assertIn("1 jogador", players_note_text(Config()))


def hand_with_fingers(n_open):
    """Mão com exatamente n_open dedos estendidos (0..4)."""
    lm = make_hand(fist=True)
    open_tips = {8: (0.45, 0.38), 12: (0.50, 0.35),
                 16: (0.55, 0.39), 20: (0.59, 0.44)}
    for tip in list(open_tips)[:n_open]:
        lm[tip] = open_tips[tip]
    return lm


class TestOpenCloseHysteresis(unittest.TestCase):
    def test_dead_zone_preserves_state(self):
        g = GestureMachine()
        # Punho -> 2 dedos (zona morta) -> aberta: atira.
        self.assertEqual(g.update(hand_with_fingers(0), 0.0), [])
        self.assertEqual(g.update(hand_with_fingers(2), 0.1), [])
        self.assertEqual(g.update(hand_with_fingers(4), 0.2),
                         [GestureEvent.SHOOT])
        # Tremida aberta -> 2 dedos -> aberta: não repete.
        self.assertEqual(g.update(hand_with_fingers(2), 0.5), [])
        self.assertEqual(g.update(hand_with_fingers(4), 0.6), [])
        # Fechar pela metade (2 dedos) não rearma p/ novo tiro...
        self.assertEqual(g.update(hand_with_fingers(2), 0.7), [])
        self.assertEqual(g.update(hand_with_fingers(3), 0.8), [])
        # ...só punho de verdade (0 dedos) rearma.
        self.assertEqual(g.update(hand_with_fingers(0), 0.9), [])
        self.assertEqual(g.update(hand_with_fingers(3), 1.1),
                         [GestureEvent.SHOOT])

    def test_thresholds_must_have_gap(self):
        GestureConfig(open_min_fingers=3, fist_max_fingers=0)
        GestureConfig(open_min_fingers=4, fist_max_fingers=1)
        for kwargs in ({"open_min_fingers": 2, "fist_max_fingers": 2},
                       {"open_min_fingers": 5},
                       {"fist_max_fingers": -1}):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                GestureConfig(**kwargs)


if __name__ == "__main__":
    unittest.main()
