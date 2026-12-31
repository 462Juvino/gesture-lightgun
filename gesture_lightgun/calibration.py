"""Calibração de 4 cantos: caixa de gestos da câmera -> tela do jogo.

O jogador aponta para os 4 cantos da TV (na ordem: superior esquerdo,
superior direito, inferior direito, inferior esquerdo) e guardamos onde a
mão estava no quadro da câmera. Uma homografia (transformação projetiva)
mapeia qualquer ponto dessa caixa para coordenadas de tela 0..1, inclusive
um pouco fora dela (útil para reload offscreen, com clamp configurável).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

# Cantos da tela em coordenadas normalizadas, mesma ordem da captura.
SCREEN_CORNERS = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
CORNER_NAMES = ["superior esquerdo", "superior direito",
                "inferior direito", "inferior esquerdo"]


def compute_homography(src: list[tuple[float, float]],
                       dst: list[tuple[float, float]]) -> np.ndarray:
    """Homografia 3x3 que leva src -> dst (4 pares de pontos, DLT)."""
    if len(src) != 4 or len(dst) != 4:
        raise ValueError("homografia precisa de exatamente 4 pares de pontos")
    for i in range(4):
        for j in range(i + 1, 4):
            if (abs(src[i][0] - src[j][0]) < 1e-6
                    and abs(src[i][1] - src[j][1]) < 1e-6):
                raise ValueError("cantos de calibração repetidos")
    rows = []
    for (x, y), (u, v) in zip(src, dst):
        rows.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        rows.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    a = np.asarray(rows, dtype=float)
    # SVD: a solução é o vetor singular do menor valor singular.
    _, _, vt = np.linalg.svd(a)
    h = vt[-1].reshape(3, 3)
    if abs(h[2, 2]) < 1e-12:
        raise ValueError("pontos de calibração degenerados (cantos repetidos?)")
    return h / h[2, 2]


class Calibration:
    """Mapeia ponto da câmera (0..1) para ponto de tela (0..1)."""

    def __init__(self, camera_corners: list[tuple[float, float]] | None = None,
                 margin: float = 0.0) -> None:
        # Sem calibração: 1:1 proporcional — centro da câmera é o centro
        # da tela, mão segue sem offset/ganho/ímã (padrão v0.5).
        self.camera_corners = camera_corners or [
            (margin, margin), (1 - margin, margin),
            (1 - margin, 1 - margin), (margin, 1 - margin),
        ]
        self._h = compute_homography(self.camera_corners, SCREEN_CORNERS)

    def map(self, x: float, y: float,
            clamp: float | None = 0.05) -> tuple[float, float]:
        """Converte câmera->tela. clamp=0.05 permite 5% fora da tela."""
        p = self._h @ np.array([x, y, 1.0])
        u, v = p[0] / p[2], p[1] / p[2]
        if clamp is not None:
            u = min(max(u, -clamp), 1 + clamp)
            v = min(max(v, -clamp), 1 + clamp)
        return float(u), float(v)

    def to_dict(self) -> dict:
        return {"camera_corners": [list(c) for c in self.camera_corners]}

    @classmethod
    def from_dict(cls, data: dict) -> "Calibration":
        corners = [tuple(map(float, c)) for c in data["camera_corners"]]
        if len(corners) != 4:
            raise ValueError("calibração precisa de 4 cantos")
        return cls(corners)

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2),
                              encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Calibration":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(data)
