"""Interface das saídas: o programa emite um "estado virtual" e cada
adaptador traduz para o sistema (uinput, SendInput, dry-run...).

Convenções (o denominador comum das lightguns, ver README):
- mira absoluta x/y em 0..1 (pode passar um pouco, p/ fora da tela)
- botão esquerdo = gatilho, direito = reload/ação, meio = auxiliar
- teclado companheiro: "1" = start, "5" = coin, "esc" = pausa (configurável)
"""
from __future__ import annotations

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

    def click(self, button: str = "left") -> None:
        self.button(button, True)
        self.button(button, False)

    def close(self) -> None:  # noqa: B027 - opcional para as subclasses
        pass

    def __enter__(self) -> "Output":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
