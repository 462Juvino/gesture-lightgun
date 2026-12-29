"""Máquina de estados dos gestos — testável sem câmera.

Recebe os 21 landmarks da mão (formato MediaPipe, coordenadas 0..1 no
quadro) e um timestamp, e emite eventos discretos:

Padrão igual ao dos jogos de câmera do Rafael:
- ✋ mão aberta apontando = mira/cursor, NUNCA clica por ficar parada
- ✊ punho segurado 1s = CLICK (confirmar em menu), abrir cancela
- ✊⬆ punho levantado pra cima segurado = BACK (Esc/voltar)
- 👉 mão em sinal de arma pra frente (indicador estendido, polegar pra
  cima tipo martelo, resto dobrado) = MIRA pela ponta do indicador
- 🔫 RECUO: flick rápido da mão-arma pra cima (como o coice do tiro,
  polegar abaixando) = SHOOT imediato, rearma ao voltar pra mira
- SHOOT   pinça polegar+indicador — tiro RÁPIDO reserva, sem esperar 1s
  (gestures.shoot_mode: "both" padrão | "recoil" só recuo | "pinch")
- RELOAD  mão aberta descendo rápido (swipe para baixo)
- START   "joinha" segurado · COIN sinal de "V" segurado

Punho 1s é clique de menu/confirmação; dentro do jogo quem atira é o
recuo da mão-arma (e/ou a pinça, conforme shoot_mode). Quem quiser
punho pra tudo usa gestures.fist_mode="all" no config (a pinça desliga
e o punho vira o único clique/tiro).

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
    CLICK = "click"      # ✊ punho segurado 1s (menu/confirmar)
    BACK = "back"        # ✊⬆ punho alto segurado (Esc)
    PAUSE = "back"       # apelido antigo de BACK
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


def is_gun_hand(lm: list[Point]) -> bool:
    """👉 Mão-arma: indicador estendido apontando, médio/anelar/mínimo
    dobrados e polegar pra cima, tipo martelo da arma.

    O polegar "pra cima" é medido em relação à base do indicador, com
    folga: no recuo ele abaixa, e a forma precisa continuar valendo no
    quadro do flick (a máquina também aceita o quadro anterior)."""
    f = fingers_state(lm)
    if not f["index"] or f["middle"] or f["ring"] or f["pinky"]:
        return False
    size = hand_size(lm)
    thumb_up = lm[THUMB_TIP][1] < lm[INDEX_MCP][1] + 0.35 * size
    thumb_out = _dist(lm[THUMB_TIP], lm[INDEX_MCP]) > 0.35 * size
    return thumb_up and thumb_out


def hand_state(lm: list[Point]) -> str:
    """Estado pra preview: 'gun' 👉, 'open' ✋, 'fist' ✊ ou 'other'."""
    if is_gun_hand(lm):
        return "gun"
    if is_fist(lm) or is_thumbs_up(lm):
        return "fist"
    if is_open_hand(lm):
        return "open"
    return "other"


@dataclass
class GestureConfig:
    pinch_on: float = 0.32       # pinça fecha abaixo disso (razão)
    pinch_off: float = 0.48      # e só rearma acima disso (histerese)
    shoot_cooldown_s: float = 0.18
    swipe_speed: float = 1.6     # telas/segundo para baixo (mão aberta)
    swipe_cooldown_s: float = 0.6
    hold_s: float = 0.7          # tempo segurando joinha/V
    hold_cooldown_s: float = 1.2
    fist_click_s: float = 1.0    # ✊ punho segurado = clique (padrão jogos)
    fist_mode: str = "menu"      # menu | all (punho=tudo, sem pinça) | off
    fist_back_max_y: float = 0.32  # punho acima disso (y menor) = voltar
    shoot_mode: str = "both"     # both | recoil (só mão-arma) | pinch
    recoil_speed: float = 1.1    # telas/segundo p/ cima = flick do recuo
    recoil_rearm_speed: float = 0.35  # abaixo disso a mão "voltou à mira"


@dataclass
class GestureMachine:
    cfg: GestureConfig = field(default_factory=GestureConfig)
    _pinch_armed: bool = True
    _last_shoot: float = -1e9
    _last_reload: float = -1e9
    _last_hold_event: float = -1e9
    _prev_palm: Point | None = None
    _prev_t: float | None = None
    _prev_index: Point | None = None
    _prev_gun: bool = False
    _recoil_armed: bool = True
    _hold_kind: GestureEvent | None = None
    _hold_since: float | None = None
    _hold_fired: bool = False
    _last_t: float = 0.0

    def hold_progress(self) -> tuple[GestureEvent, float] | None:
        """(evento, 0..1) do gesto segurado em andamento, p/ anel."""
        if self._hold_kind is None or self._hold_since is None \
                or self._hold_fired:
            return None
        total = self._hold_duration(self._hold_kind)
        frac = (self._last_t - self._hold_since) / max(total, 1e-6)
        return self._hold_kind, min(max(frac, 0.0), 1.0)

    def _hold_duration(self, kind: GestureEvent) -> float:
        if kind in (GestureEvent.CLICK, GestureEvent.BACK):
            return self.cfg.fist_click_s
        return self.cfg.hold_s

    def reset(self) -> None:
        self.__init__(self.cfg)

    def update(self, lm: list[Point] | None, t: float) -> list[GestureEvent]:
        """Um passo da máquina. lm=None significa mão não detectada."""
        events: list[GestureEvent] = []
        self._last_t = t
        if lm is None:
            self._prev_palm = None
            self._prev_t = None
            self._prev_index = None
            self._prev_gun = False
            self._recoil_armed = True
            self._hold_kind = None
            self._hold_since = None
            return events

        gun = is_gun_hand(lm)
        # Velocidade vertical da ponta do indicador (y menor = subindo).
        index_vy = None
        if self._prev_index is not None and self._prev_t is not None:
            dt = t - self._prev_t
            if dt > 0:
                index_vy = (lm[INDEX_TIP][1] - self._prev_index[1]) / dt

        # --- Tiro 1: 🔫 recuo da mão-arma (flick rápido pra cima) ---
        # Vale a forma de arma neste quadro OU no anterior: no flick o
        # polegar abaixa (martelo) e a forma pode "quebrar" no meio.
        if self.cfg.shoot_mode in ("both", "recoil"):
            if index_vy is not None and index_vy > -self.cfg.recoil_rearm_speed:
                self._recoil_armed = True  # mão voltou à posição de mira
            if (index_vy is not None and (gun or self._prev_gun)
                    and index_vy < -self.cfg.recoil_speed
                    and self._recoil_armed
                    and t - self._last_shoot >= self.cfg.shoot_cooldown_s):
                events.append(GestureEvent.SHOOT)
                self._recoil_armed = False
                self._last_shoot = t

        # --- Tiro 2: pinça com histerese + trava anti-repetição ---
        ratio = pinch_ratio(lm)
        if (is_fist(lm) or gun or self.cfg.fist_mode == "all"
                or self.cfg.shoot_mode == "recoil"):
            pass  # punho/mão-arma não atiram por pinça
        elif ratio > self.cfg.pinch_off:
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
        self._prev_index, self._prev_gun = lm[INDEX_TIP], gun

        # --- Gestos segurados: ✊ clique, ✊⬆ voltar, joinha, V ---
        kind = None
        if is_thumbs_up(lm):
            kind = GestureEvent.START
        elif is_v_sign(lm):
            kind = GestureEvent.COIN
        elif is_fist(lm) and self.cfg.fist_mode != "off":
            # Punho alto (levantado pra cima) volta; punho normal clica.
            kind = (GestureEvent.BACK
                    if lm[MIDDLE_MCP][1] < self.cfg.fist_back_max_y
                    else GestureEvent.CLICK)

        if kind is None or kind != self._hold_kind:
            self._hold_kind = kind
            self._hold_since = t if kind else None
            self._hold_fired = False
        elif (not self._hold_fired and self._hold_since is not None
              and t - self._hold_since >= self._hold_duration(kind)
              and t - self._last_hold_event >= self.cfg.hold_cooldown_s):
            events.append(kind)
            self._hold_fired = True
            self._last_hold_event = t

        return events
