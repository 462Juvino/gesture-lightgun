"""Máquina de estados dos gestos — testável sem câmera.

Recebe os 21 landmarks da mão (formato MediaPipe, coordenadas 0..1 no
quadro) e um timestamp, e emite eventos discretos:

- SHOOT   pinça polegar+indicador (com histerese e trava anti-repetição)
- RELOAD  mão aberta descendo rápido (swipe para baixo)
- PAUSE   punho fechado segurado
- START   "joinha" (polegar para cima) segurado
- COIN    sinal de "V" (indicador+médio) segurado

A mira (ponto contínuo) é calculada fora daqui; esta classe só decide os
eventos. Teclas de reserva (1 = start, 5 = coin) ficam na janela de preview.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

# Índices dos landmarks da mão no MediaPipe.
WRIST = 0
THUMB_TIP, THUMB_IP = 4, 3
INDEX_TIP, INDEX_PIP, INDEX_MCP = 8, 6, 5
MIDDLE_TIP, MIDDLE_PIP, MIDDLE_MCP = 12, 10, 9
RING_TIP, RING_PIP = 16, 14
PINKY_TIP, PINKY_PIP = 20, 18

Point = tuple[float, float]


class GestureEvent(Enum):
    SHOOT = "shoot"
    RELOAD = "reload"
    PAUSE = "pause"
    START = "start"
    COIN = "coin"


def _dist(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def hand_size(lm: list[Point]) -> float:
    """Tamanho de referência da mão (pulso -> base do médio)."""
    return max(_dist(lm[WRIST], lm[MIDDLE_MCP]), 1e-6)


def pinch_ratio(lm: list[Point]) -> float:
    """Distância polegar-indicador dividida pelo tamanho da mão.

    Normalizar pelo tamanho torna o limiar independente da distância
    do jogador até a câmera.
    """
    return _dist(lm[THUMB_TIP], lm[INDEX_TIP]) / hand_size(lm)


def finger_extended(lm: list[Point], tip: int, pip: int) -> bool:
    """Dedo estendido: ponta mais longe do pulso que a junta do meio."""
    return _dist(lm[tip], lm[WRIST]) > _dist(lm[pip], lm[WRIST]) * 1.05


def fingers_state(lm: list[Point]) -> dict[str, bool]:
    return {
        "index": finger_extended(lm, INDEX_TIP, INDEX_PIP),
        "middle": finger_extended(lm, MIDDLE_TIP, MIDDLE_PIP),
        "ring": finger_extended(lm, RING_TIP, RING_PIP),
        "pinky": finger_extended(lm, PINKY_TIP, PINKY_PIP),
    }


def is_open_hand(lm: list[Point]) -> bool:
    return sum(fingers_state(lm).values()) >= 3


def is_fist(lm: list[Point]) -> bool:
    return sum(fingers_state(lm).values()) == 0


def is_thumbs_up(lm: list[Point]) -> bool:
    """Joinha: dedos fechados e polegar apontando para cima."""
    if sum(fingers_state(lm).values()) > 0:
        return False
    size = hand_size(lm)
    # Polegar bem acima da base dos dedos (punho comum não passa nisso).
    return (lm[THUMB_TIP][1] < lm[MIDDLE_MCP][1] - 0.5 * size
            and lm[THUMB_TIP][1] < lm[THUMB_IP][1])


def is_v_sign(lm: list[Point]) -> bool:
    f = fingers_state(lm)
    return f["index"] and f["middle"] and not f["ring"] and not f["pinky"]


@dataclass
class GestureConfig:
    pinch_on: float = 0.32       # pinça fecha abaixo disso (razão)
    pinch_off: float = 0.48      # e só rearma acima disso (histerese)
    shoot_cooldown_s: float = 0.18
    swipe_speed: float = 1.6     # telas/segundo para baixo (mão aberta)
    swipe_cooldown_s: float = 0.6
    hold_s: float = 0.7          # tempo segurando punho/joinha/V
    hold_cooldown_s: float = 1.2


@dataclass
class GestureMachine:
    cfg: GestureConfig = field(default_factory=GestureConfig)
    _pinch_armed: bool = True
    _last_shoot: float = -1e9
    _last_reload: float = -1e9
    _last_hold_event: float = -1e9
    _prev_palm: Point | None = None
    _prev_t: float | None = None
    _hold_kind: GestureEvent | None = None
    _hold_since: float | None = None
    _hold_fired: bool = False

    def reset(self) -> None:
        self.__init__(self.cfg)

    def update(self, lm: list[Point] | None, t: float) -> list[GestureEvent]:
        """Um passo da máquina. lm=None significa mão não detectada."""
        events: list[GestureEvent] = []
        if lm is None:
            self._prev_palm = None
            self._prev_t = None
            self._hold_kind = None
            self._hold_since = None
            return events

        # --- Tiro: pinça com histerese + trava anti-repetição ---
        ratio = pinch_ratio(lm)
        if ratio > self.cfg.pinch_off:
            self._pinch_armed = True
        elif (ratio < self.cfg.pinch_on and self._pinch_armed
              and t - self._last_shoot >= self.cfg.shoot_cooldown_s):
            events.append(GestureEvent.SHOOT)
            self._pinch_armed = False
            self._last_shoot = t

        # --- Recarregar: mão aberta descendo rápido ---
        palm = lm[MIDDLE_MCP]
        if self._prev_palm is not None and self._prev_t is not None:
            dt = t - self._prev_t
            if dt > 0:
                vy = (palm[1] - self._prev_palm[1]) / dt
                if (vy > self.cfg.swipe_speed and is_open_hand(lm)
                        and t - self._last_reload >= self.cfg.swipe_cooldown_s):
                    events.append(GestureEvent.RELOAD)
                    self._last_reload = t
        self._prev_palm, self._prev_t = palm, t

        # --- Gestos segurados: punho=pausa, joinha=start, V=coin ---
        kind = None
        if is_thumbs_up(lm):
            kind = GestureEvent.START
        elif is_v_sign(lm):
            kind = GestureEvent.COIN
        elif is_fist(lm):
            kind = GestureEvent.PAUSE

        if kind is None or kind != self._hold_kind:
            self._hold_kind = kind
            self._hold_since = t if kind else None
            self._hold_fired = False
        elif (not self._hold_fired and self._hold_since is not None
              and t - self._hold_since >= self.cfg.hold_s
              and t - self._last_hold_event >= self.cfg.hold_cooldown_s):
            events.append(kind)
            self._hold_fired = True
            self._last_hold_event = t

        return events
