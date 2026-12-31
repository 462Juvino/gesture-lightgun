"""v0.15/v0.16: interface gamer, JOGAR em rodapé fixo visível."""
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


def test_jogar_rodape_fixo_e_conteudo_rolavel():
    """Janela não maximizada: JOGAR nunca fica escondido."""
    src = (ROOT / "gesture_lightgun/setup_ui.py").read_text(
        encoding="utf-8")
    # rodapé reservado antes do conteúdo, colado embaixo
    assert 'footer.pack(side="bottom", fill="x")' in src
    assert src.index('footer.pack(side="bottom"') < \
        src.index("scroll.pack(")
    # JOGAR dentro do rodapé, não no fim do conteúdo rolável
    assert 'button(footer, "▶   VOLTAR AO JOGO" if returning' in src
    assert 'button(root, "▶   JOGAR"' not in src
    assert 'button(content, "▶   JOGAR"' not in src
    # conteúdo rola (scrollbar + rodinha) e janela cabe na tela
    assert "tk.Scrollbar" in src and "<MouseWheel>" in src
    assert "winfo_screenwidth" in src
    assert "winfo_screenheight" in src
    assert "root.resizable(True, True)" in src


def test_v018_componentes_canvas_profissionais():
    src = (ROOT / "gesture_lightgun/ui_theme.py").read_text(
        encoding="utf-8")
    for name in ("draw_gradient", "rounded_rect", "draw_card",
                 "class PillButton", "class PresetCard",
                 "def preset_card", "def rounded_card"):
        assert name in src
    assert "smooth=True" in src          # cantos arredondados reais
    setup = (ROOT / "gesture_lightgun/setup_ui.py").read_text(
        encoding="utf-8")
    assert "preset_card(" in setup and "set_selected" in setup
    assert "toggle=True" in setup and "chip=True" in setup
    assert "rounded_card(content" in setup
    upd = (ROOT / "gesture_lightgun/updater.py").read_text(
        encoding="utf-8")
    assert "draw_gradient" in upd and "draw_card" in upd
