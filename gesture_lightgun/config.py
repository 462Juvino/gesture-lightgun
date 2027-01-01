"""Configuração do programa (JSON opcional + flags da CLI)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .gestures import GestureConfig
from .hand_lock import normalize_preferred
from .input_bindings import InputBindings
from .keys import normalize_key


@dataclass
class Config:
    camera: int = 0
    width: int = 640
    height: int = 480
    fps: int = 60
    mirror: bool = True            # espelhar = apontar natural (selfie)
    aim_mode: str = "hand"         # "hand" (mão), "color" (objeto
                                   # colorido) ou "phone" (📱 celular
                                   # pistola, giroscópio via PeerJS)
    aim_point: str = "palm"        # centro da palma 1:1 (padrão v0.5)
    # Mão principal travada (v0.7): auto = levante a mão da mira na
    # abertura; right/direita ou left/esquerda = só aquela trava.
    # Trocar na hora: tecla h na preview (recalibra).
    main_hand: str = "auto"
    # Mira por objeto colorido segurado na mão (aim_mode="color")
    object_color: str = "vermelho"  # preset: vermelho/laranja/amarelo/
                                    # verde/azul/rosa
    color_tolerance: float = 12     # folga de matiz HSV p/ cada lado
    color_min_area: float = 0.0015  # fração do quadro; menor = ruído
    color_hold_s: float = 0.25      # segurar a mira se o objeto sumir
    color_hsv: list | None = None   # [h,s,v] amostrado (--calibrate-color);
                                    # quando presente, manda no preset
    # 📱 Celular pistola (aim_mode="phone", phone_gun.py): página
    # do celular (QR aponta pra cá + ?sala=CODIGO) e sensibilidade
    # do giroscópio. A sala é nova a cada abertura, nunca salva.
    phone_url: str = ("https://462juvino.github.io/"
                      "controle-celular.html")
    phone_range_deg: float = 50.0  # graus p/ atravessar a tela;
                                   # menor = mira mais sensível
    phone_invert_x: bool = False   # só se o teste real inverter
    phone_invert_y: bool = False
    config_file: str = "config.json"  # onde salvar a cor calibrada
    output: str = "auto"           # auto | dry-run | linux | windows
    calibration_file: str = "calibration.json"
    model_path: str = "hand_landmarker.task"  # só p/ MediaPipe Tasks
    back_key: str = "esc"      # ✊⬆ punho alto = voltar
    pause_key: str = "esc"     # nome antigo, mantido por compatibilidade
    start_key: str = "1"
    coin_key: str = "5"
    # Suavização da mira
    min_cutoff: float = 2.5
    beta: float = 0.10
    deadzone: float = 0.0          # sem zona morta: cursor segue a mão
    predict_ms: float = 16.0       # previsão curta ~1 frame
    gestures: GestureConfig = field(default_factory=GestureConfig)
    # Fontes de tiro/recarga/start/coin (v0.14): gesto/mouse/joystick.
    inputs: InputBindings = field(default_factory=InputBindings)
    show_setup: bool = True    # tela inicial "quem atira?" ao abrir
    # 2 jogadores: cada um trava a sua mão (P1 esquerda da preview,
    # P2 direita). P1 mira no mouse como sempre; P2 mira desenhada
    # na preview e atira por tecla (p2_shoot_key) — emulador com
    # 2 guns de verdade exige um 2º dispositivo, que este modo NÃO
    # cria (ver README). Padrão 1 = comportamento de sempre.
    players: int = 1
    p2_shoot_key: str = "x"    # tiro/clique do P2
    p2_reload_key: str = "z"   # recarga do P2 (--reload-mode down)
    p2_start_key: str = "2"    # 👍 do P2
    p2_coin_key: str = "6"     # 👎 do P2

    def __post_init__(self) -> None:
        self.main_hand = normalize_preferred(self.main_hand)
        if self.aim_mode not in ("hand", "color", "phone"):
            raise ValueError(
                "aim_mode deve ser hand, color ou phone "
                f"(recebido: {self.aim_mode!r})")
        try:
            self.phone_range_deg = float(self.phone_range_deg)
        except (TypeError, ValueError):
            raise ValueError(
                "phone_range_deg deve ser número de graus "
                f"(recebido: {self.phone_range_deg!r})")
        if not (5.0 <= self.phone_range_deg <= 180.0):
            raise ValueError(
                "phone_range_deg fora do razoável (5 a 180 graus; "
                f"recebido: {self.phone_range_deg!r})")
        if self.aim_mode == "phone":
            self.players = 1   # celular pistola é 1 jogador
        try:
            self.players = int(self.players)
        except (TypeError, ValueError):
            raise ValueError(
                f"players deve ser 1 ou 2 (recebido: {self.players!r})")
        if self.players not in (1, 2):
            raise ValueError(
                f"players deve ser 1 ou 2 (recebido: {self.players!r})")
        for field_name in ("back_key", "pause_key", "start_key",
                           "coin_key", "p2_shoot_key", "p2_reload_key",
                           "p2_start_key", "p2_coin_key"):
            setattr(self, field_name, normalize_key(
                getattr(self, field_name), field_name))

    @classmethod
    def load(cls, path: str | Path) -> "Config":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        gestures = data.pop("gestures", {})
        inputs = data.pop("inputs", None)
        cfg = cls(**{k: v for k, v in data.items()
                     if k in cls.__dataclass_fields__})
        cfg.gestures = GestureConfig(**{
            k: v for k, v in gestures.items()
            if k in GestureConfig.__dataclass_fields__})
        cfg.inputs = InputBindings.from_dict(inputs)
        return cfg

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=2),
                              encoding="utf-8")
