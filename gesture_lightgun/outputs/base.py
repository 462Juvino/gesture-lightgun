"""Interface das saídas: o programa emite um "estado virtual" e cada
adaptador traduz para o sistema (uinput, SendInput, dry-run...).

Convenções (o denominador comum das lightguns, ver README):
- mira absoluta x/y em 0..1 (pode passar um pouco, p/ fora da tela)
- botão esquerdo = gatilho, direito = reload/ação, meio = auxiliar
- teclado companheiro: "1" = start, "5" = coin, "esc" = pausa (configurável)
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod

BUTTONS = ("left", "right", "middle")


class Output(ABC):
    name = "base"

    @abstractmethod
    def move(self, x: float, y: float) -> None:
        """Move a mira para a posição absoluta (0..1, aceita leve fora)."""

    @abstractmethod
    def button(self, button: str, pressed: bool) -> None:
        """Aperta/solta um botão do mouse virtual."""

    @abstractmethod
    def key(self, key: str) -> None:
        """Pulso de tecla (aperta e solta): '1', '5', 'esc', ..."""

    # Segurar o clique ~80ms: emulador lê o gatilho 1x por frame
    # (60fps = 16ms); down+up no mesmo milissegundo some entre frames
    # e o jogo "não atira" (Duck Hunt/RetroArch, teste real v0.11).
    CLICK_HOLD_S = 0.08
    KEY_HOLD_S = 0.05

    def click(self, button: str = "left",
              hold_s: float | None = None) -> None:
        self.button(button, True)
        time.sleep(self.CLICK_HOLD_S if hold_s is None else hold_s)
        self.button(button, False)

    def close(self) -> None:  # noqa: B027 - opcional para as subclasses
        pass

    def __enter__(self) -> "Output":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
