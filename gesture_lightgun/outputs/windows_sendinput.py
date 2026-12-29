"""Saída Windows/RetroBat: mouse absoluto via SendInput (ctypes).

Limite honesto: SendInput injeta no cursor único do sistema, sem
identidade de dispositivo no Raw Input. Serve para 1 jogador na maioria
dos emuladores (RetroArch, Dolphin emulado, DuckStation 1P, MAME 1P),
mas TeknoParrot/DemulShooter multi-jogador não enxergam um "dispositivo"
— isso exigiria um driver HID virtual (roadmap no README).
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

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
_VK = {"1": 0x31, "2": 0x32, "5": 0x35, "6": 0x36, "esc": 0x1B,
       "p": 0x50, "enter": 0x0D, "space": 0x20}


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


class WindowsSendInputOutput(Output):
    name = "windows-sendinput"

    def __init__(self) -> None:
        if not hasattr(ctypes, "windll"):
            raise RuntimeError("SendInput só existe no Windows")
        self._send = ctypes.windll.user32.SendInput

    def _emit(self, inp: _Input) -> None:
        self._send(1, ctypes.byref(inp), ctypes.sizeof(_Input))

    def move(self, x: float, y: float) -> None:
        # Coordenada absoluta do Windows: 0..65535 sobre a área de trabalho.
        dx = int(min(max(x, 0.0), 1.0) * 65535)
        dy = int(min(max(y, 0.0), 1.0) * 65535)
        inp = _Input(INPUT_MOUSE, _InputUnion(mi=_MouseInput(
            dx, dy, 0,
            MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
            0, None)))
        self._emit(inp)

    def button(self, button: str, pressed: bool) -> None:
        inp = _Input(INPUT_MOUSE, _InputUnion(mi=_MouseInput(
            0, 0, 0, _BUTTON_FLAGS[(button, pressed)], 0, None)))
        self._emit(inp)

    def key(self, key: str) -> None:
        vk = _VK[key.lower()]
        for flags in (0, KEYEVENTF_KEYUP):
            inp = _Input(INPUT_KEYBOARD, _InputUnion(ki=_KeyboardInput(
                vk, 0, flags, 0, None)))
            self._emit(inp)
