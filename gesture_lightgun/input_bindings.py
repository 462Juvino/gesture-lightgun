"""Fontes de tiro/recarga/start/coin (v0.14): gesto, mouse, joystick.

A mira continua sempre na mão (câmera). Cada ação pode vir de uma
combinação de fontes:
- gesto: o gesto de sempre (abriu atira, outra mão recarrega,
  joinha start, polegar baixo coin);
- mouse: clique físico (ex.: mouse sem fio na outra mão) — o clique
  passa direto pro jogo onde a mira da mão está, o programa não
  atrapalha nem duplica;
- joystick: botão de controle mapeado na tela inicial (aperte o
  botão p/ mapear); o programa traduz p/ clique/tecla na mira.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

ACTIONS = ("shoot", "reload", "start", "coin")
ACTION_LABELS = {"shoot": "🔫 Atirar", "reload": "🔄 Recarregar",
                 "start": "▶ Start", "coin": "🪙 Coin/ficha"}
MOUSE_BUTTONS = (None, "left", "right", "middle")
MOUSE_LABELS = {None: "Mouse: não", "left": "Mouse: esquerdo",
                "right": "Mouse: direito", "middle": "Mouse: meio"}


@dataclass
class ActionSource:
    gesture: bool = True
    mouse: str | None = None        # None | left | right | middle
    gamepad_button: str | None = None   # ex.: "A", "RB", "BTN_SOUTH"
    gamepad_name: str | None = None

    def describe(self) -> str:
        parts = []
        if self.gesture:
            parts.append("gesto")
        if self.mouse:
            parts.append({"left": "clique esquerdo",
                          "right": "clique direito",
                          "middle": "clique do meio"}[self.mouse])
        if self.gamepad_button:
            parts.append(f"joystick botão {self.gamepad_button}")
        return " + ".join(parts) if parts else "desligado"


@dataclass
class InputBindings:
    shoot: ActionSource = field(default_factory=ActionSource)
    reload: ActionSource = field(default_factory=ActionSource)
    start: ActionSource = field(default_factory=ActionSource)
    coin: ActionSource = field(default_factory=ActionSource)

    def get(self, action: str) -> ActionSource:
        return getattr(self, action)

    @classmethod
    def from_dict(cls, data: dict | None) -> "InputBindings":
        out = cls()
        if not isinstance(data, dict):
            return out
        for action in ACTIONS:
            raw = data.get(action)
            if isinstance(raw, dict):
                src = ActionSource(**{k: v for k, v in raw.items()
                                      if k in ActionSource.__dataclass_fields__})
                if src.mouse not in MOUSE_BUTTONS:
                    src.mouse = None
                setattr(out, action, src)
        return out

    def to_dict(self) -> dict:
        return asdict(self)

    def apply_preset(self, preset: str) -> None:
        """Presets da tela inicial (combinações continuam editáveis)."""
        if preset == "gesture":
            for a in ACTIONS:
                s = self.get(a)
                s.gesture, s.mouse = True, None
        elif preset == "mouse":
            # Mão mira, mouse sem fio atira/recarrega; gesto sai do
            # tiro/recarga p/ não duplicar. Start/coin seguem gesto.
            self.shoot.gesture, self.shoot.mouse = False, "left"
            self.reload.gesture, self.reload.mouse = False, "right"
            self.start.gesture = self.coin.gesture = True
        elif preset == "gamepad":
            # Botões são mapeados apertando; gesto do tiro sai quando
            # mapear (tela inicial desliga ao capturar).
            self.shoot.gesture = False
            self.reload.gesture = False


def gesture_allowed(bindings: InputBindings, event_value: str) -> bool:
    """Evento de gesto vale? Ações configuráveis respeitam a fonte;
    clique de menu/pausa/voltar sempre valem."""
    if event_value in ACTIONS:
        return bindings.get(event_value).gesture
    return True


class EdgeDetector:
    """Botões apertados (conjunto) -> ações novas (só na borda)."""

    def __init__(self, bindings: InputBindings):
        self.bindings = bindings
        self._prev_gamepad: set[str] = set()
        self._prev_mouse: set[str] = set()

    def update(self, gamepad_pressed: set[str],
               mouse_pressed: set[str]) -> list[str]:
        """Ações disparadas agora. Mouse em shoot/reload NÃO entra:
        o clique físico já passa direto pro jogo (sem duplicar);
        mouse só traduz start/coin p/ tecla."""
        fired = []
        for action in ACTIONS:
            src = self.bindings.get(action)
            if src.gamepad_button and \
                    src.gamepad_button in gamepad_pressed and \
                    src.gamepad_button not in self._prev_gamepad:
                fired.append(action)
            elif action in ("start", "coin") and src.mouse and \
                    src.mouse in mouse_pressed and \
                    src.mouse not in self._prev_mouse:
                fired.append(action)
        self._prev_gamepad = set(gamepad_pressed)
        self._prev_mouse = set(mouse_pressed)
        return fired
