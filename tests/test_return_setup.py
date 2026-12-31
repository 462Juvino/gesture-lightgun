"""Voltar a configurar sem fechar (v0.17): botão ⚙/tecla S."""
from gesture_lightgun.app import config_button_rect, point_in_config_button
from gesture_lightgun.setup_ui import show_setup
import inspect


def test_botao_configurar_canto_inferior_direito():
    x0, y0, x1, y1 = config_button_rect(640, 480)
    assert x1 == 630 and y1 == 432  # acima da faixa de dica (40px)
    assert x0 > 320 and y0 > 240    # canto inferior direito
    assert point_in_config_button((x0 + x1) // 2, (y0 + y1) // 2, 640, 480)
    assert not point_in_config_button(320, 240, 640, 480)   # centro=mira
    assert not point_in_config_button(10, 470, 640, 480)    # dica não clica


def test_setup_aceita_retorno():
    sig = inspect.signature(show_setup)
    assert "returning" in sig.parameters
    assert sig.parameters["returning"].default is False
