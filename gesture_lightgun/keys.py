"""Teclas do teclado companheiro (start/coin/tiro do P2...).

Aceita uma letra ou dígito (``a``-``z``, ``0``-``9``), ``f1``-``f12``
e os nomes ``esc``/``enter``/``space``/``p`` de sempre. As saídas
(Windows SendInput, Linux uinput) traduzem a partir daqui, então uma
tecla configurada vale igual nos dois sistemas — antes só meia dúzia
de teclas existia no mapa e o resto quebrava com KeyError no tiro.
"""
from __future__ import annotations

NAMED_KEYS = ("esc", "enter", "space")


def all_keys() -> tuple[str, ...]:
    """Todas as teclas aceitas (p/ declarar capacidade no uinput)."""
    import string
    return (tuple(string.ascii_lowercase + string.digits)
            + tuple(f"f{i}" for i in range(1, 13)) + NAMED_KEYS)


def normalize_key(value, field: str = "tecla") -> str:
    """Valida e normaliza o nome de uma tecla do config/CLI."""
    key = str(value).strip().lower()
    if len(key) == 1 and key.isascii() and key.isalnum():
        return key
    if key in NAMED_KEYS:
        return key
    if key.startswith("f") and key[1:].isdigit() \
            and 1 <= int(key[1:]) <= 12:
        return key
    raise ValueError(
        f"{field} deve ser uma letra/dígito (a-z, 0-9), f1-f12, "
        f"esc, enter ou space (recebido: {value!r})")


def windows_vk(key: str) -> int:
    """Código VK do Windows p/ a tecla (SendInput)."""
    key = normalize_key(key)
    if len(key) == 1:
        return ord(key.upper())  # letras e dígitos: VK = ASCII maiúsculo
    named = {"esc": 0x1B, "enter": 0x0D, "space": 0x20}
    if key in named:
        return named[key]
    return 0x70 + int(key[1:]) - 1  # f1..f12 = 0x70..0x7B


def linux_key_name(key: str) -> str:
    """Nome evdev (KEY_*) p/ a tecla (uinput)."""
    key = normalize_key(key)
    if len(key) == 1:
        return f"KEY_{key.upper()}"
    named = {"esc": "KEY_ESC", "enter": "KEY_ENTER",
             "space": "KEY_SPACE"}
    return named.get(key, f"KEY_{key.upper()}")
