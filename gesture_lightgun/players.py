"""Modo 2 jogadores: duas travas de mão, uma por jogador.

Cada jogador calibra/trava a SUA mão, em sequência:
1. P1 (lado esquerdo da preview) levanta a mão e segura — trava.
2. P2 (lado direito) levanta a mão e segura — trava.
3. Jogando: cada trava segue a sua mão (lado + posição +
   continuidade, ver hand_lock.py) e uma detecção nunca é dos dois
   ao mesmo tempo: a atribuição é global (quem está mais perto da
   posição prevista de cada um fica com a mão).

Limite honesto da identidade: se os dois jogam com a MESMA mão
(ex.: os dois com a direita), o rótulo de lado não separa ninguém —
quem separa é a continuidade do movimento. Cruzar as mãos devagar,
ou uma mão sumir atrás da outra e reaparecer do outro lado, pode
trocar os jogadores. Por isso o aviso: cada um no seu lado da
câmera. Recalibrar (tecla h) refaz a sequência P1 → P2.

O rastreador lê no máximo 2 mãos: em 2P cada jogador usa UMA mão
(mira+tiro). Recarga encostando a outra mão e pausa 🙏 são só do
1P; em 2P, recarga é ``--reload-mode down`` (mão aberta descendo)
ou fonte mouse/joystick do P1.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product

from .hand_lock import HandObservation, MainHandLock

# Cores na preview (BGR do OpenCV): P1 verde (a de sempre),
# P2 ciano (o CYAN do tema da tela inicial).
PLAYER_COLORS_BGR = ((0, 255, 0), (245, 214, 56))
PLAYER_NAMES = ("P1", "P2")
# Metade da preview de cada um: P1 esquerda, P2 direita.
PLAYER_HOME = ("ESQUERDA", "DIREITA")


@dataclass
class TwoPlayerResult:
    hands: tuple[HandObservation | None, HandObservation | None]
    states: tuple[str, str]        # waiting | locked | lost, por jogador
    sides: tuple[str | None, str | None]
    just_locked: tuple[bool, bool]
    just_reacquired: tuple[bool, bool]
    calibrating: int | None        # 0 = P1 calibrando, 1 = P2, None = jogando

    @property
    def phase(self) -> str:
        if self.calibrating == 0:
            return "waiting_p1"
        if self.calibrating == 1:
            return "waiting_p2"
        return "playing"

    def banner(self) -> str | None:
        """Texto grande da preview durante a calibração (ou None)."""
        if self.calibrating is None:
            return None
        i = self.calibrating
        return (f"{PLAYER_NAMES[i]} ({PLAYER_HOME[i]}): LEVANTE A MAO "
                "E SEGURE")


class TwoPlayerHandLock:
    """Duas MainHandLock com calibração em sequência e atribuição
    exclusiva das detecções (uma mão nunca é dos dois)."""

    def __init__(self, main_hand: str = "auto") -> None:
        # main_hand (config/--main-hand) fixa a mão do P1; o P2
        # trava a mão que levantar (pode ser a mesma, ex.: direita).
        self.locks = [MainHandLock(main_hand), MainHandLock("auto")]

    @property
    def calibrating(self) -> int | None:
        for i, lock in enumerate(self.locks):
            if lock.state == "waiting":
                return i
        return None

    def recalibrate(self) -> None:
        """Solta as duas travas: calibra de novo P1, depois P2."""
        for lock in self.locks:
            lock.recalibrate()

    def update(self, hands, t: float) -> TwoPlayerResult:
        obs = [self.locks[0].coerce(h) for h in (hands or [])]
        calibrating = self.calibrating
        if calibrating == 0:
            # Só o P1 calibra; a mão do P2 ainda não vale nada.
            result = self.locks[0].update(
                self._calibration_candidates(obs, 0), t)
            return self._result([result, None])
        if calibrating == 1:
            # P1 já travado segue a mão dele; o que sobrar é do P2
            # calibrar (a mão do P1 nunca vira candidata do P2).
            mine = self._assign_locked(obs, t, players=(0,))
            p1_obs = [obs[mine[0]]] if mine[0] is not None else []
            rest = [o for i, o in enumerate(obs) if i != mine[0]]
            r1 = self.locks[0].update(p1_obs, t)
            r2 = self.locks[1].update(
                self._calibration_candidates(rest, 1), t)
            return self._result([r1, r2])
        # Jogando: atribuição global exclusiva, depois cada trava
        # só enxerga a mão que foi atribuída a ela.
        assigned = self._assign_locked(obs, t, players=(0, 1))
        results = []
        for i, lock in enumerate(self.locks):
            mine = [obs[assigned[i]]] if assigned[i] is not None else []
            results.append(lock.update(mine, t))
        return self._result(results)

    # --- internos -------------------------------------------------
    def _result(self, results) -> TwoPlayerResult:
        hands, states, sides, locked, reacquired = [], [], [], [], []
        for i, result in enumerate(results):
            if result is None:  # ainda nem chegou a vez dele
                hands.append(None)
                states.append("waiting")
                sides.append(None)
                locked.append(False)
                reacquired.append(False)
            else:
                hands.append(result.main)
                states.append(result.state)
                sides.append(result.side)
                locked.append(result.just_locked)
                reacquired.append(result.just_reacquired)
        return TwoPlayerResult(tuple(hands), tuple(states), tuple(sides),
                               tuple(locked), tuple(reacquired),
                               self.calibrating)

    def _calibration_candidates(self, obs, player: int):
        """Mãos que o jogador pode travar agora.

        Se há mão levantada na metade dele da preview, só ela(s)
        vale(m): o outro jogador com a mão levantada do lado dele
        não é travado no lugar. Sem mão levantada na metade dele,
        vale qualquer levantada (enquadramento torto não trava o
        jogo) — o aviso de cada um no seu lado continua valendo."""
        lock = self.locks[player]
        raised = [o for o in obs if o.palm[1] <= lock.raised_max_y]
        home = [o for o in raised
                if (o.palm[0] < 0.5) == (player == 0)]
        return home if home else obs

    def _assign_locked(self, obs, t: float, players) -> dict:
        """Atribuição exclusiva jogador -> índice da detecção.

        Maximiza quantos jogadores ficam com mão e, entre essas,
        minimiza o custo total (distância à posição prevista de
        cada trava). Empate de custo: prefere a mão na metade do
        jogador (desempate mínimo, não briga com a continuidade)."""
        best, best_key = {}, None
        # Cada jogador: nenhuma mão ou uma detecção distinta.
        choices = [None] + list(range(len(obs)))
        for combo in product(choices, repeat=len(players)):
            picked = [i for i in combo if i is not None]
            if len(set(picked)) != len(picked):
                continue  # mesma detecção p/ dois jogadores: não
            matched, cost = 0, 0.0
            for player, idx in zip(players, combo):
                if idx is None:
                    continue
                lock = self.locks[player]
                if not lock.accepts(obs[idx], t):
                    matched = -1  # atribuição inválida
                    break
                matched += 1
                cost += lock.assignment_cost(obs[idx], t)
                if (obs[idx].palm[0] < 0.5) != (player == 0):
                    cost += 0.01  # desempate: cada um no seu lado
            if matched < 0:
                continue
            key = (matched, -cost)
            if best_key is None or key > best_key:
                best_key = key
                best = dict(zip(players, combo))
        return {p: best.get(p) for p in players}
