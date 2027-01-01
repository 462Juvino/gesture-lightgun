"""Saída Windows/RetroBat: mouse absoluto via SendInput (ctypes).

Limite honesto: SendInput injeta no cursor único do sistema, sem
identidade de dispositivo no Raw Input. Serve para 1 jogador na maioria
dos emuladores (RetroArch, Dolphin emulado, DuckStation 1P, MAME 1P),
mas TeknoParrot/DemulShooter multi-jogador não enxergam um "dispositivo"
— isso exigiria um driver HID virtual (roadmap no README).
"""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

from ..keys import windows_vk
from .base import Output

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_VIRTUALDESK = 0x4000
_BUTTON_FLAGS = {
    ("left", True): 0x0002, ("left", False): 0x0004,
    ("right", True): 0x0008, ("right", False): 0x0010,
    ("middle", True): 0x0020, ("middle", False): 0x0040,
}
KEYEVENTF_KEYUP = 0x0002
# Tecla -> VK em keys.py: letra/dígito/f1-f12/esc/enter/space,
# inclusive o tiro configurável do P2 (modo 2 jogadores).


class _MouseInput(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG))]


class _KeyboardInput(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG))]


class _InputUnion(ctypes.Union):
    _fields_ = [("mi", _MouseInput), ("ki", _KeyboardInput)]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _InputUnion)]


def absolute_coords(x: float, y: float) -> tuple[int, int]:
    """0..1 -> 0..65535 (área de trabalho virtual do Windows)."""
    return (int(min(max(x, 0.0), 1.0) * 65535),
            int(min(max(y, 0.0), 1.0) * 65535))


def button_flags(button: str, pressed: bool) -> int:
    """Botão + posição absoluta juntos: o clique cai onde a mira está,
    no mesmo evento (sem depender de um move anterior ter chegado)."""
    return (_BUTTON_FLAGS[(button, pressed)] | MOUSEEVENTF_MOVE
            | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK)


class WindowsSendInputOutput(Output):
    name = "windows-sendinput"

    def __init__(self) -> None:
        if not hasattr(ctypes, "windll"):
            raise RuntimeError("SendInput só existe no Windows")
        self._send = ctypes.windll.user32.SendInput
        self._last = (0.5, 0.5)   # última mira conhecida (p/ o clique)
        self.last_error = None    # diagnóstico: SendInput recusou?

    def _emit(self, inp: _Input) -> None:
        sent = self._send(1, ctypes.byref(inp), ctypes.sizeof(_Input))
        if sent != 1:
            # UIPI: jogo como administrador bloqueia injeção de programa
            # comum. Guarda p/ o diagnóstico mostrar na preview.
            self.last_error = ctypes.get_last_error()

    def move(self, x: float, y: float) -> None:
        self._last = (x, y)
        dx, dy = absolute_coords(x, y)
        inp = _Input(INPUT_MOUSE, _InputUnion(mi=_MouseInput(
            dx, dy, 0,
            MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
            0, None)))
        self._emit(inp)

    def button(self, button: str, pressed: bool) -> None:
        # Posição absoluta junto do botão: clique atômico onde a mira
        # está, na janela que estiver embaixo do cursor (o jogo).
        dx, dy = absolute_coords(*self._last)
        inp = _Input(INPUT_MOUSE, _InputUnion(mi=_MouseInput(
            dx, dy, 0, button_flags(button, pressed), 0, None)))
        self._emit(inp)

    def key(self, key: str) -> None:
        vk = windows_vk(key)
        for flags in (0, KEYEVENTF_KEYUP):
            inp = _Input(INPUT_KEYBOARD, _InputUnion(ki=_KeyboardInput(
                vk, 0, flags, 0, None)))
            self._emit(inp)
            if not flags:
                time.sleep(self.KEY_HOLD_S)  # frame do emulador lê
