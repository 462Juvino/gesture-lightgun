"""Laço principal: câmera -> mão/objeto -> gestos/mira -> saída virtual.

Padrão v0.5 (Pato na Mira): jogo = ✊ punho fechado mira pelo centro
da palma 1:1, ✋ abriu atira; menu (tecla M) = mão aberta arma,
fechar clica, punho alto volta; 🙏 mãos juntas no peito = pausa.
- hand (padrão): centro da palma via MediaPipe.
- color: objeto colorido opcional — flick dele pra cima atira.

Mão principal travada (v0.7, hand_lock.py): na abertura, levante a
mão da mira (ou fixe com --main-hand direita|esquerda/config). Ela
fica travada por lado+posição+continuidade; a outra mão nunca rouba
mira/menu, só recarrega (encostar no punho) e pausa 🙏. Se a mão da
mira some, a mira espera e retoma da mesma mão ao reaparecer.

Ajuda (v0.10): ✋⬆ mão principal aberta p/ cima segurada 0,7s abre
o menu de gestos na preview (anel grande + dica no rodapé); repetir
fecha. 👍 joinha 0,5s = START (1), 👎 polegar p/ baixo 0,5s = COIN
(5). Preview mostra grande PUNHO = MIRA / ABRIU = TIRO. Com a ajuda
aberta, mira e gestos do jogo ficam parados (só fechar vale).

Voltar a configurar (v0.17): botão ⚙ CONFIGURAR na preview ou
tecla S reabre a tela de configuração sem fechar o programa —
mira e gestos pausam enquanto ela está aberta; salvar
(▶ VOLTAR AO JOGO) aplica as fontes novas e retoma o jogo.

Janela de preview mostra a mira, o estado do gesto e o FPS.
Teclas na janela: q sai, s configura, m alterna jogo/menu, h recalibra/troca a
mão da mira, c recalibra cantos, o cor do objeto, 1 start, 5 coin
(reserva pelo teclado), espaço captura o canto durante a calibração
/ amostra a cor no centro.
"""
from __future__ import annotations

import time
from pathlib import Path

from .calibration import CORNER_NAMES, Calibration
from .camera import Camera
from .color_tracking import (ColorAimTracker, ObjectRecoil,
                             sample_center_color)
from . import __version__
from .config import Config
from .focus import PREVIEW_TITLE, classify_focus, focus_hint, foreground_title
from .gestures import (GestureEvent, GestureMachine, HelpMenuToggle,
                       hand_state, is_gun_hand, pinch_ratio)
from .external_inputs import ExternalInputs
from .hand_lock import HandObservation, MainHandLock, anatomical_side
from .input_bindings import EdgeDetector, gesture_allowed
from .outputs import create_output
from .smoothing import AimSmoother
from .tracking import HandTracker, aim_point


def _load_calibration(cfg: Config) -> Calibration:
    path = Path(cfg.calibration_file)
    if path.exists():
        print(f"Calibração carregada de {path}")
        return Calibration.load(path)
    print("Sem calibração salva: mira 1:1 proporcional (centro=centro). "
          "Aperte 'c' na janela (ou rode com --calibrate) para calibrar.")
    return Calibration()


def config_button_rect(w: int, h: int):
    """Retângulo do botão ⚙ CONFIGURAR na preview (canto inf. dir.)."""
    bw, bh = min(252, w - 20), 44
    return (w - bw - 10, h - bh - 48, w - 10, h - 48)


def point_in_config_button(x: int, y: int, w: int, h: int) -> bool:
    x0, y0, x1, y1 = config_button_rect(w, h)
    return x0 <= x <= x1 and y0 <= y <= y1


def run(cfg: Config, calibrate_first: bool = False,
        calibrate_color_first: bool = False,
        setup: bool | None = None) -> int:
    import cv2

    # Tela inicial "quem atira?" (v0.14) antes da preview.
    if cfg.show_setup if setup is None else setup:
        from .setup_ui import show_setup
        if not show_setup(cfg):
            print("Fechado na tela inicial, sem jogar.")
            return 0
    ext_inputs = ExternalInputs()
    edge = EdgeDetector(cfg.inputs)
    print("Fontes: " + "; ".join(
        f"{a}={cfg.inputs.get(a).describe()}"
        for a in ("shoot", "reload", "start", "coin"))
        + " | mira sempre na mão"
        + (f" | joystick: {ext_inputs.gamepad_name}"
           if ext_inputs.gamepad_name else ""))

    calibration = _load_calibration(cfg)
    smoother = AimSmoother(cfg.min_cutoff, cfg.beta, cfg.deadzone,
                           cfg.predict_ms)
    gestures = GestureMachine(cfg.gestures)
    help_menu = HelpMenuToggle()
    hand_lock = MainHandLock(cfg.main_hand)
    calibrating: list[tuple[float, float]] = [] if calibrate_first else []
    calibrating_active = calibrate_first
    color_mode = cfg.aim_mode == "color"
    color_calibrating = calibrate_color_first
    color_tracker = ColorAimTracker(
        color=cfg.object_color, tolerance=cfg.color_tolerance,
        custom_hsv=cfg.color_hsv, min_area=cfg.color_min_area,
        hold_s=cfg.color_hold_s)
    object_recoil = ObjectRecoil(
        recoil_speed=cfg.gestures.recoil_speed,
        rearm_speed=cfg.gestures.recoil_rearm_speed,
        cooldown_s=cfg.gestures.shoot_cooldown_s)

    with Camera(cfg.camera, cfg.width, cfg.height, cfg.fps) as cam, \
            create_output(cfg.output) as out:
        tracker = HandTracker(cfg.model_path)
        aim_desc = (f"objeto {cfg.object_color}" if color_mode
                    else "mão")
        print(f"Mão na Mira v{__version__} | Saída: {out.name} | câmera {cfg.camera} | mira: "
              f"{aim_desc} | {cfg.gestures.context} (m alterna) | q sai, s configura, "
              "h troca a mão da mira, c recalibra cantos, o cor, "
              "1 start, 5 coin")
        side_pt = {"right": "DIREITA", "left": "ESQUERDA"}.get(
            cfg.main_hand)
        print("Mão principal: levante a mão "
              + (f"{side_pt} " if side_pt else "da mira ")
              + "e segure um instante p/ travar. A outra mão só "
                "recarrega/pausa e nunca rouba a mira.")
        if color_calibrating:
            print("Calibração da cor: segure o objeto no CENTRO da "
                  "câmera (dentro da caixa) e aperte ESPAÇO.")
        fps_ema, last_t, last_frame_t = 0.0, time.monotonic(), 0.0
        last_focus_t, focus_line = 0.0, focus_hint(None)
        last_shot_t = -1e9
        calib_was_fist = False
        setup_click = {"open": False, "size": (640, 480)}

        def _on_preview_mouse(event, x, y, _flags, _param):
            if event == cv2.EVENT_LBUTTONDOWN and \
                    point_in_config_button(x, y, *setup_click["size"]):
                setup_click["open"] = True
        try:
            while True:
                frame, frame_t = cam.latest()
                if frame is None or frame_t == last_frame_t:
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
                    continue
                last_frame_t = frame_t
                now = time.monotonic()
                if now > last_t:
                    fps_ema = 0.9 * fps_ema + 0.1 / (now - last_t)
                last_t = now

                if cfg.mirror:
                    frame = cv2.flip(frame, 1)
                observed = tracker.process_all(frame)
                # Lado p/ o usuário: câmera espelhada inverte o rótulo
                # do MediaPipe (direita do Rafael falava "left").
                observed = [HandObservation(
                    o.landmarks,
                    anatomical_side(o.side, mirrored=cfg.mirror),
                    o.side_score) for o in observed]
                lock = hand_lock.update(observed, now)
                if lock.just_locked:
                    side_pt = {"right": "DIREITA",
                               "left": "ESQUERDA"}.get(lock.side)
                    print("Mão da mira travada"
                          + (f": {side_pt}" if side_pt else "")
                          + ". Outra mão só recarrega/pausa; "
                            "tecla h troca.")
                elif lock.just_reacquired:
                    print("Mão da mira voltou: retomando da mesma mão.")
                landmarks = lock.main.landmarks if lock.main else None
                second = lock.other.landmarks if lock.other else None
                state = "sem mão"
                aim_screen = None
                aim_cam = None      # ponto de mira no quadro da câmera

                # --- Ajuda: mão aberta p/ cima 0,7s alterna ---
                if help_menu.update(landmarks, now, second):
                    gestures.reset()  # nada armado vaza p/ jogo/menu
                    smoother.reset()
                    print("Menu de gestos (ajuda) "
                          + ("aberto: repita o gesto p/ fechar."
                             if help_menu.visible else "fechado."))
                help_open = help_menu.visible

                # --- Mira pelo objeto colorido (modo color) ---
                object_held = False
                if color_mode and not color_calibrating and not help_open:
                    aim_cam, object_held = color_tracker.update(frame, now)
                    if aim_cam is not None and not calibrating_active:
                        # 🔫 Flick do objeto pra cima = tiro.
                        if cfg.inputs.shoot.gesture and \
                                object_recoil.update(
                                None if object_held else aim_cam, now):
                            if now - last_shot_t >= \
                                    cfg.gestures.shoot_cooldown_s:
                                _dispatch(GestureEvent.SHOOT, cfg, out)
                                last_shot_t = now
                                state = "evento: shoot (objeto)"
                    elif aim_cam is None:
                        object_recoil.reset()

                # --- Mão: mira (modo hand) + gestos sempre ---
                hand_aim = None
                if landmarks:
                    # Centro da palma 1:1; indicador só se --aim index.
                    hand_aim = aim_point(landmarks, cfg.aim_point)
                    if not color_mode:
                        aim_cam = hand_aim
                    icon = {"gun": "ARMA",
                            "open": "ABERTA (atira/arma menu)",
                            "fist": "PUNHO (mirando)",
                            "thumbs_up": "JOINHA (START...)",
                            "thumbs_down": "POLEGAR BAIXO (COIN...)",
                            "other": "mao"}[hand_state(landmarks)]
                    state = f"[{gestures.context}] {icon}"
                    if help_open:
                        state = "ajuda aberta (gestos parados)"
                        gestures.update(None, now)
                    elif not calibrating_active and not color_calibrating:
                        for event in gestures.update(landmarks, now, second):
                            if not gesture_allowed(cfg.inputs, event.value):
                                continue
                            # Não duplicar tiro objeto+mão no mesmo flick.
                            if event is GestureEvent.SHOOT and \
                                    now - last_shot_t < \
                                    cfg.gestures.shoot_cooldown_s:
                                continue
                            _dispatch(event, cfg, out)
                            state = f"evento: {event.value}"
                            if event is GestureEvent.SHOOT:
                                last_shot_t = now
                else:
                    gestures.update(None, now)

                # --- Mover a mira / estados de calibração ---
                if color_calibrating:
                    state = ("calibrando cor: objeto no CENTRO + ESPAÇO "
                             "(o cancela)")
                elif calibrating_active:
                    state = (f"CALIBRA {len(calibrating)+1}/4: punho no canto "
                             f"{CORNER_NAMES[len(calibrating)]}, ABRA a mão "
                             "(ou ESPAÇO)")
                    # Guiada: punho fechado no canto -> abrir captura.
                    if landmarks and aim_cam is not None:
                        from .gestures import is_fist, is_open_hand
                        if is_fist(landmarks):
                            calib_was_fist = True
                        elif calib_was_fist and is_open_hand(landmarks):
                            calib_was_fist = False
                            calibrating.append(aim_cam)
                            print(f"  canto {len(calibrating)}/4 capturado")
                            if len(calibrating) == 4:
                                calibration = Calibration(calibrating)
                                calibration.save(cfg.calibration_file)
                                calibrating_active = False
                                print("Calibração salva! Mira pronta.")
                elif aim_cam is not None and not help_open:
                    mx, my = calibration.map(*aim_cam)
                    aim_screen = smoother.update(mx, my, now)
                    out.move(*aim_screen)
                    if color_mode:
                        blob = color_tracker.last_blob
                        if object_held:
                            state = (f"OBJETO {cfg.object_color} sumiu: "
                                     "segurando a mira...")
                        elif blob is not None:
                            state = (f"OBJETO {cfg.object_color} "
                                     f"(flick p/ cima = TIRO) | "
                                     f"{state}")
                else:
                    smoother.reset()
                    if color_mode and not help_open:
                        state = (f"objeto {cfg.object_color} não visto: "
                                 "mostre o objeto colorido p/ câmera")

                # Joystick/mouse (start/coin): borda do botão vira
                # ação na mira da mão. Clique do mouse p/ tiro/
                # recarga passa direto pro jogo, sem duplicar.
                if not help_open and not calibrating_active:
                    for action in edge.update(
                            ext_inputs.gamepad_pressed(),
                            ext_inputs.mouse_pressed()):
                        event = GestureEvent(action)
                        if event is GestureEvent.SHOOT and \
                                now - last_shot_t < \
                                cfg.gestures.shoot_cooldown_s:
                            continue
                        _dispatch(event, cfg, out)
                        state = f"evento: {action} (joystick/mouse)"
                        if event is GestureEvent.SHOOT:
                            last_shot_t = now

                banner = None
                if lock.state == "waiting":
                    want = {"right": "DIREITA",
                            "left": "ESQUERDA"}.get(hand_lock.preferred)
                    banner = ("LEVANTE A MAO " + (want or "DA MIRA")
                              + " E SEGURE")
                    state = ("esperando a mão da mira levantar "
                             "(outra mão não vale)")
                elif lock.state == "lost":
                    banner = "MAO DA MIRA SUMIU: ESPERANDO A MESMA"
                    if not color_mode:
                        state = ("mão da mira sumiu: mira parada, "
                                 "esperando a mesma mão")
                if now - last_focus_t > 0.5:
                    last_focus_t = now
                    focus_line = focus_hint(foreground_title())
                setup_click["size"] = (frame.shape[1], frame.shape[0])
                _draw_preview(cv2, frame, landmarks, aim_screen,
                              f"{state} | {focus_line}",
                              fps_ema, gestures.hold_progress(),
                              shot_flash=now - last_shot_t < 0.25,
                              color_tracker=color_tracker if color_mode
                              else None,
                              color_calibrating=color_calibrating,
                              other_landmarks=second,
                              main_side=lock.side, banner=banner,
                              help_visible=help_open,
                              help_progress=help_menu.progress(),
                              big_state=_big_state(
                                  landmarks, gestures.context,
                                  now - last_shot_t < 0.6, help_open),
                              mouse_cb=_on_preview_mouse)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("s") or setup_click["open"]:
                    # ⚙ Configurar sem fechar: mira/gestos pausam
                    # (loop bloqueado na tela), salvar retoma o jogo
                    # já com as fontes novas. Fechar no X também
                    # volta ao jogo — programa não fecha aqui.
                    setup_click["open"] = False
                    print("Configurando (mira pausada)...")
                    from .setup_ui import show_setup
                    show_setup(cfg, returning=True)
                    edge = EdgeDetector(cfg.inputs)
                    gestures.reset()
                    smoother.reset()
                    help_menu = HelpMenuToggle()
                    last_frame_t = 0.0
                    print("De volta ao jogo. Fontes: " + "; ".join(
                        f"{a}={cfg.inputs.get(a).describe()}"
                        for a in ("shoot", "reload", "start", "coin")))
                elif key == ord("q"):
                    break
                elif key == ord("m"):
                    gestures.set_context(
                        "menu" if gestures.context == "game" else "game")
                    print(f"Contexto: {gestures.context}")
                elif key == ord("h"):
                    # Trocar a mão da mira: solta a trava e a próxima
                    # mão levantada (qualquer lado) vira a principal.
                    hand_lock.recalibrate()
                    gestures.reset()
                    smoother.reset()
                    calib_was_fist = False
                    print("Recalibrando a mão da mira: levante a mão "
                          "que vai mirar e segure um instante.")
                elif key == ord("c"):
                    calibrating, calibrating_active = [], True
                    color_calibrating = False
                    print("Calibração: aponte para cada canto da TV e "
                          "aperte ESPAÇO (ordem: sup. esq., sup. dir., "
                          "inf. dir., inf. esq.)")
                elif key == ord("o"):
                    color_calibrating = not color_calibrating
                    if color_calibrating:
                        calibrating_active = False
                        print("Calibração da cor: segure o objeto no "
                              "CENTRO da câmera e aperte ESPAÇO.")
                elif key == ord(" ") and color_calibrating:
                    hsv = sample_center_color(frame)
                    cfg.color_hsv = hsv
                    cfg.aim_mode = "color"
                    color_mode = True
                    color_tracker.custom_hsv = hsv
                    color_tracker.reset()
                    color_calibrating = False
                    cfg.save(cfg.config_file)
                    print(f"Cor amostrada HSV={hsv} e salva em "
                          f"{cfg.config_file} (modo color ligado). "
                          "Se a mira pegar o fundo, diminua "
                          "--color-tolerance.")
                elif key == ord(" ") and calibrating_active and \
                        aim_cam is not None:
                    calibrating.append(aim_cam)
                    print(f"  canto {len(calibrating)}/4 capturado")
                    if len(calibrating) == 4:
                        calibration = Calibration(calibrating)
                        calibration.save(cfg.calibration_file)
                        calibrating_active = False
                        print(f"Calibração salva em {cfg.calibration_file}")
                elif key == ord("1"):
                    out.key(cfg.start_key)
                elif key == ord("5"):
                    out.key(cfg.coin_key)
        finally:
            tracker.close()
            cv2.destroyAllWindows()
    return 0


def _dispatch(event: GestureEvent, cfg: Config, out) -> None:
    if event is GestureEvent.SHOOT:
        title = foreground_title()
        if classify_focus(title) == "preview":
            print("TIRO foi p/ preview/console em foco "
                  f"({title!r}): clique na janela do JOGO e atire "
                  "de novo. Preview pequena no canto nao rouba mais.")
        elif getattr(out, "last_error", None):
            print(f"SendInput recusado (erro {out.last_error}): se o "
                  "jogo roda como administrador, abra o Mao na Mira "
                  "como administrador tambem.")
        out.click("left")
    elif event is GestureEvent.RELOAD:
        out.click("right")
    elif event is GestureEvent.CLICK:
        out.click("left")   # menu: aberta armou, fechar clicou
    elif event is GestureEvent.PAUSE:
        out.key(cfg.pause_key)
    elif event is GestureEvent.BACK:
        out.key(cfg.back_key)
    elif event is GestureEvent.START:
        out.key(cfg.start_key)
    elif event is GestureEvent.COIN:
        out.key(cfg.coin_key)


def _big_state(landmarks, context, just_shot, help_open):
    """Estado grande p/ aprendizado na preview (ou None)."""
    if help_open or not landmarks:
        return None
    if just_shot:
        return "ABRIU = TIRO!"
    st = hand_state(landmarks)
    if st == "fist":
        return "PUNHO = MIRA" if context == "game" else "PUNHO FECHADO"
    if st == "open":
        return "ABRIU = TIRO" if context == "game" else "ABERTA = ARMA MENU"
    if st == "thumbs_up":
        return "JOINHA = START"
    if st == "thumbs_down":
        return "POLEGAR BAIXO = COIN"
    return None


def _draw_preview(cv2, frame, landmarks, aim_screen, state, fps,
                  progress=None, shot_flash=False, color_tracker=None,
                  color_calibrating=False, other_landmarks=None,
                  main_side=None, banner=None, help_visible=False,
                  help_progress=None, big_state=None,
                  mouse_cb=None) -> None:
    h, w = frame.shape[:2]
    if color_tracker is not None and color_tracker.last_mask is not None:
        # Máscara da cor por cima (translúcida) + contorno do objeto.
        overlay = frame.copy()
        overlay[color_tracker.last_mask > 0] = (255, 0, 255)
        cv2.addWeighted(overlay, 0.35, frame, 0.65, 0, frame)
        blob = color_tracker.last_blob
        if blob is not None:
            if blob.contour is not None:
                cv2.drawContours(frame, [blob.contour], -1,
                                 (255, 0, 255), 2)
            else:
                x, y, bw, bh = blob.bbox
                cv2.rectangle(frame, (x, y), (x + bw, y + bh),
                              (255, 0, 255), 2)
            cx, cy = int(blob.point[0] * w), int(blob.point[1] * h)
            cv2.circle(frame, (cx, cy), 8, (255, 0, 255), 2)
            cv2.putText(frame, f"objeto {blob.area_px}px",
                        (cx + 12, cy), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (255, 0, 255), 2)
    if color_calibrating:
        # Caixa central onde o objeto deve ficar p/ amostrar a cor.
        cw, ch = int(w * 0.18), int(h * 0.18)
        x0, y0 = (w - cw) // 2, (h - ch) // 2
        cv2.rectangle(frame, (x0, y0), (x0 + cw, y0 + ch),
                      (0, 255, 255), 3)
        cv2.putText(frame, "objeto aqui + ESPACO", (x0 - 40, y0 - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    if other_landmarks:
        # Outra mão (laranja): só recarga/pausa, nunca mira.
        for x, y in other_landmarks:
            cv2.circle(frame, (int(x * w), int(y * h)), 3,
                       (0, 140, 255), -1)
        ox, oy = other_landmarks[9]
        cv2.putText(frame, "outra (recarga/pausa)",
                    (int(ox * w) - 60, int(oy * h) + 34),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 140, 255), 2)
    if landmarks:
        for x, y in landmarks:
            cv2.circle(frame, (int(x * w), int(y * h)), 3, (0, 255, 0), -1)
        px, py = landmarks[9]
        side_pt = {"right": " DIREITA", "left": " ESQUERDA"}.get(
            main_side, "")
        cv2.putText(frame, f"MAO DA MIRA{side_pt}",
                    (int(px * w) - 60, int(py * h) - 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    if banner:
        cv2.rectangle(frame, (0, h // 2 - 44), (w - 1, h // 2 + 16),
                      (0, 0, 0), -1)
        cv2.putText(frame, banner, (24, h // 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 3)
    if aim_screen:
        cx, cy = int(aim_screen[0] * w), int(aim_screen[1] * h)
        cv2.drawMarker(frame, (cx, cy), (0, 0, 255),
                       cv2.MARKER_CROSS, 24, 2)
    if progress and landmarks:
        # Anel de gesto segurado (voltar/pausa).
        kind, frac = progress
        cx, cy = int(landmarks[9][0] * w), int(landmarks[9][1] * h)
        cv2.circle(frame, (cx, cy), 34, (120, 120, 120), 3)
        cv2.ellipse(frame, (cx, cy), (34, 34), -90, 0, int(360 * frac),
                    (0, 200, 255), 5)
        label = {"back": "VOLTAR...", "pause": "PAUSA...",
                 "start": "START...", "coin": "COIN..."}.get(kind.value, "...")
        cv2.putText(frame, label, (cx - 40, cy - 46),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)
    if shot_flash:
        # Flash do recuo: confirma visualmente que o tiro saiu.
        cv2.rectangle(frame, (0, 0), (w - 1, h - 1), (0, 0, 255), 6)
        cv2.putText(frame, "ABRIU = TIRO!", (w // 2 - 190, 64),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 255), 4)
    if help_progress is not None and landmarks:
        # Anel do gesto de ajuda (mão aberta alta segurada).
        cx, cy = int(landmarks[9][0] * w), int(landmarks[9][1] * h)
        cv2.circle(frame, (cx, cy), 64, (120, 120, 120), 4)
        cv2.ellipse(frame, (cx, cy), (64, 64), -90, 0,
                    int(360 * help_progress), (0, 255, 255), 9)
        cv2.putText(frame, "AJUDA...", (cx - 70, cy - 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 3)
    if help_visible:
        # Menu de gestos (overlay): repetir o gesto fecha.
        lines = [
            "MENU DE GESTOS",
            "Punho fechado .......... mirar",
            "Abriu a mao ............ atirar",
            "Outra mao encosta punho  recarregar",
            "Maos juntas peito 2,5s . pausa",
            "Mao aberta p/ cima 0,7s  abre/fecha ajuda",
            "Joinha segurado 0,5s ... START (tecla 1)",
            "Polegar p/ baixo 0,5s .. COIN (tecla 5)",
            "Menu (tecla M): aberta arma, fechar clica",
            "Punho alto segurado .... voltar (menu)",
            "Teclas: q sai  s CONFIGURAR  m jogo/menu  h mao",
            "        c cantos  1 start  5 coin",
        ]
        pw = min(w - 40, 560)
        ph = 34 + 30 * len(lines)
        x0, y0 = (w - pw) // 2, max(36, (h - ph) // 2)
        overlay = frame.copy()
        cv2.rectangle(overlay, (x0, y0), (x0 + pw, y0 + ph),
                      (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.82, frame, 0.18, 0, frame)
        cv2.rectangle(frame, (x0, y0), (x0 + pw, y0 + ph),
                      (0, 255, 255), 2)
        for i, line in enumerate(lines):
            cv2.putText(frame, line, (x0 + 22, y0 + 38 + 30 * i),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.85 if i == 0 else 0.62,
                        (0, 255, 255) if i == 0 else (255, 255, 255),
                        2)
    else:
        hint = "AJUDA: mao aberta p/ cima 0,7s | S/botao = CONFIGURAR sem fechar"
        cv2.rectangle(frame, (0, h - 40), (w - 1, h - 1), (0, 0, 0), -1)
        cv2.putText(frame, hint, (10, h - 13),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 255, 255), 2)
    # Botão ⚙ CONFIGURAR (clicável) — volta à interface sem fechar.
    bx0, by0, bx1, by1 = config_button_rect(w, h)
    cv2.rectangle(frame, (bx0, by0), (bx1, by1), (32, 24, 16), -1)
    cv2.rectangle(frame, (bx0, by0), (bx1, by1), (0, 200, 255), 2)
    cv2.putText(frame, "CONFIGURAR (tecla S)", (bx0 + 14, by1 - 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 200, 255), 2)
    if big_state and not help_visible:
        (tw, _), _ = cv2.getTextSize(big_state, cv2.FONT_HERSHEY_SIMPLEX,
                                     1.1, 3)
        x0 = max(8, (w - tw) // 2)
        cv2.rectangle(frame, (x0 - 14, 40), (x0 + tw + 14, 92),
                      (0, 0, 0), -1)
        cv2.putText(frame, big_state, (x0, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 255, 0), 3)
    cv2.putText(frame, f"v{__version__} | {state} | {fps:.0f} fps", (10, 24),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    if not getattr(_draw_preview, "_placed", False):
        # (callback do botão ⚙ é registrado em run via _mouse_cb)
        # Preview pequena no canto: nao cobre o centro do jogo nem
        # recebe o clique da mira (antes abria grande no meio).
        cv2.namedWindow(PREVIEW_TITLE, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(PREVIEW_TITLE, 480, 360)
        cv2.moveWindow(PREVIEW_TITLE, 0, 0)
        if mouse_cb is not None:
            cv2.setMouseCallback(PREVIEW_TITLE, mouse_cb)
        _draw_preview._placed = True
    cv2.imshow(PREVIEW_TITLE, frame)
