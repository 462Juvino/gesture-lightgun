"""Fontes gesto/mouse/joystick (v0.14)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gesture_lightgun.config import Config
from gesture_lightgun.input_bindings import (EdgeDetector, InputBindings,
                                             gesture_allowed)


def test_padrao_tudo_gesto():
    b = InputBindings()
    for a in ("shoot", "reload", "start", "coin"):
        assert b.get(a).gesture and b.get(a).mouse is None
        assert b.get(a).gamepad_button is None


def test_preset_mouse_mira_na_mao_clique_atira():
    b = InputBindings()
    b.apply_preset("mouse")
    assert not b.shoot.gesture and b.shoot.mouse == "left"
    assert not b.reload.gesture and b.reload.mouse == "right"
    assert b.start.gesture and b.coin.gesture
    assert not gesture_allowed(b, "shoot")
    assert gesture_allowed(b, "pause")      # pausa sempre vale
    assert gesture_allowed(b, "click")


def test_mouse_tiro_nao_duplica_start_traduz():
    b = InputBindings()
    b.apply_preset("mouse")
    b.start.mouse = "middle"
    edge = EdgeDetector(b)
    # Clique esquerdo/direito passam direto pro jogo: nada dispara.
    assert edge.update(set(), {"left"}) == []
    assert edge.update(set(), {"left", "right"}) == []
    # Meio vira start uma vez só (borda).
    assert edge.update(set(), {"middle"}) == ["start"]
    assert edge.update(set(), {"middle"}) == []


def test_joystick_borda_uma_vez():
    b = InputBindings()
    b.shoot.gesture = False
    b.shoot.gamepad_button = "RT"
    b.reload.gamepad_button = "LB"
    edge = EdgeDetector(b)
    assert edge.update({"RT"}, set()) == ["shoot"]
    assert edge.update({"RT"}, set()) == []          # segurado não repete
    assert edge.update({"RT", "LB"}, set()) == ["reload"]
    assert edge.update(set(), set()) == []
    assert edge.update({"RT"}, set()) == ["shoot"]   # soltou, rearma


def test_combinacao_gesto_e_joystick():
    b = InputBindings()
    b.shoot.gamepad_button = "A"      # gesto continua ligado
    assert gesture_allowed(b, "shoot")
    assert EdgeDetector(b).update({"A"}, set()) == ["shoot"]


def test_config_roundtrip(tmp_path):
    cfg = Config()
    cfg.inputs.apply_preset("mouse")
    cfg.inputs.shoot.gamepad_button = "RT"
    cfg.show_setup = False
    path = tmp_path / "config.json"
    cfg.save(path)
    loaded = Config.load(path)
    assert loaded.inputs.shoot.mouse == "left"
    assert loaded.inputs.shoot.gamepad_button == "RT"
    assert loaded.show_setup is False
    json.loads(path.read_text())     # JSON válido


def test_config_antigo_sem_inputs(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"camera": 1}')
    cfg = Config.load(path)
    assert cfg.inputs.shoot.gesture and cfg.show_setup
