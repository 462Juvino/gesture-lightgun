"""Suavização da mira: filtro One Euro + zona morta + previsão leve.

O One Euro é o padrão de fato em mouse por gesto: parado ele filtra forte
(mira estável), movendo rápido o corte sobe (pouco atraso). Ver docs no
README sobre latência honesta — suavizar sempre troca tremida por atraso.
"""
from __future__ import annotations

import math


class OneEuroFilter:
    """Filtro One Euro para um eixo (Casiez et al., 2012)."""

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.02,
                 d_cutoff: float = 1.0) -> None:
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x_prev: float | None = None
        self._dx_prev = 0.0
        self._t_prev: float | None = None

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def reset(self) -> None:
        self._x_prev = None
        self._dx_prev = 0.0
        self._t_prev = None

    def __call__(self, x: float, t: float) -> float:
        if self._x_prev is None or self._t_prev is None:
            self._x_prev, self._t_prev = x, t
            return x
        dt = t - self._t_prev
        if dt <= 0:
            return self._x_prev
        # Derivada suavizada estima a velocidade para abrir o corte.
        dx = (x - self._x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1 - a_d) * self._dx_prev
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt)
        x_hat = a * x + (1 - a) * self._x_prev
        self._x_prev, self._dx_prev, self._t_prev = x_hat, dx_hat, t
        return x_hat

    @property
    def velocity(self) -> float:
        """Velocidade estimada (unidades/segundo) do último passo."""
        return self._dx_prev


class AimSmoother:
    """Suaviza um ponto 2D normalizado (0..1) com zona morta e previsão.

    - deadzone: movimentos menores que isso (em fração de tela) são ignorados,
      para a mira não tremer com a mão parada.
    - predict_ms: extrapola a posição pela velocidade estimada, no máximo
      esse tempo, para compensar parte da latência da câmera. 0 desliga.
    """

    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.03,
                 deadzone: float = 0.0015, predict_ms: float = 0.0) -> None:
        self._fx = OneEuroFilter(min_cutoff, beta)
        self._fy = OneEuroFilter(min_cutoff, beta)
        self.deadzone = deadzone
        self.predict_s = predict_ms / 1000.0
        self._last: tuple[float, float] | None = None

    def reset(self) -> None:
        self._fx.reset()
        self._fy.reset()
        self._last = None

    def update(self, x: float, y: float, t: float) -> tuple[float, float]:
        sx = self._fx(x, t)
        sy = self._fy(y, t)
        if self.predict_s > 0:
            sx += self._fx.velocity * self.predict_s
            sy += self._fy.velocity * self.predict_s
        if self._last is not None and self.deadzone > 0:
            if (abs(sx - self._last[0]) < self.deadzone
                    and abs(sy - self._last[1]) < self.deadzone):
                return self._last
        self._last = (sx, sy)
        return self._last
