"""Interface de linha de comando (em português)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .config import Config


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="gesture-lightgun",
        description="Controle de gestos por câmera para jogos de tiro "
                    "(Batocera/RetroBat): punho fechado mira, abriu a mão atira.")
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
    p.add_argument("--main-hand",
                   choices=["auto", "right", "left",
                            "direita", "esquerda"],
                   help="mão principal travada: auto=levante a mão da "
                        "mira na abertura (padrão), right/direita ou "
                        "left/esquerda=só aquela trava e nunca perde "
                        "a mira p/ outra; tecla h na preview "
                        "recalibra/troca na hora")
    p.add_argument("--aim-mode", choices=["hand", "color", "phone"],
                   help="mira: hand=mão (padrão), color=objeto colorido "
                        "segurado na mão (ex.: controle da TV), "
                        "phone=📱 celular pistola (sem câmera: abre "
                        "página host local com QR, o celular conecta "
                        "via PeerJS/WebRTC, giroscópio mira, toque "
                        "atira, botão recarrega; 1 jogador)")
    p.add_argument("--phone-range", type=float,
                   help="celular pistola: graus de giro pra atravessar "
                        "a tela (padrão 50; menor = mais sensível)")
    p.add_argument("--phone-url",
                   help="celular pistola: endereço da página do "
                        "celular (padrão: controle-celular.html no "
                        "GitHub Pages do RDM; o QR aponta pra cá)")
    p.add_argument("--color",
                   choices=["vermelho", "laranja", "amarelo", "verde",
                            "azul", "rosa"],
                   help="cor do objeto de mira (modo color; padrão "
                        "vermelho). Implica --aim-mode color")
    p.add_argument("--color-tolerance", type=float,
                   help="folga da cor em HSV (padrão 12; maior aceita "
                        "mais tons, mas pode pegar o fundo)")
    p.add_argument("--color-min-area", type=float,
                   help="tamanho mínimo do objeto, fração do quadro "
                        "(padrão 0.0015; maior ignora ruído do fundo)")
    p.add_argument("--calibrate-color", action="store_true",
                   help="calibrar a cor do objeto: segure o objeto no "
                        "centro da câmera e aperte ESPAÇO; a cor é "
                        "salva no config e o modo color liga")
    p.add_argument("--no-mirror", action="store_true",
                   help="não espelhar a imagem da câmera")
    p.add_argument("--model", help="caminho do hand_landmarker.task "
                                   "(MediaPipe Tasks)")
    p.add_argument("--config", help="arquivo de configuração JSON")
    p.add_argument("--context", choices=["game", "menu"],
                   help="game=punho mira/abriu atira (padrão), "
                        "menu=mão aberta arma/fechar clica; tecla M alterna")
    p.add_argument("--fist-mode", choices=["menu", "all", "off"],
                   help="legado: off desliga clique/voltar de menu")
    p.add_argument("--shoot-mode",
                   choices=["open", "recoil", "pinch", "both"],
                   help="tiro: open=abriu a mão (padrão), recoil=flick, "
                        "pinch=pinça (opção), both=abrir+recuo")
    p.add_argument("--reload-mode", choices=["hands", "down", "off"],
                   help="recarga: hands=outra mão encosta no punho "
                        "(padrão), down=mão aberta descendo, off=desliga")
    p.add_argument("--version", action="version",
                   version=f"Mão na Mira v{__version__}")
    p.add_argument("--setup", action="store_true",
                   help="abrir a tela inicial quem atira? (gesto/"
                        "mouse/joystick) mesmo se desligada no config")
    p.add_argument("--no-setup", action="store_true",
                   help="pular a tela inicial e jogar direto")
    p.add_argument("--no-update-check", action="store_true",
                   help="não checar atualização no GitHub ao abrir")
    p.add_argument("--recoil-speed", type=float,
                   help="sensibilidade do recuo: velocidade mínima do "
                        "flick pra cima, em telas/s (padrão 1.1; menor "
                        "= mais sensível)")
    p.add_argument("--players", type=int, choices=[1, 2],
                   help="1 jogador (padrão, como sempre) ou 2: cada "
                        "um trava a sua mão (P1 esquerda da preview, "
                        "P2 direita; calibre um de cada vez). P1 mira "
                        "no mouse como sempre; P2 mira desenhada na "
                        "preview e atira por tecla (--p2-shoot-key). "
                        "ATENÇÃO honesta: emulador com 2 guns de "
                        "verdade exige um 2º dispositivo — este modo "
                        "NÃO cria a 2ª gun, a mira do P2 não entra "
                        "no jogo como gun separada")
    p.add_argument("--p2-shoot-key",
                   help="tecla do tiro do P2 no modo 2 jogadores "
                        "(padrão x; letra/dígito, f1-f12, esc, "
                        "enter, space). Mapeie no emulador como o "
                        "gatilho/botão do jogador 2")
    p.add_argument("--p2-reload-key",
                   help="tecla da recarga do P2 (padrão z; a recarga "
                        "por gesto em 2P é --reload-mode down, mão "
                        "aberta descendo — encostar a outra mão é "
                        "só do 1P, a câmera lê 2 mãos no total)")
    p.add_argument("--p2-start-key",
                   help="tecla do Start do P2, joinha 👍 (padrão 2)")
    p.add_argument("--p2-coin-key",
                   help="tecla do Coin do P2, polegar p/ baixo 👎 "
                        "(padrão 6)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    print(f"Mão na Mira v{__version__}")
    if not args.no_update_check:
        from .updater import maybe_update
        maybe_update(argv if argv is not None else None)
    try:
        cfg = Config.load(args.config) if args.config else Config()
    except (ValueError, OSError) as exc:
        print(f"Erro no config: {exc}", file=sys.stderr)
        return 2
    cfg.config_file = args.config or "config.json"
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
    if args.main_hand:
        from .hand_lock import normalize_preferred
        cfg.main_hand = normalize_preferred(args.main_hand)
    if args.no_mirror:
        cfg.mirror = False
    if args.model:
        cfg.model_path = args.model
    if args.context:
        cfg.gestures.context = args.context
    if args.fist_mode:
        cfg.gestures.fist_mode = args.fist_mode
    if args.shoot_mode:
        cfg.gestures.shoot_mode = args.shoot_mode
    if args.reload_mode:
        cfg.gestures.reload_mode = args.reload_mode
    if args.recoil_speed:
        cfg.gestures.recoil_speed = args.recoil_speed
    if args.aim_mode:
        cfg.aim_mode = args.aim_mode
    if args.phone_range is not None:
        cfg.phone_range_deg = args.phone_range
    if args.phone_url:
        cfg.phone_url = args.phone_url
    if args.color:
        cfg.object_color = args.color
        cfg.color_hsv = None       # preset escolhido manda na amostra
        cfg.aim_mode = "color"
    if args.color_tolerance is not None:
        cfg.color_tolerance = args.color_tolerance
    if args.color_min_area is not None:
        cfg.color_min_area = args.color_min_area
    if args.calibrate_color:
        cfg.aim_mode = "color"
    if args.players is not None:
        cfg.players = args.players
    for attr, value in (("p2_shoot_key", args.p2_shoot_key),
                        ("p2_reload_key", args.p2_reload_key),
                        ("p2_start_key", args.p2_start_key),
                        ("p2_coin_key", args.p2_coin_key)):
        if value is not None:
            setattr(cfg, attr, value)
    try:
        cfg.__post_init__()  # revalida players/teclas vindos da CLI
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2

    from .app import run
    try:
        return run(cfg, calibrate_first=args.calibrate,
                   calibrate_color_first=args.calibrate_color,
                   setup=True if args.setup else
                   False if args.no_setup else None)
    except (RuntimeError, PermissionError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
