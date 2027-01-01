"""Máquina de estados dos gestos — testável sem câmera.

Recebe os 21 landmarks da mão (formato MediaPipe, coordenadas 0..1 no
quadro) e um timestamp, e emite eventos discretos:

Padrão novo dos jogos de câmera do Rafael (Pato na Mira, v0.5):
- JOGO: ✊ punho fechado MIRA (centro da palma, proporcional:
  centro da câmera = centro da tela); ✋ ABRIU a mão = SHOOT.
  Mirar fechado parado/abaixado nunca atira; pinça fora do padrão.
- MENU: ✋ mão aberta sobre o botão arma, ✊ fechar clica.
  Chegar já de punho fechado não faz nada; coçar/mexer rápido desarma;
  ✊⬆ punho alto segurado = BACK (Esc/voltar).
- 🙏 duas mãos juntas no peito seguradas = PAUSE deliberada.
  Mirar com uma mão nunca pausa.
- Opções: shoot_mode "recoil" (flick mão-arma/objeto), "pinch"
  (pinça, só se escolher) ou "both" (abrir + recuo).
- RELOAD (v0.6): outra mão encosta/perto do punho que mira, toque
  breve = recarrega uma vez; afastar rearma. Pausa é diferente:
  🙏 duas mãos ABERTAS juntas no peito seguradas 2,5s.
  reload_mode "down" = mão aberta descendo rápido; "off" desliga.
- 👍 joinha segurado 0,5s = START (1) · 👎 polegar p/ baixo
  segurado 0,5s = COIN (5), uma vez por gesto.
- Histerese abrir/fechar: abrir = 3+ dedos estendidos, punho = 0;
  1-2 dedos é zona morta (nem mira armada, nem tiro). Tremida da
  leitura entre aberta e meio-aberta não repete o tiro, e fechar
  pela metade não rearma: só punho fechado de verdade rearma.
  Limiares em GestureConfig (open_min_fingers/fist_max_fingers),
  sempre com folga entre eles.

Contexto menu/jogo é explícito (tecla M na preview / --context):
o mesmo fechar/abrir não pode ser clique e tiro ao mesmo tempo.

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
    CLICK = "click"      # menu: aberta armou, fechar clicou
    BACK = "back"        # ✊⬆ punho alto segurado (Esc)
    PAUSE = "pause"      # 🙏 mãos juntas no peito seguradas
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


def is_thumbs_down(lm: list[Point]) -> bool:
    """👎 Polegar p/ baixo: dedos fechados, polegar bem abaixo da
    base dos dedos (punho comum de mira não passa nisso)."""
    if sum(fingers_state(lm).values()) > 0:
        return False
    size = hand_size(lm)
    return (lm[THUMB_TIP][1] > lm[MIDDLE_MCP][1] + 0.5 * size
            and lm[THUMB_TIP][1] > lm[THUMB_IP][1])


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
    if is_thumbs_up(lm):
        return "thumbs_up"
    if is_thumbs_down(lm):
        return "thumbs_down"
    if is_fist(lm):
        return "fist"
    if is_open_hand(lm):
        return "open"
    return "other"


@dataclass
class HelpMenuToggle:
    """✋⬆ Mão principal ABERTA p/ cima segurada 0,7s abre/fecha ajuda.

    Repetir o gesto fecha. Não confunde com os outros:
    - Tiro é punho->abrir na mira: se abriu JÁ alta, esse episódio
      é tiro e NÃO arma a ajuda. Mas mão que já está aberta subindo
      (abriu embaixo e levantou aberta) conta — limiar de altura
      baixo (palma na metade de cima) e só 0,7s, fácil de acertar.
    - Pausa 🙏 é as duas juntas no peito (y baixo, mãos perto):
      ajuda exige mão alta e a outra longe.
    - Recarga é outra mão encostando no punho fechado: ajuda exige
      mão aberta e a outra longe.
    - Voltar é punho alto segurado: ajuda exige mão aberta.
    Uma vez por episódio: segurar aberto alto não fica alternando;
    baixar (ou fechar) rearma.
    """
    hold_s: float = 0.7
    high_max_y: float = 0.42    # palma na metade de cima = mão alta
    rearm_min_y: float = 0.50   # baixar além disso rearma
    other_min_dist: float = 0.25  # outra mão longe (sem pausa/recarga)

    visible: bool = field(default=False, init=False)
    _since: float | None = field(default=None, init=False)
    _latched: bool = field(default=False, init=False)
    _blocked: bool = field(default=False, init=False)
    _was_fist: bool = field(default=False, init=False)
    _last_t: float = field(default=0.0, init=False)

    def progress(self) -> float | None:
        """0..1 do segurar p/ abrir/fechar (anel na preview)."""
        if self._since is None:
            return None
        frac = (self._last_t - self._since) / max(self.hold_s, 1e-6)
        return min(max(frac, 0.0), 1.0)

    def update(self, lm: list[Point] | None, t: float,
               second_hand: list[Point] | None = None) -> bool:
        """True só no quadro em que alternou (abriu ou fechou)."""
        self._last_t = t
        if lm is None:
            self._since = None  # sumiu: não alterna; latch persiste
            return False
        palm = lm[MIDDLE_MCP]
        if is_fist(lm):
            self._was_fist = True
            self._since = None
            self._latched = False   # fechar rearma p/ próximo episódio
            self._blocked = False
            return False
        if not is_open_hand(lm):
            self._since = None
            return False
        # Mão aberta a partir daqui.
        if palm[1] >= self.rearm_min_y:
            self._was_fist = False
            self._blocked = False
            self._latched = False   # baixou: rearma
            self._since = None
            return False
        if self._was_fist:
            # Punho->abrir JÁ alto = tiro: bloqueia este episódio.
            # Abriu embaixo e subiu já aberta: conta p/ ajuda.
            self._blocked = palm[1] <= self.high_max_y
            self._was_fist = False
        other_far = (second_hand is None or _dist(
            palm, second_hand[MIDDLE_MCP]) > self.other_min_dist)
        if palm[1] > self.high_max_y or not other_far \
                or self._blocked or self._latched:
            self._since = None
            return False
        if self._since is None:
            self._since = t
            return False
        if t - self._since >= self.hold_s:
            self.visible = not self.visible
            self._latched = True
            self._since = None
            return True
        return False


@dataclass
class GestureConfig:
    pinch_on: float = 0.32       # pinça fecha abaixo disso (razão)
    pinch_off: float = 0.48      # e só rearma acima disso (histerese)
    shoot_cooldown_s: float = 0.18
    swipe_speed: float = 1.6     # telas/segundo para baixo (mão aberta)
    swipe_cooldown_s: float = 0.6
    hold_s: float = 0.5          # 👍 START / 👎 COIN segurados
    hold_cooldown_s: float = 1.2
    fist_click_s: float = 0.3    # menu: fechar segurado isso = clique
    menu_arm_s: float = 0.22     # menu: mão aberta parada arma o clique
    menu_arm_max_speed: float = 0.8  # telas/s; coçar/mexer rápido desarma
    fist_mode: str = "menu"      # legado: menu|all|off (off sem clique/back)
    fist_back_max_y: float = 0.32  # punho acima disso (y menor) = voltar
    fist_back_s: float = 1.0     # punho alto segurado = voltar
    shoot_mode: str = "open"     # open | recoil | pinch | both(open+recoil)
    context: str = "game"        # game | menu (tecla M alterna)
    pause_hold_s: float = 2.5    # 🙏 mãos juntas no peito = pausa
    pause_max_dist: float = 0.18 # distância máx. entre palmas (quadro)
    pause_min_y: float = 0.35    # peito: abaixo do rosto (y maior)
    recoil_speed: float = 1.1    # telas/segundo p/ cima = flick do recuo
    recoil_rearm_speed: float = 0.35  # abaixo disso a mão "voltou à mira"
    reload_mode: str = "hands"   # hands | down | off
    reload_max_dist: float = 0.22  # outra mão perto do punho = recarga
    reload_rearm_dist: float = 0.32  # afastar além disso rearma
    reload_touch_s: float = 0.08  # toque breve, sem segurar
    # Histerese abrir/fechar (dedos estendidos de 4): aberta a
    # partir de open_min_fingers, punho até fist_max_fingers; entre
    # os dois é zona morta. A folga é obrigatória (sem ela, leitura
    # tremendo no limiar atiraria/rearmaria sem parar).
    open_min_fingers: int = 3
    fist_max_fingers: int = 0

    def __post_init__(self) -> None:
        if not 0 <= self.fist_max_fingers < self.open_min_fingers <= 4:
            raise ValueError(
                "histerese: precisa 0 <= fist_max_fingers < "
                "open_min_fingers <= 4 (recebido: "
                f"fist_max_fingers={self.fist_max_fingers}, "
                f"open_min_fingers={self.open_min_fingers})")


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
    _was_fist: bool = False
    _open_since: float | None = None
    _menu_armed: bool = False
    _menu_close_since: float | None = None
    _menu_click_fired: bool = False
    _pause_since: float | None = None
    _pause_fired: bool = False
    _reload_armed: bool = True
    _reload_since: float | None = None

    @property
    def context(self) -> str:
        return self.cfg.context

    def _is_open(self, lm: list[Point]) -> bool:
        """Aberta pelos limiares da histerese (padrão: 3+ dedos)."""
        return sum(fingers_state(lm).values()) \
            >= self.cfg.open_min_fingers

    def _is_fist(self, lm: list[Point]) -> bool:
        """Punho pelos limiares da histerese (padrão: 0 dedos)."""
        return sum(fingers_state(lm).values()) \
            <= self.cfg.fist_max_fingers

    def set_context(self, context: str) -> None:
        if context not in ("game", "menu"):
            raise ValueError("contexto deve ser 'game' ou 'menu'")
        self.cfg.context = context
        self._menu_armed = False
        self._menu_close_since = None
        self._open_since = None
        self._was_fist = False

    def hold_progress(self) -> tuple[GestureEvent, float] | None:
        if self._pause_since is not None and not self._pause_fired:
            frac = (self._last_t - self._pause_since) / self.cfg.pause_hold_s
            return GestureEvent.PAUSE, min(max(frac, 0.0), 1.0)
        if self._hold_kind is None or self._hold_since is None \
                or self._hold_fired:
            return None
        total = self._hold_duration(self._hold_kind)
        frac = (self._last_t - self._hold_since) / max(total, 1e-6)
        return self._hold_kind, min(max(frac, 0.0), 1.0)

    def _hold_duration(self, kind: GestureEvent) -> float:
        if kind is GestureEvent.BACK:
            return self.cfg.fist_back_s
        return self.cfg.hold_s

    def reset(self) -> None:
        cfg = self.cfg
        self.__init__(cfg)

    def update(self, lm: list[Point] | None, t: float,
               second_hand: list[Point] | None = None) -> list[GestureEvent]:
        """Um passo. lm=None sem mão; second_hand p/ pausa 🙏."""
        events: list[GestureEvent] = []
        self._last_t = t
        # --- Pausa deliberada: duas mãos juntas no peito, segurada ---
        if lm is not None and second_hand is not None:
            p1, p2 = lm[MIDDLE_MCP], second_hand[MIDDLE_MCP]
            just_shot = self._was_fist and self._is_open(lm)
            together = (not just_shot and self._is_open(lm) and self._is_open(second_hand)
                        and _dist(p1, p2) <= self.cfg.pause_max_dist
                        and p1[1] >= self.cfg.pause_min_y
                        and p2[1] >= self.cfg.pause_min_y)
            if together:
                if self._pause_since is None:
                    self._pause_since, self._pause_fired = t, False
                elif (not self._pause_fired
                      and t - self._pause_since >= self.cfg.pause_hold_s):
                    events.append(GestureEvent.PAUSE)
                    self._pause_fired = True
                return events  # mãos juntas não miram/atiram/clicam
            self._pause_since = None
        else:
            self._pause_since = None

        # --- Recarga: outra mão encosta no punho que mira (toque breve) ---
        if (self.cfg.context == "game" and self.cfg.reload_mode == "hands"
                and lm is not None and self._is_fist(lm)):
            if second_hand is None:
                self._reload_armed = True
                self._reload_since = None
            else:
                d = _dist(lm[MIDDLE_MCP], second_hand[MIDDLE_MCP])
                if d > self.cfg.reload_rearm_dist:
                    self._reload_armed = True
                    self._reload_since = None
                elif d <= self.cfg.reload_max_dist and self._reload_armed:
                    if self._reload_since is None:
                        self._reload_since = t
                    elif t - self._reload_since >= self.cfg.reload_touch_s:
                        events.append(GestureEvent.RELOAD)
                        self._last_reload = t
                        self._reload_armed = False
                        self._reload_since = None
                        self._was_fist = True  # segue mirando fechado
                        return events  # recarregou: não atira/pausa junto
                elif d > self.cfg.reload_max_dist:
                    self._reload_since = None
        elif second_hand is None:
            self._reload_armed = True
            self._reload_since = None

        if lm is None:
            self._prev_palm = self._prev_t = self._prev_index = None
            self._prev_gun = False
            self._recoil_armed = True
            self._hold_kind = self._hold_since = None
            self._was_fist = False
            self._open_since = None
            self._menu_armed = False
            self._menu_close_since = None
            return events

        gun = is_gun_hand(lm)
        fist = self._is_fist(lm)
        open_hand = self._is_open(lm)
        palm = lm[MIDDLE_MCP]
        speed = None
        index_vy = None
        if self._prev_palm is not None and self._prev_t is not None:
            dt = t - self._prev_t
            if dt > 0:
                speed = _dist(palm, self._prev_palm) / dt
                index_vy = (lm[INDEX_TIP][1] - self._prev_index[1]) / dt

        if self.cfg.context == "game":
            # ✊ mira -> ✋ abriu atira (transição, uma vez por abertura)
            if (self.cfg.shoot_mode in ("open", "both") and self._was_fist
                    and open_hand
                    and t - self._last_shoot >= self.cfg.shoot_cooldown_s):
                events.append(GestureEvent.SHOOT)
                self._last_shoot = t
            # 🔫 recuo: só opção explícita
            if self.cfg.shoot_mode in ("recoil", "both"):
                if index_vy is not None and index_vy > -self.cfg.recoil_rearm_speed:
                    self._recoil_armed = True
                if (index_vy is not None and (gun or self._prev_gun)
                        and index_vy < -self.cfg.recoil_speed
                        and self._recoil_armed
                        and t - self._last_shoot >= self.cfg.shoot_cooldown_s):
                    events.append(GestureEvent.SHOOT)
                    self._recoil_armed = False
                    self._last_shoot = t
            # 🤏 pinça: só opção explícita, nunca padrão
            if self.cfg.shoot_mode == "pinch" and not fist and not gun:
                ratio = pinch_ratio(lm)
                if ratio > self.cfg.pinch_off:
                    self._pinch_armed = True
                elif (ratio < self.cfg.pinch_on and self._pinch_armed
                      and t - self._last_shoot >= self.cfg.shoot_cooldown_s):
                    events.append(GestureEvent.SHOOT)
                    self._pinch_armed = False
                    self._last_shoot = t
            # Reload: mão aberta JÁ aberta descendo rápido (abrir p/ atirar
            # não recarrega junto)
            if (self.cfg.reload_mode == "down" and open_hand
                    and self._open_since is not None
                    and t - self._open_since > 0.3 and index_vy is not None
                    and speed is not None):
                vy = (palm[1] - self._prev_palm[1]) / max(t - self._prev_t, 1e-6)
                if (vy > self.cfg.swipe_speed
                        and t - self._last_reload >= self.cfg.swipe_cooldown_s):
                    events.append(GestureEvent.RELOAD)
                    self._last_reload = t
        else:  # menu
            if open_hand:
                self._menu_close_since = None
                self._menu_click_fired = False
                if speed is not None and speed > self.cfg.menu_arm_max_speed:
                    self._menu_armed = False  # coçar/mexer rápido desarma
                    self._open_since = t
                elif (self._open_since is not None
                      and t - self._open_since >= self.cfg.menu_arm_s):
                    self._menu_armed = True
            elif fist:
                # Chegar já fechado: _menu_armed False -> nada acontece.
                if self._menu_armed and self.cfg.fist_mode != "off":
                    if self._menu_close_since is None:
                        self._menu_close_since = t
                    elif (not self._menu_click_fired
                          and t - self._menu_close_since >= self.cfg.fist_click_s):
                        events.append(GestureEvent.CLICK)
                        self._menu_click_fired = True
                        self._menu_armed = False
            else:
                self._menu_armed = False
                self._menu_close_since = None

        if open_hand:
            if self._open_since is None:
                self._open_since = t
        else:
            self._open_since = None
        # Histerese com memória: punho/aberta definidos mudam o
        # estado; a zona morta (1-2 dedos) PRESERVA o anterior.
        # Abrir devagar (punho -> 2 dedos -> aberta) atira, e
        # tremida aberta -> 2 dedos -> aberta não repete o tiro.
        if fist:
            self._was_fist = True
        elif open_hand:
            self._was_fist = False
        self._prev_palm, self._prev_t = palm, t
        self._prev_index, self._prev_gun = lm[INDEX_TIP], gun

        # --- Segurados: ✊⬆ voltar (menu), 👍 Start, 👎 Coin ---
        kind = None
        if is_thumbs_up(lm):
            kind = GestureEvent.START
        elif is_thumbs_down(lm):
            kind = GestureEvent.COIN
        elif (fist and self.cfg.context == "menu"
              and self.cfg.fist_mode != "off"
              and not self._menu_armed
              and palm[1] < self.cfg.fist_back_max_y):
            kind = GestureEvent.BACK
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
