"""Atualização automática simples (v0.13).

Ao abrir, checa a versão no GitHub (timeout curto; offline não trava).
Se houver versão nova, mostra janela básica "Atualizar agora / Depois".
Atualizar baixa o ZIP do repositório (ou git pull se for clone),
preserva config/calibração/venv, instala dependências e reinicia
sozinho — sem PowerShell/terminal.
"""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from . import __version__

REPO = "462Juvino/gesture-lightgun"
RAW_INIT = (f"https://raw.githubusercontent.com/{REPO}/main/"
            "gesture_lightgun/__init__.py")
ZIP_URL = f"https://codeload.github.com/{REPO}/zip/refs/heads/main"
SKIP_ENV = "MAO_NA_MIRA_SEM_CHECAR_ATUALIZACAO"
# Nunca sobrescrever dados do usuário ao atualizar pelo ZIP.
PRESERVE = {".venv", ".git", "config.json", "calibration.json",
            ".atalho-criado", "__pycache__"}


def parse_version(text: str) -> tuple[int, ...] | None:
    m = re.search(r'__version__\s*=\s*"([0-9]+(?:\.[0-9]+)*)"', text)
    if not m:
        m = re.search(r"\b([0-9]+(?:\.[0-9]+)+)\b", text)
    if not m:
        return None
    return tuple(int(p) for p in m.group(1).split("."))


def is_newer(remote: tuple[int, ...],
             local: tuple[int, ...] | None = None) -> bool:
    local = local or parse_version(__version__) or (0,)
    n = max(len(remote), len(local))
    return remote + (0,) * (n - len(remote)) > \
        local + (0,) * (n - len(local))


def fetch_remote_version(timeout: float = 3.0,
                         opener=urllib.request.urlopen) -> str | None:
    """Versão no GitHub ou None (offline/erro nunca trava a abertura)."""
    try:
        req = urllib.request.Request(
            RAW_INIT, headers={"User-Agent": "MaoNaMira"})
        with opener(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", "replace")
    except Exception:
        return None
    ver = parse_version(text)
    return ".".join(str(p) for p in ver) if ver else None


def ask_update(remote: str, local: str = __version__) -> bool:
    """Janela gamer escura Atualizar agora/Depois; sem GUI, console."""
    try:
        import tkinter as tk
        from .ui_theme import (BG, CYAN, MUTED, PANEL, button,
                               draw_card, draw_crosshair,
                               draw_gradient, label, style_window)
        root = tk.Tk()
        style_window(root, "Mão na Mira — atualização", "520x420")
        root.attributes("-topmost", True)
        bg_canvas = tk.Canvas(root, width=520, height=420, bg=BG,
                              highlightthickness=0)
        bg_canvas.place(x=0, y=0)
        draw_gradient(bg_canvas, 520, 420)
        draw_card(bg_canvas, 28, 24, 492, 396, fill=PANEL, radius=24)
        canvas = tk.Canvas(root, width=110, height=110, bg=PANEL,
                           highlightthickness=0)
        canvas.pack(pady=(38, 2))
        draw_crosshair(canvas, 55, 55, 38)
        label(root, "Atualização disponível!", size=20,
              bold=True, bg=PANEL).pack(pady=6)
        label(root, f"Você tem a v{local}  →  saiu a v{remote}",
              size=13, color=CYAN, bg=PANEL).pack()
        label(root, "Atualizar baixa, instala e reinicia sozinho.\n"
                    "Suas configurações ficam guardadas.",
              size=12, color=MUTED, justify="center", bg=PANEL).pack(pady=10)
        answer = {"yes": False}

        def choose(yes):
            answer["yes"] = yes
            root.destroy()

        row = tk.Frame(root, bg=PANEL)
        row.pack(fill="x", padx=28, pady=14)
        button(row, "⬇  Atualizar agora", lambda: choose(True),
               primary=True, size=15, height=2).pack(
                   side="left", expand=True, fill="x", padx=4)
        button(row, "Depois", lambda: choose(False), size=15,
               height=2).pack(side="left", expand=True, fill="x",
                              padx=4)
        root.mainloop()
        return answer["yes"]
    except Exception:
        print(f"Atualização disponível: v{local} -> v{remote}.")
        try:
            ans = input("Atualizar agora? [s/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        return ans in ("s", "sim", "y", "yes")


def _safe_extract(zf: zipfile.ZipFile, dest: Path) -> Path:
    """Extrai barrando caminho fora do destino; devolve a raiz do ZIP."""
    dest = dest.resolve()
    roots = set()
    for name in zf.namelist():
        parts = Path(name).parts
        if not parts:
            continue
        roots.add(parts[0])
        target = (dest / name).resolve()
        if dest not in target.parents and target != dest:
            raise ValueError(f"caminho inseguro no ZIP: {name}")
    zf.extractall(dest)
    if len(roots) != 1:
        raise ValueError("ZIP de atualização inesperado")
    return dest / roots.pop()


def _copy_tree(src: Path, dst: Path) -> None:
    for item in src.iterdir():
        if item.name in PRESERVE:
            continue
        target = dst / item.name
        if item.is_dir():
            if item.name == "__pycache__":
                continue
            target.mkdir(exist_ok=True)
            _copy_tree(item, target)
        else:
            shutil.copy2(item, target)


def apply_update(root: Path | None = None,
                 opener=urllib.request.urlopen,
                 runner=subprocess.run) -> bool:
    """Baixa e aplica a atualização. True se aplicou."""
    root = (root or Path(__file__).resolve().parent.parent)
    print("Atualizando o Mão na Mira, espera um pouco...")
    try:
        if (root / ".git").exists():
            r = runner(["git", "-C", str(root), "pull", "--ff-only"],
                       capture_output=True, text=True)
            if r.returncode != 0:
                print("git pull falhou; tentando baixar o ZIP...")
                raise RuntimeError("git")
        else:
            raise RuntimeError("zip")
    except Exception:
        try:
            req = urllib.request.Request(
                ZIP_URL, headers={"User-Agent": "MaoNaMira"})
            with opener(req, timeout=60) as resp:
                data = resp.read()
            with tempfile.TemporaryDirectory() as tmp:
                with zipfile.ZipFile(io.BytesIO(data)) as zf:
                    src = _safe_extract(zf, Path(tmp))
                _copy_tree(src, root)
        except Exception as exc:
            print(f"Não consegui atualizar ({exc}). "
                  "Confira a internet e abra de novo.")
            return False
    # Dependências podem ter mudado; falha aqui não desfaz o código.
    req_file = root / "requirements.txt"
    if req_file.exists():
        runner([sys.executable, "-m", "pip", "install", "-q",
                "-r", str(req_file)])
    print("Atualizado! Reiniciando...")
    return True


def restart(argv: list[str] | None = None) -> None:
    env = dict(os.environ)
    env[SKIP_ENV] = "1"          # não checar de novo neste reinício
    os.execve(sys.executable,
              [sys.executable, "-m", "gesture_lightgun",
               *(argv or sys.argv[1:])], env)


def maybe_update(argv: list[str] | None = None,
                 fetch=fetch_remote_version, ask=ask_update,
                 apply=apply_update, do_restart=restart) -> bool:
    """Checa e, se o usuário aceitar, atualiza+reinicia.

    Devolve True só se reiniciou (na prática não volta). Offline,
    sem versão nova ou "Depois": False e o programa abre normal.
    """
    if os.environ.get(SKIP_ENV):
        return False
    remote = fetch()
    if not remote:
        return False
    parsed = parse_version(remote)
    if not parsed or not is_newer(parsed):
        return False
    if not ask(remote):
        print(f"Atualização v{remote} adiada. "
              "Ela aparece de novo na próxima abertura.")
        return False
    if apply():
        do_restart(argv)
        return True
    return False
