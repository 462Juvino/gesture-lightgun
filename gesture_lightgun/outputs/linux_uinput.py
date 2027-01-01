"""Saída Linux/Batocera: mouse absoluto + teclado via uinput (evdev).

Cria um dispositivo virtual próprio chamado "Gesture Lightgun P1" com
ABS_X/ABS_Y 0..32767 e BTN_LEFT/RIGHT/MIDDLE, mais um teclado companheiro
no mesmo dispositivo (KEY_1, KEY_5, KEY_ESC...). É o mesmo formato que
Batocera/RetroArch/MAME/Dolphin leem das lightguns dedicadas.

Precisa de permissão de escrita em /dev/uinput (root ou grupo input com
regra udev — ver docs/batocera.md). Sem permissão, levanta PermissionError
com mensagem clara em vez de falhar calado.
"""
from __future__ import annotations

from ..keys import all_keys, linux_key_name
from .base import Output

ABS_MAX = 32767

# Teclado companheiro completo (letras/dígitos/f1-f12/esc/enter/
# space): qualquer tecla configurada — inclusive o tiro do P2 no
# modo 2 jogadores — já nasce declarada no dispositivo.
_KEY_NAMES = {key: linux_key_name(key) for key in all_keys()}


class LinuxUinputOutput(Output):
    name = "linux-uinput"

    def __init__(self, device_name: str = "Gesture Lightgun P1") -> None:
        try:
            from evdev import AbsInfo, UInput, ecodes
        except ImportError as exc:
            raise RuntimeError(
                "python-evdev não instalado. Instale com: pip install evdev"
            ) from exc
        self._ecodes = ecodes
        abs_info = AbsInfo(value=ABS_MAX // 2, min=0, max=ABS_MAX,
                           fuzz=0, flat=0, resolution=0)
        capabilities = {
            ecodes.EV_ABS: [(ecodes.ABS_X, abs_info),
                            (ecodes.ABS_Y, abs_info)],
            ecodes.EV_KEY: [
                ecodes.BTN_LEFT, ecodes.BTN_RIGHT, ecodes.BTN_MIDDLE,
                ecodes.BTN_1, ecodes.BTN_2,
                *[getattr(ecodes, k) for k in _KEY_NAMES.values()],
            ],
        }
        try:
            # bustype virtual: identidade própria, sem imitar marca nenhuma.
            self._ui = UInput(capabilities, name=device_name,
                              bustype=ecodes.BUS_VIRTUAL)
        except PermissionError as exc:
            raise PermissionError(
                "sem permissão em /dev/uinput. Rode com sudo ou crie a "
                "regra udev descrita em docs/batocera.md"
            ) from exc
        self._buttons = {
            "left": ecodes.BTN_LEFT,
            "right": ecodes.BTN_RIGHT,
            "middle": ecodes.BTN_MIDDLE,
        }

    def move(self, x: float, y: float) -> None:
        e = self._ecodes
        ax = int(min(max(x, 0.0), 1.0) * ABS_MAX)
        ay = int(min(max(y, 0.0), 1.0) * ABS_MAX)
        self._ui.write(e.EV_ABS, e.ABS_X, ax)
        self._ui.write(e.EV_ABS, e.ABS_Y, ay)
        self._ui.syn()

    def button(self, button: str, pressed: bool) -> None:
        e = self._ecodes
        self._ui.write(e.EV_KEY, self._buttons[button], 1 if pressed else 0)
        self._ui.syn()

    def key(self, key: str) -> None:
        e = self._ecodes
        code = getattr(e, _KEY_NAMES[key.lower()])
        self._ui.write(e.EV_KEY, code, 1)
        self._ui.syn()
        self._ui.write(e.EV_KEY, code, 0)
        self._ui.syn()

    def close(self) -> None:
        self._ui.close()
