"""Download automático do modelo hand_landmarker.task (MediaPipe Tasks).

Primeira vez: baixa sozinho, com progresso e retry, para cache do
usuário (Windows: %LOCALAPPDATA%\\MaoNaMira, Linux: ~/.cache/mao-na-mira).
Depois usa o cache. Sem internet: mensagem clara, sem travar em silêncio.
"""
from __future__ import annotations

import os
import sys
import time
import urllib.request
from pathlib import Path

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/"
             "hand_landmarker/hand_landmarker/float16/1/"
             "hand_landmarker.task")
MODEL_NAME = "hand_landmarker.task"
MIN_BYTES = 100_000


def cache_dir() -> Path:
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "MaoNaMira"
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "mao-na-mira"


def _valid(p: Path) -> bool:
    try:
        return p.is_file() and p.stat().st_size >= MIN_BYTES
    except OSError:
        return False


def ensure_model(model_path: str | None = None, opener=None,
                 retries: int = 3, sleep=time.sleep, log=print) -> Path:
    """Retorna caminho do modelo, baixando se faltar.

    Procura: caminho pedido -> pasta do programa -> cache do usuário.
    Baixa para o cache (ou caminho pedido se absoluto), atômico via .part.
    """
    candidates: list[Path] = []
    if model_path:
        candidates.append(Path(model_path))
    candidates.append(Path(__file__).resolve().parent.parent / MODEL_NAME)
    candidates.append(cache_dir() / MODEL_NAME)
    for c in candidates:
        if _valid(c):
            return c
    dest = Path(model_path) if model_path and Path(model_path).is_absolute() \
        else cache_dir() / MODEL_NAME
    opener = opener or urllib.request.urlopen
    last: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            log(f"Baixando o modelo da mão (só na primeira vez)… tentativa {attempt}/{retries}")
            part = dest.with_suffix(dest.suffix + ".part")
            with opener(MODEL_URL, timeout=60) as resp, open(part, "wb") as fh:
                total = int(resp.headers.get("Content-Length") or 0) \
                    if getattr(resp, "headers", None) else 0
                done = 0
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    fh.write(chunk)
                    done += len(chunk)
                    if total:
                        log(f"\r  {done * 100 // total}% ({done // 1024} KB)", end="")
                if total:
                    log("")
            if not _valid(part):
                raise IOError("download veio incompleto")
            part.replace(dest)
            log(f"Modelo pronto: {dest}")
            return dest
        except Exception as exc:  # rede/offline/servidor
            last = exc
            try:
                dest.with_suffix(dest.suffix + ".part").unlink(missing_ok=True)
            except OSError:
                pass
            if attempt < retries:
                sleep(2 * attempt)
    raise RuntimeError(
        "Não consegui baixar o modelo da mão (sem internet?).\n"
        f"Conecte na internet e abra de novo — ele baixa sozinho.\n"
        f"Manual: baixe {MODEL_URL}\n"
        f"e coloque em: {dest}") from last
