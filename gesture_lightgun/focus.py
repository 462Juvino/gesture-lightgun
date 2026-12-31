"""Diagnóstico de foco (Windows): pra onde o clique/tecla vai.

O clique do SendInput cai na janela embaixo do cursor e a tecla vai
pra janela em foco. Se a preview (ou o console) estiver na frente /
em foco, o jogo não recebe nada — foi o sintoma do Duck Hunt no
RetroBat: preview dizia "atirar", jogo nem via. Este módulo lê o
título da janela em foco p/ mostrar na preview e avisar no tiro.
Fora do Windows devolve None (sem diagnóstico, sem quebrar).
"""
from __future__ import annotations

PREVIEW_TITLE = "Gesture Lightgun - preview (q sai)"
_OWN_TITLES = ("gesture lightgun", "mao na mira", "mão na mira",
               "powershell", "prompt de comando", "windows terminal")


def classify_focus(title: str | None) -> str:
    """'jogo' | 'preview' | 'desconhecido' a partir do título em foco."""
    if not title:
        return "desconhecido"
    low = title.lower()
    if any(t in low for t in _OWN_TITLES):
        return "preview"
    return "jogo"


def foreground_title() -> str | None:
    """Título da janela em foco no Windows; None fora dele/erro."""
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value or None
    except Exception:
        return None


def focus_hint(title: str | None) -> str:
    """Linha curta p/ preview: onde o clique vai cair."""
    kind = classify_focus(title)
    if kind == "preview":
        return "FOCO: preview/console - clique no JOGO p/ atirar nele"
    if kind == "jogo":
        return f"FOCO: {title[:42]}"
    return "FOCO: ? (clique no jogo)"
