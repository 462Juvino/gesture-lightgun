"""Laço principal: câmera -> mão -> gestos/mira -> saída virtual.

Janela de preview mostra a mira, o estado do gesto e o FPS.
Teclas na janela: q sai, c recalibra (4 cantos), 1 start, 5 coin
(reserva pelo teclado), espaço captura o canto durante a calibração.
"""
from __future__ import annotations

import time
from pathlib import Path

from .calibration import CORNER_NAMES, Calibration
from .camera import Camera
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


def run(cfg: Config, calibrate_first: bool = False) -> int:
    import cv2

    calibration = _load_calibration(cfg)
    smoother = AimSmoother(cfg.min_cutoff, cfg.beta, cfg.deadzone,
                           cfg.predict_ms)
    gestures = GestureMachine(cfg.gestures)
    calibrating: list[tuple[float, float]] = [] if calibrate_first else []
    calibrating_active = calibrate_first

    with Camera(cfg.camera, cfg.width, cfg.height, cfg.fps) as cam, \
            create_output(cfg.output) as out:
        tracker = HandTracker(cfg.model_path)
        print(f"Saída: {out.name} | câmera {cfg.camera} | "
              "q sai, c recalibra, 1 start, 5 coin")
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

                if landmarks:
                    # 👉 mão-arma mira sempre pela ponta do indicador.
                    ax, ay = aim_point(
                        landmarks,
                        "index" if is_gun_hand(landmarks) else cfg.aim_point)
                    if calibrating_active:
                        state = (f"calibrando: aponte p/ canto "
                                 f"{CORNER_NAMES[len(calibrating)]} e "
                                 "aperte ESPAÇO")
                    else:
                        mx, my = calibration.map(ax, ay)
                        aim_screen = smoother.update(mx, my, now)
                        out.move(*aim_screen)
                        icon = {"gun": "ARMA (mira no indicador, "
                                        "flick p/ cima = TIRO)",
                                "open": "MAO ABERTA (mira)",
                                "fist": "PUNHO (segure 1s = clique)",
                                "other": "mao"}[hand_state(landmarks)]
                        state = f"{icon} | pinca {pinch_ratio(landmarks):.2f}"
                        for event in gestures.update(landmarks, now):
                            _dispatch(event, cfg, out)
                            state = f"evento: {event.value}"
                            if event is GestureEvent.SHOOT:
                                last_shot_t = now
                else:
                    gestures.update(None, now)
                    smoother.reset()

                _draw_preview(cv2, frame, landmarks, aim_screen, state,
                              fps_ema, gestures.hold_progress(),
                              shot_flash=now - last_shot_t < 0.25)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord("c"):
                    calibrating, calibrating_active = [], True
                    print("Calibração: aponte para cada canto da TV e "
                          "aperte ESPAÇO (ordem: sup. esq., sup. dir., "
                          "inf. dir., inf. esq.)")
                elif key == ord(" ") and calibrating_active and landmarks:
                    calibrating.append(aim_point(landmarks, cfg.aim_point))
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
                  progress=None, shot_flash=False) -> None:
    h, w = frame.shape[:2]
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
