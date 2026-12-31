"""Tela inicial simples (v0.14): quem atira/recarrega/start/coin.

Botões grandes, sem PowerShell: presets (só gesto / mão mira +
mouse atira / mão mira + joystick), por ação gesto liga-desliga,
botão do mouse e "apertar botão do joystick p/ mapear".
A mira é sempre a mão na câmera. Salva no config ao clicar JOGAR.
Sem tkinter (Linux mínimo): pula a tela e usa o config salvo.
"""
from __future__ import annotations

import time

from .external_inputs import ExternalInputs
from .input_bindings import (ACTIONS, ACTION_LABELS, MOUSE_BUTTONS,
                             MOUSE_LABELS)


def show_setup(cfg) -> bool:
    """True = jogar; False = usuário fechou sem jogar."""
    try:
        import tkinter as tk
    except ImportError:
        print("Sem interface gráfica (tkinter): usando config salvo. "
              "Mira na mão; fontes:", _summary(cfg))
        return True

    ext = ExternalInputs()
    root = tk.Tk()
    root.title("Mão na Mira — quem atira?")
    root.geometry("720x640")
    result = {"play": False}
    capture = {"action": None, "deadline": 0.0, "baseline": set()}

    tk.Label(root, text="🎯 Mão na Mira", font=("Arial", 26, "bold")).pack(pady=8)
    tk.Label(root, text="A mira é sempre a sua mão na câmera.\n"
                        "Escolha quem atira, recarrega, dá start e coin:",
             font=("Arial", 13)).pack()
    pad_label = tk.Label(
        root, font=("Arial", 12, "bold"),
        text=("🎮 Joystick detectado: " + ext.gamepad_name)
        if ext.gamepad_name else
        "🎮 Nenhum joystick detectado (conecte e reabra, ou use gesto/mouse)")
    pad_label.pack(pady=6)

    rows = {}

    def refresh():
        for action in ACTIONS:
            src = cfg.inputs.get(action)
            rows[action]["gesture"].config(
                text="✋ Gesto: LIGADO" if src.gesture else "✋ Gesto: desligado",
                bg="#2e7d32" if src.gesture else "#eeeeee",
                fg="white" if src.gesture else "black")
            rows[action]["mouse"].config(text="🖱 " + MOUSE_LABELS[src.mouse])
            rows[action]["pad"].config(
                text=(f"🎮 Botão {src.gamepad_button}" if src.gamepad_button
                      else "🎮 Apertar botão p/ mapear"))

    def preset(name):
        cfg.inputs.apply_preset(name)
        refresh()

    presets = tk.Frame(root)
    presets.pack(pady=8)
    for text, name in (("✋ Só gesto", "gesture"),
                       ("🖱 Mão mira + mouse atira", "mouse"),
                       ("🎮 Mão mira + joystick", "gamepad")):
        tk.Button(presets, text=text, font=("Arial", 13, "bold"),
                  height=2, command=lambda n=name: preset(n)).pack(
                      side="left", padx=4)

    for action in ACTIONS:
        frame = tk.LabelFrame(root, text=ACTION_LABELS[action],
                              font=("Arial", 14, "bold"))
        frame.pack(fill="x", padx=16, pady=5)
        src = cfg.inputs.get(action)

        def toggle_gesture(a=action):
            s = cfg.inputs.get(a)
            s.gesture = not s.gesture
            refresh()

        def cycle_mouse(a=action):
            s = cfg.inputs.get(a)
            i = MOUSE_BUTTONS.index(s.mouse)
            s.mouse = MOUSE_BUTTONS[(i + 1) % len(MOUSE_BUTTONS)]
            refresh()

        def start_capture(a=action):
            capture.update(action=a, deadline=time.monotonic() + 10,
                           baseline=ext.gamepad_pressed())
            rows[a]["pad"].config(text="🎮 Aperte o botão do joystick…")

        def clear_pad(a=action):
            s = cfg.inputs.get(a)
            s.gamepad_button = s.gamepad_name = None
            refresh()

        rows[action] = {
            "gesture": tk.Button(frame, font=("Arial", 12, "bold"),
                                 height=2, width=20, command=toggle_gesture),
            "mouse": tk.Button(frame, font=("Arial", 12, "bold"),
                               height=2, width=20, command=cycle_mouse),
            "pad": tk.Button(frame, font=("Arial", 12, "bold"),
                             height=2, width=28, command=start_capture),
        }
        for btn in rows[action].values():
            btn.pack(side="left", padx=4, pady=4)
        tk.Button(frame, text="✖", font=("Arial", 12), height=2,
                  command=clear_pad).pack(side="left")

    always = tk.BooleanVar(value=cfg.show_setup)
    tk.Checkbutton(root, text="Abrir esta tela toda vez que iniciar",
                   variable=always, font=("Arial", 12)).pack(pady=6)
    tk.Label(root, text="Mouse atirando: o clique passa direto pro jogo, "
                        "na mira da mão — o programa não atrapalha.",
             font=("Arial", 11)).pack()

    def play():
        cfg.show_setup = bool(always.get())
        try:
            cfg.save(cfg.config_file)
            print("Configuração salva em", cfg.config_file, "—", _summary(cfg))
        except OSError as exc:
            print("Não consegui salvar o config:", exc)
        result["play"] = True
        root.destroy()

    tk.Button(root, text="▶  JOGAR", font=("Arial", 22, "bold"),
              bg="#2e7d32", fg="white", height=2, width=24,
              command=play).pack(pady=12)

    def poll_capture():
        if capture["action"]:
            pressed = ext.gamepad_pressed() - capture["baseline"]
            if pressed:
                action = capture["action"]
                src = cfg.inputs.get(action)
                src.gamepad_button = sorted(pressed)[0]
                src.gamepad_name = ext.gamepad_name
                if action in ("shoot", "reload"):
                    src.gesture = False   # não duplicar com o gesto
                capture["action"] = None
                refresh()
            elif time.monotonic() > capture["deadline"]:
                capture["action"] = None
                refresh()
        if ext.gamepad_name:
            pad_label.config(text="🎮 Joystick detectado: " + ext.gamepad_name)
        root.after(80, poll_capture)

    refresh()
    poll_capture()
    root.mainloop()
    return result["play"]


def _summary(cfg) -> str:
    return "; ".join(f"{a}={cfg.inputs.get(a).describe()}"
                     for a in ACTIONS)
