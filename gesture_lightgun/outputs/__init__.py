"""Seleção da saída conforme a plataforma/flag."""
from __future__ import annotations

import sys

from .base import Output
from .dry_run import DryRunOutput

__all__ = ["Output", "DryRunOutput", "create_output"]


def create_output(kind: str = "auto") -> Output:
    """kind: auto | dry-run | linux | windows."""
    if kind == "dry-run":
        return DryRunOutput()
    if kind == "auto":
        kind = "windows" if sys.platform.startswith("win") else "linux"
    if kind == "linux":
        from .linux_uinput import LinuxUinputOutput
        return LinuxUinputOutput()
    if kind == "windows":
        from .windows_sendinput import WindowsSendInputOutput
        return WindowsSendInputOutput()
    raise ValueError(f"saída desconhecida: {kind!r} "
                     "(use auto, dry-run, linux ou windows)")
