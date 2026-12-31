"""Rastreamento de mão com MediaPipe (21 landmarks).

Dois caminhos, nesta ordem:
1. MediaPipe Solutions (mp.solutions.hands) — presente nas versões
   clássicas do pacote `mediapipe`; não precisa baixar modelo.
2. MediaPipe Tasks (HandLandmarker) — versões novas; precisa do arquivo
   hand_landmarker.task (download documentado no README).

A interface é a mesma: process_all(frame_bgr) -> lista de
HandObservation (landmarks 0..1 + lado esquerdo/direito do MediaPipe,
usado pela trava da mão principal em hand_lock.py).
"""
from __future__ import annotations

import time
from pathlib import Path

from .gestures import Point
from .hand_lock import HandObservation, normalize_side

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/"
             "hand_landmarker/hand_landmarker/float16/1/"
             "hand_landmarker.task")


class HandTracker:
    def __init__(self, model_path: str = "hand_landmarker.task") -> None:
        try:
            import mediapipe as mp
        except ImportError as exc:
            raise RuntimeError(
                "mediapipe não instalado. Instale com: pip install mediapipe"
            ) from exc
        self._mp = mp
        self._solutions = None
        self._tasks = None
        if hasattr(mp, "solutions") and hasattr(mp.solutions, "hands"):
            self._solutions = mp.solutions.hands.Hands(
                static_image_mode=False, max_num_hands=2,
                model_complexity=0, min_detection_confidence=0.5,
                min_tracking_confidence=0.5)
        else:
            if not Path(model_path).exists():
                raise RuntimeError(
                    "sua versão do mediapipe usa a API Tasks e precisa do "
                    f"modelo {model_path}. Baixe de:\n  {MODEL_URL}\n"
                    "e coloque na pasta do programa (ou use --model).")
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision
            options = vision.HandLandmarkerOptions(
                base_options=mp_python.BaseOptions(
                    model_asset_path=model_path),
                running_mode=vision.RunningMode.VIDEO,
                num_hands=2)
            self._tasks = vision.HandLandmarker.create_from_options(options)
        self._t0 = time.monotonic()

    def process(self, frame_bgr) -> list[Point] | None:
        hands = self.process_all(frame_bgr)
        return hands[0].landmarks if hands else None

    def process_all(self, frame_bgr) -> list[HandObservation]:
        """Todas as mãos (até 2) com lado: a trava da mão principal
        decide qual mira; a outra só recarrega/pausa."""
        import cv2
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        if self._solutions is not None:
            result = self._solutions.process(rgb)
            if not result.multi_hand_landmarks:
                return []
            handedness = result.multi_handedness or []
            hands = []
            for i, h in enumerate(result.multi_hand_landmarks):
                side, score = None, 1.0
                if i < len(handedness) and handedness[i].classification:
                    cls = handedness[i].classification[0]
                    side = normalize_side(getattr(cls, "label", None))
                    score = float(getattr(cls, "score", 1.0) or 0.0)
                hands.append(HandObservation(
                    [(p.x, p.y) for p in h.landmark], side, score))
            return hands
        # Tasks (modo VIDEO exige timestamp crescente em ms)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB,
                               data=rgb)
        ts_ms = int((time.monotonic() - self._t0) * 1000)
        result = self._tasks.detect_for_video(image, ts_ms)
        if not result.hand_landmarks:
            return []
        handedness = getattr(result, "handedness", None) or []
        hands = []
        for i, h in enumerate(result.hand_landmarks):
            side, score = None, 1.0
            if i < len(handedness) and handedness[i]:
                cls = handedness[i][0]
                side = normalize_side(getattr(cls, "category_name", None)
                                      or getattr(cls, "label", None))
                score = float(getattr(cls, "score", 1.0) or 0.0)
            hands.append(HandObservation(
                [(p.x, p.y) for p in h], side, score))
        return hands

    def close(self) -> None:
        if self._solutions is not None:
            self._solutions.close()
        if self._tasks is not None:
            self._tasks.close()


def aim_point(landmarks: list[Point], mode: str = "palm") -> Point:
    """Ponto de mira: ponta do indicador ou centro da palma."""
    if mode == "palm":
        idx = (0, 5, 9, 13, 17)  # pulso + bases dos dedos
        return (sum(landmarks[i][0] for i in idx) / len(idx),
                sum(landmarks[i][1] for i in idx) / len(idx))
    return landmarks[8]  # ponta do indicador
