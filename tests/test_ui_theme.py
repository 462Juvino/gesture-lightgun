"""v0.15: interface gamer escura, fluxo 3 passos, sem console."""
from pathlib import Path

from gesture_lightgun import ui_theme
from gesture_lightgun.setup_ui import STEPS

ROOT = Path(__file__).resolve().parents[1]


def test_tema_escuro_gamer():
    assert ui_theme.BG.startswith("#0")
    assert ui_theme.ACCENT != ui_theme.BG
    assert ui_theme.font(20, bold=True)[2] == "bold"


def test_fluxo_tres_passos_claro():
    texto = " ".join(STEPS)
    assert "Escolha quem atira" in texto
    assert "JOGAR abre a câmera" in texto
    assert "Levante a mão" in texto and "RetroBat" in texto


def test_tela_inicial_usa_tema_e_jogar_grande():
    src = (ROOT / "gesture_lightgun/setup_ui.py").read_text(
        encoding="utf-8")
    assert "style_window" in src and "draw_crosshair" in src
    assert "▶   JOGAR" in src and "primary=True" in src
    assert "Arial" not in src          # nada de cara Windows antigo


def test_atualizacao_usa_tema_sem_messagebox():
    src = (ROOT / "gesture_lightgun/updater.py").read_text(
        encoding="utf-8")
    assert "Atualizar agora" in src and "draw_crosshair" in src
    assert "messagebox" not in src


def test_launcher_sem_console():
    bat = (ROOT / "MaoNaMira.bat").read_text(encoding="utf-8")
    assert "pythonw.exe" in bat and "--console" in bat
