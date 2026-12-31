"""Configuração do programa (JSON opcional + flags da CLI)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .gestures import GestureConfig
from .hand_lock import normalize_preferred
from .input_bindings import InputBindings


@dataclass
class Config:
    camera: int = 0
    width: int = 640
    height: int = 480
    fps: int = 60
    mirror: bool = True            # espelhar = apontar natural (selfie)
    aim_mode: str = "hand"         # "hand" (mão) ou "color" (objeto colorido)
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

    def __post_init__(self) -> None:
        self.main_hand = normalize_preferred(self.main_hand)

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
