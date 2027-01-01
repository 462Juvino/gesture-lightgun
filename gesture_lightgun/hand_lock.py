"""Trava da mão principal (mão da mira) — testável sem câmera.

Problema (até a v0.6): valia ``hands[0]``, a ordem que o MediaPipe
devolvesse. Ao cruzar as mãos, ou quando a mão da mira sumia e a outra
aparecia perto, a mira/menu "pulavam" para a outra mão.

Regra v0.7:
- Calibração inicial: levante a mão da mira e segure um instante.
  Com ``main_hand="right"|"left"`` (config/``--main-hand``) só aquela
  mão trava; em ``"auto"`` trava a mão levantada (se as duas subirem
  juntas na mesma altura, espera uma se destacar).
- Travada, a identidade é lado (handedness do MediaPipe) + posição +
  continuidade (posição prevista pela velocidade). A outra mão nunca
  rouba mira/menu: ela só serve à recarga (encostar no punho) e à
  pausa 🙏, como ``other``.
- Se a mão da mira some, espera: mira congelada, nenhum gesto da
  outra mão vale. Quando a MESMA mão (mesmo lado) reaparece, retoma
  dela — mesmo que reapareça em outro lugar do quadro.
- Trocar de mão: tecla ``h`` na preview (recalibra: levante a outra)
  ou ``--main-hand``/config na próxima abertura.

Rótulo de lado com confiança baixa ou ausente vira "desconhecido":
aí só a continuidade aceita a mão (perto da posição prevista); mão
de lado oposto ao travado nunca é aceita, mesmo colada na mira.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .gestures import MIDDLE_MCP, Point

_SIDE_ALIASES = {
    "right": "right", "direita": "right", "r": "right",
    "left": "left", "esquerda": "left", "l": "left",
}


def normalize_side(value: str | None) -> str | None:
    """'Left'/'direita'/... -> 'left'/'right'; resto -> None."""
    if not value:
        return None
    return _SIDE_ALIASES.get(str(value).strip().lower())


def normalize_preferred(value: str | None) -> str:
    """Preferência de config/CLI: 'auto' | 'right' | 'left'."""
    if value is None or str(value).strip().lower() in ("", "auto"):
        return "auto"
    side = normalize_side(value)
    if side is None:
        raise ValueError(
            "main_hand deve ser 'auto', 'right'/'direita' ou "
            f"'left'/'esquerda' (recebido: {value!r})")
    return side


def anatomical_side(label: str | None, mirrored: bool) -> str | None:
    """Lado anatômico do jogador a partir do rótulo do MediaPipe.

    Teste real (Rafael, câmera espelhada padrão): levantou a mão
    DIREITA e o programa falou "left". Com o quadro espelhado antes
    de rastrear, o rótulo vem invertido p/ o usuário — inverte aqui
    p/ direita dele ser "right"/DIREITA. Sem espelho
    (``--no-mirror``), o rótulo já é o lado real.
    """
    side = normalize_side(label)
    if side is None or not mirrored:
        return side
    return "left" if side == "right" else "right"


@dataclass
class HandObservation:
    """Uma mão detectada: landmarks + lado (se o rastreador souber)."""
    landmarks: list[Point]
    side: str | None = None        # 'right' | 'left' | None
    side_score: float = 1.0

    @property
    def palm(self) -> Point:
        return self.landmarks[MIDDLE_MCP]


@dataclass
class LockResult:
    main: HandObservation | None   # mão da mira (None = esperando)
    other: HandObservation | None  # outra mão: só recarga/pausa
    state: str                     # 'waiting' | 'locked' | 'lost'
    side: str | None = None        # lado travado, se conhecido
    just_locked: bool = False      # calibração inicial concluiu agora
    just_reacquired: bool = False  # mesma mão voltou após sumir


def _dist(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


@dataclass
class MainHandLock:
    preferred: str = "auto"        # auto | right | left
    lock_hold_s: float = 0.3       # segurar levantada p/ travar
    raised_max_y: float = 0.55     # palma acima disso = levantada
    min_side_score: float = 0.6    # abaixo disso o lado é desconhecido
    # Continuidade p/ mão sem lado confiável: perto da posição prevista.
    continuity_base: float = 0.20
    continuity_speed: float = 1.5  # folga extra por segundo sem ver
    continuity_max: float = 0.50
    # Debounce do "voltou": sumir por um piscar (< isto) e reaparecer
    # não é transição real — não loga (spam no teste real do Rafael).
    reacquire_min_lost_s: float = 0.5

    state: str = field(default="waiting", init=False)
    side: str | None = field(default=None, init=False)
    _last_palm: Point | None = field(default=None, init=False)
    _velocity: Point = field(default=(0.0, 0.0), init=False)
    _last_seen_t: float | None = field(default=None, init=False)
    _candidate_side: str | None = field(default=None, init=False)
    _candidate_palm: Point | None = field(default=None, init=False)
    _candidate_since: float | None = field(default=None, init=False)
    _lost_since: float | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.preferred = normalize_preferred(self.preferred)

    # --- controle -------------------------------------------------
    def recalibrate(self, preferred: str | None = None) -> None:
        """Solta a trava: a próxima mão levantada vira a da mira.

        Sem argumento, volta ao modo auto nesta sessão (levante a mão
        que quiser, mesmo se o config fixava um lado)."""
        if preferred is not None:
            self.preferred = normalize_preferred(preferred)
        else:
            self.preferred = "auto"
        self.state = "waiting"
        self.side = None
        self._last_palm = None
        self._velocity = (0.0, 0.0)
        self._last_seen_t = None
        self._candidate_side = None
        self._candidate_palm = None
        self._candidate_since = None
        self._lost_since = None

    # --- passo principal ------------------------------------------
    def update(self, hands, t: float) -> LockResult:
        obs = [self.coerce(h) for h in (hands or [])]
        if self.state == "waiting":
            return self._update_waiting(obs, t)
        return self._update_locked(obs, t)

    def coerce(self, hand) -> HandObservation:
        """Normaliza uma detecção (lado sem confiança vira None)."""
        if isinstance(hand, HandObservation):
            side = normalize_side(hand.side)
            if hand.side_score < self.min_side_score:
                side = None
            return HandObservation(hand.landmarks, side, hand.side_score)
        return HandObservation(list(hand))  # só landmarks, sem lado

    # --- identidade (usado também pelo modo 2 jogadores) ----------
    def predicted_palm(self, t: float) -> Point | None:
        """Onde a mão travada deve estar agora (posição + velocidade)."""
        if self._last_palm is None:
            return None
        dt = 0.0 if self._last_seen_t is None else max(
            t - self._last_seen_t, 0.0)
        step = min(dt, 0.5)  # previsão curta, sem extrapolar longe
        return (self._last_palm[0] + self._velocity[0] * step,
                self._last_palm[1] + self._velocity[1] * step)

    def _continuity_gate(self, t: float) -> float:
        dt = 0.0 if self._last_seen_t is None else max(
            t - self._last_seen_t, 0.0)
        return min(self.continuity_base + self.continuity_speed * dt,
                   self.continuity_max)

    def accepts(self, obs: HandObservation, t: float) -> bool:
        """Esta detecção pode ser a mão travada? (só já travada)

        Mesmo lado: sim, onde reaparecer. Lado oposto: nunca.
        Sem lado confiável (ou trava sem lado): só por continuidade,
        perto da posição prevista."""
        if self.state == "waiting":
            return False
        if self.side is not None and obs.side is not None:
            return obs.side == self.side
        predicted = self.predicted_palm(t)
        return (predicted is not None
                and _dist(obs.palm, predicted)
                <= self._continuity_gate(t))

    def assignment_cost(self, obs: HandObservation, t: float) -> float:
        """Custo de atribuir esta detecção à trava (menor = mais a
        mesma mão): distância até a posição prevista. No 2P, quando
        os dois usam a mesma mão (ex.: os dois a direita), é a
        continuidade que separa quem é quem."""
        predicted = self.predicted_palm(t)
        if predicted is None:
            return 0.0
        return _dist(obs.palm, predicted)

    # --- calibração inicial ---------------------------------------
    def _update_waiting(self, obs: list[HandObservation],
                        t: float) -> LockResult:
        raised = [o for o in obs if o.palm[1] <= self.raised_max_y]
        if self.preferred != "auto":
            raised = [o for o in raised if o.side == self.preferred]
        candidate = None
        if raised:
            raised.sort(key=lambda o: o.palm[1])  # a mais alta primeiro
            candidate = raised[0]
            # Auto com as duas levantadas na mesma altura: ambíguo,
            # espera uma se destacar (não chuta a mão da mira).
            if (self.preferred == "auto" and len(raised) > 1
                    and raised[1].side is not None
                    and raised[1].side != candidate.side
                    and raised[1].palm[1] - candidate.palm[1] < 0.05):
                candidate = None
        if candidate is None:
            self._candidate_since = None
            self._candidate_palm = None
            self._candidate_side = None
            return LockResult(None, None, "waiting")
        same = (
            self._candidate_since is not None
            and (candidate.side is None or self._candidate_side is None
                 or candidate.side == self._candidate_side)
            and self._candidate_palm is not None
            and _dist(candidate.palm, self._candidate_palm) <= 0.20)
        if not same:
            self._candidate_since = t
            self._candidate_side = candidate.side
        self._candidate_palm = candidate.palm
        if t - self._candidate_since < self.lock_hold_s:
            return LockResult(None, None, "waiting",
                              side=candidate.side)
        # Travou: esta é a mão da mira até recalibrar.
        self.state = "locked"
        self.side = candidate.side
        self._last_palm = candidate.palm
        self._velocity = (0.0, 0.0)
        self._last_seen_t = t
        self._candidate_since = None
        other = self._pick_other(obs, candidate)
        return LockResult(candidate, other, "locked", side=self.side,
                          just_locked=True)

    # --- travada: seguir a mesma, nunca roubar --------------------
    def _update_locked(self, obs: list[HandObservation],
                       t: float) -> LockResult:
        dt = 0.0 if self._last_seen_t is None else max(
            t - self._last_seen_t, 0.0)
        predicted = self.predicted_palm(t)
        candidates = [o for o in obs if self.accepts(o, t)]
        if not candidates:
            if self.state != "lost":
                self._lost_since = t  # só a transição marca o início
            self.state = "lost"
            # Outra mão pode estar visível, mas sem a principal ela
            # não mira, não clica, não recarrega e não pausa sozinha.
            return LockResult(None, None, "lost", side=self.side)
        # Entre candidatas (ex.: duplicata do mesmo lado), a mais
        # perto da posição prevista é a mesma mão (continuidade).
        main = min(candidates,
                   key=lambda o: _dist(o.palm, predicted)
                   if predicted is not None else 0.0)
        was_lost = self.state == "lost"
        # Só transição real conta como "voltou": piscou (< debounce)
        # e reapareceu não loga; sumiu de verdade, loga uma vez.
        reacquired = (was_lost and self._lost_since is not None
                      and t - self._lost_since
                      >= self.reacquire_min_lost_s)
        self._lost_since = None
        if self.side is None and main.side is not None:
            self.side = main.side  # aprendeu o lado: trava mais forte
        if (self._last_palm is not None and 0 < dt <= 0.5
                and not was_lost):
            vx = (main.palm[0] - self._last_palm[0]) / dt
            vy = (main.palm[1] - self._last_palm[1]) / dt
            speed = math.hypot(vx, vy)
            if speed > 2.0:  # teto: ruído não vira previsão maluca
                vx, vy = vx * 2.0 / speed, vy * 2.0 / speed
            self._velocity = (0.5 * self._velocity[0] + 0.5 * vx,
                              0.5 * self._velocity[1] + 0.5 * vy)
        elif was_lost:
            self._velocity = (0.0, 0.0)
        self.state = "locked"
        self._last_palm = main.palm
        self._last_seen_t = t
        return LockResult(main, self._pick_other(obs, main), "locked",
                          side=self.side, just_reacquired=reacquired)

    @staticmethod
    def _pick_other(obs: list[HandObservation],
                    main: HandObservation) -> HandObservation | None:
        rest = [o for o in obs if o is not main]
        if not rest:
            return None
        # A outra mais perto da principal: parceira de recarga/pausa.
        return min(rest, key=lambda o: _dist(o.palm, main.palm))
