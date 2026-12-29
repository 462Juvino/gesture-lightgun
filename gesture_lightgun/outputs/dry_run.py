"""Saída de teste: só imprime os eventos, não toca no sistema."""
from __future__ import annotations

import time

from .base import Output


class DryRunOutput(Output):
    name = "dry-run"

    def __init__(self, move_throttle_s: float = 0.25) -> None:
        self._last_move_print = 0.0
        self._throttle = move_throttle_s

    def move(self, x: float, y: float) -> None:
        now = time.monotonic()
        if now - self._last_move_print >= self._throttle:
            print(f"[dry-run] mira -> ({x:.3f}, {y:.3f})")
            self._last_move_print = now

    def button(self, button: str, pressed: bool) -> None:
        print(f"[dry-run] botão {button} {'apertou' if pressed else 'soltou'}")

    def key(self, key: str) -> None:
        print(f"[dry-run] tecla {key}")
