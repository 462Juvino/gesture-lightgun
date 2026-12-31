"""Testes do menu de ajuda (v0.10): mão aberta p/ cima 0,7s.

Abre/fecha o overlay de gestos sem confundir com tiro (punho->abrir
na mira), pausa (mãos juntas no peito) nem recarga (outra mão no
punho). Sem câmera, landmarks sintéticos.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from gesture_lightgun.gestures import HelpMenuToggle
from test_core import make_hand


def shift(lm, dx=0.0, dy=0.0):
    return [(x + dx, y + dy) for x, y in lm]


def open_high(dx=0.0):
    """Mão aberta alta (palma y=0.24)."""
    return shift(make_hand(), dx, -0.35)


def open_low(dx=0.0):
    """Mão aberta baixa/no peito (palma y=0.59)."""
    return shift(make_hand(), dx, 0.0)


def fist_high(dx=0.0):
    return shift(make_hand(fist=True), dx, -0.35)


class TestHelpMenuToggle(unittest.TestCase):
    def test_open_high_hold_07s_opens_repeat_closes(self):
        h = HelpMenuToggle()
        self.assertFalse(h.update(open_low(), 0.0))
        self.assertFalse(h.update(open_high(), 0.2))
        self.assertFalse(h.update(open_high(), 0.8))   # ainda segurando
        self.assertTrue(h.update(open_high(), 0.95))   # 0,7s: abriu
        self.assertTrue(h.visible)
        # Segurar aberto alto não fica alternando.
        self.assertFalse(h.update(open_high(), 3.0))
        self.assertTrue(h.visible)
        # Baixou (rearma), levantou aberta de novo 0,7s: fechou.
        self.assertFalse(h.update(open_low(), 3.2))
        self.assertFalse(h.update(open_high(), 3.4))
        self.assertTrue(h.update(open_high(), 4.15))
        self.assertFalse(h.visible)

    def test_brief_raise_does_not_open(self):
        h = HelpMenuToggle()
        h.update(open_low(), 0.0)
        h.update(open_high(), 0.2)
        h.update(open_low(), 0.7)          # baixou antes de 0,7s
        self.assertFalse(h.update(open_high(), 0.9))
        self.assertFalse(h.visible)

    def test_shoot_opening_high_does_not_open_help(self):
        # Punho mirando alto -> abriu = tiro; segurar aberto não ajuda.
        h = HelpMenuToggle()
        self.assertFalse(h.update(fist_high(), 0.0))
        self.assertFalse(h.update(open_high(), 0.2))   # tiro
        self.assertFalse(h.update(open_high(), 1.5))
        self.assertFalse(h.visible)
        # Baixou aberta e levantou aberta: agora sim abre.
        h.update(open_low(), 1.7)
        h.update(open_high(), 1.9)
        self.assertTrue(h.update(open_high(), 2.65))
        self.assertTrue(h.visible)

    def test_open_rising_already_open_and_low_threshold(self):
        # Abriu embaixo (tiro) e subiu JÁ aberta: conta p/ ajuda,
        # e nem precisa levantar muito (palma y=0.40 já vale).
        h = HelpMenuToggle()
        h.update(shift(make_hand(fist=True), 0, 0.0), 0.0)
        h.update(shift(make_hand(), 0, -0.14), 0.2)   # abriu, palma .45
        h.update(shift(make_hand(), 0, -0.19), 0.4)   # subiu, palma .40
        self.assertTrue(h.update(shift(make_hand(), 0, -0.19), 1.15))
        self.assertTrue(h.visible)

    def test_pause_and_reload_positions_do_not_open(self):
        h = HelpMenuToggle()
        # 🙏 mãos juntas no peito (baixas e perto): nunca ajuda.
        self.assertFalse(h.update(open_low(), 0.0,
                                  open_low(dx=0.08)))
        self.assertFalse(h.update(open_low(), 2.0,
                                  open_low(dx=0.08)))
        # Outra mão perto da principal alta (recarga/pausa): não abre.
        h.update(open_low(), 2.2)
        self.assertFalse(h.update(open_high(), 2.4,
                                  open_high(dx=0.1)))
        self.assertFalse(h.update(open_high(), 3.6,
                                  open_high(dx=0.1)))
        self.assertFalse(h.visible)
        # Outra afastou: segurar 0,7s abre.
        self.assertFalse(h.update(open_high(), 3.8,
                                  open_low(dx=0.4)))
        self.assertTrue(h.update(open_high(), 4.55,
                                 open_low(dx=0.4)))

    def test_fist_high_back_does_not_open_and_disappearing_no_toggle(self):
        h = HelpMenuToggle()
        # ✊⬆ punho alto (voltar no menu) não é ajuda.
        self.assertFalse(h.update(fist_high(), 0.0))
        self.assertFalse(h.update(fist_high(), 1.5))
        self.assertFalse(h.visible)
        # Abriu ajuda, mão some e volta aberta alta: não fecha sozinha.
        h.update(open_low(), 1.7)
        h.update(open_high(), 1.9)
        self.assertTrue(h.update(open_high(), 2.65))
        self.assertFalse(h.update(None, 3.2))
        self.assertFalse(h.update(open_high(), 4.5))
        self.assertTrue(h.visible)


if __name__ == "__main__":
    unittest.main()
