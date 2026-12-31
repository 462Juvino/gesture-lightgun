"""Tela inicial (v0.15, visual gamer escuro): quem atira?

Fluxo em 3 passos na tela: 1 escolha quem atira (presets ou por
ação gesto/mouse/joystick) → 2 ▶ JOGAR abre a câmera → 3 levante
a mão da mira e abra o RetroBat/Batocera. Botões grandes, ícone
de mira, sem console. Sem tkinter: pula e usa o config salvo."""
from __future__ import annotations

import time

from . import __version__
from .external_inputs import ExternalInputs
from .input_bindings import (ACTIONS, ACTION_LABELS, MOUSE_BUTTONS,
                             MOUSE_LABELS)
from .ui_theme import (ACCENT, ACCENT_DARK, BG, CYAN, MUTED, PANEL,
                       TEXT, button, draw_crosshair, font, label,
                       panel, style_window)

STEPS = ("1  Escolha quem atira", "2  ▶ JOGAR abre a câmera",
         "3  Levante a mão e abra o RetroBat")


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
    style_window(root, "Mão na Mira", "900x760")
    result = {"play": False}
    capture = {"action": None, "deadline": 0.0, "baseline": set()}

    # Cabeçalho: mira desenhada + título + versão
    head = tk.Frame(root, bg=BG)
    head.pack(fill="x", padx=28, pady=(18, 4))
    canvas = tk.Canvas(head, width=96, height=96, bg=BG,
                       highlightthickness=0)
    canvas.pack(side="left")
    draw_crosshair(canvas, 48, 48, 34)
    titles = tk.Frame(head, bg=BG)
    titles.pack(side="left", padx=14)
    label(titles, "MÃO NA MIRA", size=30, bold=True).pack(anchor="w")
    label(titles, "Sua mão é a pistola. A mira segue você.",
          size=13, color=CYAN).pack(anchor="w")
    label(head, f"v{__version__}", size=11, color=MUTED).pack(
        side="right", anchor="n")

    # 3 passos
    steps = tk.Frame(root, bg=BG)
    steps.pack(fill="x", padx=28, pady=10)
    for text in STEPS:
        chip = panel(steps)
        chip.pack(side="left", expand=True, fill="x", padx=4)
        label(chip, text, size=12, bold=True, bg=PANEL).pack(pady=8)

    pad_label = label(root, size=12, bold=True, color=CYAN, text=(
        "🎮 Joystick: " + ext.gamepad_name) if ext.gamepad_name else
        "🎮 Nenhum joystick detectado — gesto e mouse funcionam igual")
    pad_label.pack(pady=4)

    rows = {}

    def refresh():
        for action in ACTIONS:
            src = cfg.inputs.get(action)
            g = rows[action]["gesture"]
            g.config(text="✋ Gesto LIGADO" if src.gesture
                     else "✋ Gesto desligado",
                     bg=ACCENT_DARK if src.gesture else "#1c2740",
                     fg=ACCENT if src.gesture else MUTED)
            g._base_bg = g.cget("bg")
            rows[action]["mouse"].config(
                text="🖱 " + MOUSE_LABELS[src.mouse])
            rows[action]["pad"].config(
                text=(f"🎮 Botão {src.gamepad_button}"
                      if src.gamepad_button
                      else "🎮 Apertar botão p/ mapear"))

    def preset(name):
        cfg.inputs.apply_preset(name)
        refresh()

    presets = tk.Frame(root, bg=BG)
    presets.pack(fill="x", padx=28, pady=8)
    for text, name in (("✋  Só gesto", "gesture"),
                       ("🖱  Mão mira + mouse atira", "mouse"),
                       ("🎮  Mão mira + joystick", "gamepad")):
        button(presets, text, lambda n=name: preset(n), size=13,
               height=2).pack(side="left", expand=True, fill="x",
                              padx=4)

    for action in ACTIONS:
        frame = panel(root)
        frame.pack(fill="x", padx=28, pady=5)
        label(frame, ACTION_LABELS[action], size=14, bold=True,
              bg=PANEL, width=16, anchor="w").pack(
                  side="left", padx=(14, 4), pady=10)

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
            rows[a]["pad"].config(text="🎮 Aperte o botão…")

        def clear_pad(a=action):
            s = cfg.inputs.get(a)
            s.gamepad_button = s.gamepad_name = None
            refresh()

        rows[action] = {
            "gesture": button(frame, "", toggle_gesture, size=12,
                              width=18),
            "mouse": button(frame, "", cycle_mouse, size=12,
                            width=18),
            "pad": button(frame, "", start_capture, size=12,
                          width=26),
        }
        for btn in rows[action].values():
            btn.pack(side="left", expand=True, fill="x",
                     padx=4, pady=8)
        button(frame, "✖", clear_pad, size=12, width=3).pack(
            side="left", padx=(0, 10))

    bottom = tk.Frame(root, bg=BG)
    bottom.pack(fill="x", padx=28, pady=(8, 0))
    always = tk.BooleanVar(value=cfg.show_setup)
    tk.Checkbutton(bottom, text="Abrir esta tela toda vez",
                   variable=always, font=font(11), bg=BG, fg=MUTED,
                   activebackground=BG, activeforeground=TEXT,
                   selectcolor=PANEL, cursor="hand2").pack(side="left")
    label(bottom, "Mouse atirando: o clique passa direto pro jogo, "
                  "na mira da mão.", size=11, color=MUTED).pack(
                      side="right")

    def play():
        cfg.show_setup = bool(always.get())
        try:
            cfg.save(cfg.config_file)
        except OSError as exc:
            print("Não consegui salvar o config:", exc)
        result["play"] = True
        root.destroy()

    button(root, "▶   JOGAR", play, primary=True, size=24,
           height=2).pack(fill="x", padx=28, pady=(12, 6))
    label(root, "Depois do JOGAR: levante a mão da mira, segure um "
                "instante pra travar, e abra o RetroBat / Batocera.",
          size=12, color=MUTED).pack(pady=(0, 14))

    def poll_capture():
        if capture["action"]:
            pressed = ext.gamepad_pressed() - capture["baseline"]
            if pressed:
                action = capture["action"]
                src = cfg.inputs.get(action)
                src.gamepad_button = sorted(pressed)[0]
                src.gamepad_name = ext.gamepad_name
                if action in ("shoot", "reload"):
                    src.gesture = False
                capture["action"] = None
                refresh()
            elif time.monotonic() > capture["deadline"]:
                capture["action"] = None
                refresh()
        if ext.gamepad_name:
            pad_label.config(text="🎮 Joystick: " + ext.gamepad_name)
        root.after(80, poll_capture)

    refresh()
    poll_capture()
    root.mainloop()
    return result["play"]


def _summary(cfg) -> str:
    return "; ".join(f"{a}={cfg.inputs.get(a).describe()}"
                     for a in ACTIONS)
