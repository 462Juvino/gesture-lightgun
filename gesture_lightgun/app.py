"""Laço principal: câmera -> mão/objeto -> gestos/mira -> saída virtual.

Dois modos de mira:
- hand (padrão): ponta do indicador/palma via MediaPipe.
- color: objeto colorido segurado na mão (ex.: controle da TV) —
  maior bloco da cor em HSV vira a mira, flick pra cima atira.
  A mão continua sendo lida para pinça/punho/voltar/start/coin.

Janela de preview mostra a mira, o estado do gesto e o FPS.
Teclas na janela: q sai, c recalibra (4 cantos), o calibra a cor do
objeto, 1 start, 5 coin (reserva pelo teclado), espaço captura o
canto durante a calibração / amostra a cor no centro.
"""
from __future__ import annotations

import time
from pathlib import Path

from .calibration import CORNER_NAMES, Calibration
from .camera import Camera
from .color_tracking import (ColorAimTracker, ObjectRecoil,
                             sample_center_color)
from .config import Config
from .gestures import (GestureEvent, GestureMachine, hand_state,
                       is_gun_hand, pinch_ratio)
from .outputs import create_output
from .smoothing import AimSmoother
from .tracking import HandTracker, aim_point


def _load_calibration(cfg: Config) -> Calibration:
    path = Path(cfg.calibration_file)
    if path.exists():
        print(f"Calibração carregada de {path}")
        return Calibration.load(path)
    print("Sem calibração salva: usando caixa central padrão. "
          "Aperte 'c' na janela (ou rode com --calibrate) para calibrar.")
    return Calibration()


def run(cfg: Config, calibrate_first: bool = False,
        calibrate_color_first: bool = False) -> int:
    import cv2

    calibration = _load_calibration(cfg)
    smoother = AimSmoother(cfg.min_cutoff, cfg.beta, cfg.deadzone,
                           cfg.predict_ms)
    gestures = GestureMachine(cfg.gestures)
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
        print(f"Saída: {out.name} | câmera {cfg.camera} | mira: "
              f"{aim_desc} | q sai, c recalibra, o cor do objeto, "
              "1 start, 5 coin")
        if color_calibrating:
            print("Calibração da cor: segure o objeto no CENTRO da "
                  "câmera (dentro da caixa) e aperte ESPAÇO.")
        fps_ema, last_t, last_frame_t = 0.0, time.monotonic(), 0.0
        last_shot_t = -1e9  # flash "TIRO!" na preview após o recuo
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
                landmarks = tracker.process(frame)
                state = "sem mão"
                aim_screen = None
                aim_cam = None      # ponto de mira no quadro da câmera

                # --- Mira pelo objeto colorido (modo color) ---
                object_held = False
                if color_mode and not color_calibrating:
                    aim_cam, object_held = color_tracker.update(frame, now)
                    if aim_cam is not None and not calibrating_active:
                        # 🔫 Flick do objeto pra cima = tiro.
                        if object_recoil.update(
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
                    # 👉 mão-arma mira sempre pela ponta do indicador.
                    hand_aim = aim_point(
                        landmarks,
                        "index" if is_gun_hand(landmarks) else cfg.aim_point)
                    if not color_mode:
                        aim_cam = hand_aim
                    icon = {"gun": "ARMA (mira no indicador, "
                                    "flick p/ cima = TIRO)",
                            "open": "MAO ABERTA (mira)",
                            "fist": "PUNHO (segure 1s = clique)",
                            "other": "mao"}[hand_state(landmarks)]
                    state = f"{icon} | pinca {pinch_ratio(landmarks):.2f}"
                    if not calibrating_active and not color_calibrating:
                        for event in gestures.update(landmarks, now):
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
                    state = (f"calibrando: aponte p/ canto "
                             f"{CORNER_NAMES[len(calibrating)]} e "
                             "aperte ESPAÇO")
                elif aim_cam is not None:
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
                    if color_mode:
                        state = (f"objeto {cfg.object_color} não visto: "
                                 "mostre o objeto colorido p/ câmera")

                _draw_preview(cv2, frame, landmarks, aim_screen, state,
                              fps_ema, gestures.hold_progress(),
                              shot_flash=now - last_shot_t < 0.25,
                              color_tracker=color_tracker if color_mode
                              else None,
                              color_calibrating=color_calibrating)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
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
        out.click("left")
    elif event is GestureEvent.RELOAD:
        out.click("right")
    elif event is GestureEvent.CLICK:
        out.click("left")   # confirmar em menu (tiro rápido é a pinça)
    elif event is GestureEvent.BACK:
        out.key(cfg.back_key)
    elif event is GestureEvent.START:
        out.key(cfg.start_key)
    elif event is GestureEvent.COIN:
        out.key(cfg.coin_key)


def _draw_preview(cv2, frame, landmarks, aim_screen, state, fps,
                  progress=None, shot_flash=False, color_tracker=None,
                  color_calibrating=False) -> None:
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
    if landmarks:
        for x, y in landmarks:
            cv2.circle(frame, (int(x * w), int(y * h)), 3, (0, 255, 0), -1)
    if aim_screen:
        cx, cy = int(aim_screen[0] * w), int(aim_screen[1] * h)
        cv2.drawMarker(frame, (cx, cy), (0, 0, 255),
                       cv2.MARKER_CROSS, 24, 2)
    if progress and landmarks:
        # Anel do punho: enche em 1s; abrir a mão cancela.
        kind, frac = progress
        cx, cy = int(landmarks[9][0] * w), int(landmarks[9][1] * h)
        cv2.circle(frame, (cx, cy), 34, (120, 120, 120), 3)
        cv2.ellipse(frame, (cx, cy), (34, 34), -90, 0, int(360 * frac),
                    (0, 200, 255), 5)
        label = "VOLTAR..." if kind is GestureEvent.BACK else "CLIQUE..."
        cv2.putText(frame, label, (cx - 40, cy - 46),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)
    if shot_flash:
        # Flash do recuo: confirma visualmente que o tiro saiu.
        cv2.rectangle(frame, (0, 0), (w - 1, h - 1), (0, 0, 255), 6)
        cv2.putText(frame, "TIRO!", (w // 2 - 70, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 255), 4)
    cv2.putText(frame, f"{state} | {fps:.0f} fps", (10, 24),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.imshow("Gesture Lightgun - preview (q sai)", frame)
