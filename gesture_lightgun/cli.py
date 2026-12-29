"""Interface de linha de comando (em português)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Config


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="gesture-lightgun",
        description="Controle de gestos por câmera para jogos de tiro "
                    "(Batocera/RetroBat): aponte a mão, pinçe para atirar.")
    p.add_argument("--camera", type=int, help="índice da câmera (padrão 0)")
    p.add_argument("--width", type=int, help="largura da captura")
    p.add_argument("--height", type=int, help="altura da captura")
    p.add_argument("--fps", type=int, help="fps pedido à câmera")
    p.add_argument("--calibrate", action="store_true",
                   help="começar já calibrando os 4 cantos")
    p.add_argument("--dry-run", action="store_true",
                   help="só imprimir os eventos (não controla nada)")
    p.add_argument("--output", choices=["auto", "dry-run", "linux",
                                        "windows"],
                   help="saída virtual (padrão: automática)")
    p.add_argument("--aim", choices=["index", "palm"],
                   help="ponto de mira: indicador ou palma")
    p.add_argument("--no-mirror", action="store_true",
                   help="não espelhar a imagem da câmera")
    p.add_argument("--model", help="caminho do hand_landmarker.task "
                                   "(MediaPipe Tasks)")
    p.add_argument("--config", help="arquivo de configuração JSON")
    p.add_argument("--fist-mode", choices=["menu", "all", "off"],
                   help="punho: menu=clique de menu (pinça atira), "
                        "all=punho pra tudo, off=sem punho")
    p.add_argument("--shoot-mode", choices=["both", "recoil", "pinch"],
                   help="tiro: both=recuo da mão-arma + pinça (padrão), "
                        "recoil=só flick da mão-arma, pinch=só pinça")
    p.add_argument("--recoil-speed", type=float,
                   help="sensibilidade do recuo: velocidade mínima do "
                        "flick pra cima, em telas/s (padrão 1.1; menor "
                        "= mais sensível)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = Config.load(args.config) if args.config else Config()
    if args.camera is not None:
        cfg.camera = args.camera
    if args.width:
        cfg.width = args.width
    if args.height:
        cfg.height = args.height
    if args.fps:
        cfg.fps = args.fps
    if args.dry_run:
        cfg.output = "dry-run"
    if args.output:
        cfg.output = args.output
    if args.aim:
        cfg.aim_point = args.aim
    if args.no_mirror:
        cfg.mirror = False
    if args.model:
        cfg.model_path = args.model
    if args.fist_mode:
        cfg.gestures.fist_mode = args.fist_mode
    if args.shoot_mode:
        cfg.gestures.shoot_mode = args.shoot_mode
    if args.recoil_speed:
        cfg.gestures.recoil_speed = args.recoil_speed

    from .app import run
    try:
        return run(cfg, calibrate_first=args.calibrate)
    except (RuntimeError, PermissionError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
