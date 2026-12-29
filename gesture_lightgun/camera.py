"""Captura de câmera com OpenCV, fila de 1 frame (baixa latência).

Uma thread lê a câmera sem parar e guarda só o frame mais novo: se o
rastreamento atrasar, descartamos frame velho em vez de acumular atraso.
"""
from __future__ import annotations

import threading
import time


class Camera:
    def __init__(self, index: int = 0, width: int = 640, height: int = 480,
                 fps: int = 60) -> None:
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError(
                "opencv-python não instalado. Instale com: "
                "pip install opencv-python") from exc
        self._cv2 = cv2
        self._cap = cv2.VideoCapture(index)
        if not self._cap.isOpened():
            raise RuntimeError(
                f"não consegui abrir a câmera {index}. Confira se ela "
                "está ligada/livre e tente outro --camera N")
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self._cap.set(cv2.CAP_PROP_FPS, fps)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._frame = None
        self._frame_t = 0.0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._reader, daemon=True)

    def _reader(self) -> None:
        while not self._stop.is_set():
            ok, frame = self._cap.read()
            if ok:
                with self._lock:
                    self._frame = frame
                    self._frame_t = time.monotonic()
            else:
                time.sleep(0.005)

    def start(self) -> "Camera":
        self._thread.start()
        return self

    def latest(self):
        """(frame BGR, timestamp) do frame mais novo, ou (None, 0)."""
        with self._lock:
            return self._frame, self._frame_t

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=1.0)
        self._cap.release()

    def __enter__(self) -> "Camera":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.close()
