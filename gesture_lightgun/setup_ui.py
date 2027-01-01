"""Tela inicial/configuração (v0.18, visual profissional em canvas): quem atira?

Fluxo em 3 passos na tela: 1 escolha como mira (✋ mão na câmera
ou 📱 celular pistola) e quem atira (presets ou por ação
gesto/mouse/joystick) → 2 ▶ JOGAR → 3 levante a mão da mira ou
escaneie o QR do celular e abra o RetroBat/Batocera. Botões
grandes, ícone de mira, sem console. O ▶ JOGAR mora num rodapé fixo, sempre
visível mesmo com a janela não maximizada/tela pequena: o
conteúdo rola, o rodapé não. Reabre no meio do jogo (v0.17,
returning=True: botão ⚙/tecla S na preview) sem fechar o programa:
a mira pausa, ajusta, ▶ VOLTAR AO JOGO salva e retoma. Sem
tkinter: pula e usa o config."""
from __future__ import annotations

import time

from . import __version__
from .external_inputs import ExternalInputs
from .input_bindings import (ACTIONS, ACTION_LABELS, MOUSE_BUTTONS,
                             MOUSE_LABELS)
from .ui_theme import (ACCENT, ACCENT_DARK, BG, CYAN, MUTED, PANEL,
                       TEXT, button, draw_crosshair, font, label,
                       panel, preset_card, rounded_card, style_window)

STEPS = ("1  Como mira / quem atira", "2  ▶ JOGAR",
         "3  Mão na câmera ou QR")


def aim_note_text(cfg) -> str:
    """Aviso honesto de como a mira funciona no modo escolhido."""
    if getattr(cfg, "aim_mode", "hand") == "phone":
        return ("📱 Celular pistola: sem câmera. Ao clicar ▶ JOGAR, "
                "o navegador abre uma página com QR/código da sala; "
                "escaneie com o celular, ative o sensor, aponte pro "
                "meio da TV e calibre o centro. Mexer o celular "
                "mira (mouse absoluto), tocar atira e o botão azul "
                "recarrega. Funciona na mesma rede ou pela internet "
                "(PeerJS/WebRTC grátis); não feche a página do QR "
                "enquanto joga. É 1 jogador.")
    return ("✋ Mão na câmera: como sempre — punho mira, abriu "
            "atira (objeto colorido continua valendo se foi "
            "escolhido no config/CLI).")


def players_note_text(cfg) -> str:
    """Aviso honesto do modo escolhido (1 ou 2 jogadores)."""
    if getattr(cfg, "aim_mode", "hand") == "phone":
        return "📱 Celular pistola é 1 jogador (o celular é a gun)."
    if getattr(cfg, "players", 1) == 2:
        return ("2 jogadores: P1 (esquerda, verde) levanta a mão e "
                "trava, depois o P2 (direita, ciano). Cada um no "
                "seu lado — cruzar as mãos pode trocar os "
                "jogadores. P1 mira no mouse como sempre; P2 mira "
                "desenhada na preview e atira na tecla "
                f"'{cfg.p2_shoot_key}' (configurável no "
                "config/--p2-shoot-key). Emulador com 2 guns de "
                "verdade exige um 2º dispositivo: este modo não "
                "cria a 2ª gun. Recarga encostando a outra mão e "
                "pausa 🙏 são só do 1 jogador.")
    return "1 jogador: como sempre — a outra mão recarrega e pausa."


def show_setup(cfg, returning: bool = False) -> bool:
    """True = jogar/voltar ao jogo; False = fechou sem jogar.

    returning=True: reaberta da preview no meio do jogo (⚙/S);
    o botão vira ▶ VOLTAR AO JOGO e fechar no X só volta ao jogo
    (quem chama retoma de qualquer jeito, sem fechar o programa).
    """
    try:
        import tkinter as tk
    except ImportError:
        print("Sem interface gráfica (tkinter): usando config salvo. "
              "Mira na mão; fontes:", _summary(cfg))
        return True

    ext = ExternalInputs()
    root = tk.Tk()
    # Cabe na tela mesmo pequena/com escala: nunca maior que ela.
    win_w = min(900, max(640, root.winfo_screenwidth() - 40))
    win_h = min(760, max(480, root.winfo_screenheight() - 80))
    style_window(root, "Mão na Mira", f"{win_w}x{win_h}")
    root.resizable(True, True)
    root.minsize(640, 480)
    result = {"play": False}
    capture = {"action": None, "deadline": 0.0, "baseline": set()}

    # Rodapé FIXO primeiro (pack side=bottom reserva o espaço):
    # ▶ JOGAR sempre visível, janela maximizada ou não.
    footer = tk.Frame(root, bg=BG, highlightthickness=1,
                      highlightbackground="#2a3a5c")
    footer.pack(side="bottom", fill="x")

    # Conteúdo rolável acima do rodapé (canvas + scrollbar + roda).
    scroll = tk.Canvas(root, bg=BG, highlightthickness=0)
    bar = tk.Scrollbar(root, orient="vertical",
                       command=scroll.yview)
    scroll.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    scroll.pack(side="top", fill="both", expand=True)
    content = tk.Frame(scroll, bg=BG)
    win_id = scroll.create_window((0, 0), window=content,
                                  anchor="nw")
    content.bind("<Configure>", lambda _e: scroll.configure(
        scrollregion=scroll.bbox("all")))
    scroll.bind("<Configure>", lambda e: scroll.itemconfigure(
        win_id, width=e.width))

    def _wheel(event):
        delta = getattr(event, "delta", 0)
        if delta:
            scroll.yview_scroll(-1 if delta > 0 else 1, "units")
        elif getattr(event, "num", 0) == 4:
            scroll.yview_scroll(-1, "units")
        elif getattr(event, "num", 0) == 5:
            scroll.yview_scroll(1, "units")

    root.bind_all("<MouseWheel>", _wheel)
    root.bind_all("<Button-4>", _wheel)
    root.bind_all("<Button-5>", _wheel)

    # Cabeçalho: mira desenhada + título + versão
    head = tk.Frame(content, bg=BG)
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
    steps = tk.Frame(content, bg=BG)
    steps.pack(fill="x", padx=28, pady=10)
    for text in STEPS:
        chip_canvas, chip = rounded_card(steps, height=52)
        chip_canvas.pack(side="left", expand=True, fill="x", padx=4)
        label(chip, text, size=12, bold=True, bg=PANEL).pack(
            expand=True)

    pad_label = label(content, size=12, bold=True, color=CYAN, text=(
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

    preset_cards = {}

    def preset(name):
        cfg.inputs.apply_preset(name)
        for key, card in preset_cards.items():
            card.set_selected(key == name)
        refresh()

    # Como você mira? ✋ mão na câmera (padrão de sempre) ou
    # 📱 celular pistola (giroscópio via PeerJS, sem câmera).
    # Escolher celular força 1 jogador; voltar pra mão preserva
    # objeto colorido se ele estava ligado pelo config/CLI.
    label(content, "Como você mira?", size=16, bold=True).pack(
        anchor="w", padx=32, pady=(10, 2))
    aim_frame = tk.Frame(content, bg=BG)
    aim_frame.pack(fill="x", padx=28, pady=8)
    aim_cards = {}
    aim_note = label(content, size=11, color=MUTED, text="",
                     wraplength=820, justify="left")

    def set_aim(mode):
        if mode == "phone":
            cfg.aim_mode = "phone"
            set_players(1)
        elif cfg.aim_mode == "phone":
            cfg.aim_mode = "hand"
        for key, card in aim_cards.items():
            card.set_selected(key == mode)
        aim_note.config(text=aim_note_text(cfg))
        players_note.config(text=players_note_text(cfg))

    for icon, title, desc, mode in (
            ("✋", "Mão na câmera", "Punho mira, abriu atira", "hand"),
            ("📱", "Celular pistola",
             "QR no PC · giroscópio mira · toque atira", "phone")):
        card = preset_card(aim_frame, icon, title, desc,
                           lambda m=mode: set_aim(m))
        card.pack(side="left", expand=True, fill="x", padx=4)
        aim_cards[mode] = card
    aim_note.pack(anchor="w", padx=32, pady=(0, 4))

    label(content, "Quem atira?", size=16, bold=True).pack(
        anchor="w", padx=32, pady=(10, 2))
    presets = tk.Frame(content, bg=BG)
    presets.pack(fill="x", padx=28, pady=8)
    for icon, title, desc, name in (
            ("✋", "Só gesto", "Abriu a mão, atirou", "gesture"),
            ("🖱", "Mouse atira", "Mão mira, clique atira", "mouse"),
            ("🎮", "Joystick atira", "Mão mira, botão atira",
             "gamepad")):
        card = preset_card(presets, icon, title, desc,
                           lambda n=name: preset(n))
        card.pack(side="left", expand=True, fill="x", padx=4)
        preset_cards[name] = card
    _shoot = cfg.inputs.get("shoot")
    _initial = ("mouse" if _shoot.mouse else
                "gamepad" if _shoot.gamepad_button else "gesture")
    preset_cards[_initial].set_selected(True)

    # Quantos jogadores? 1 = como sempre. 2 = cada um trava a sua
    # mão (P1 esquerda/verde, P2 direita/ciano, um de cada vez);
    # P1 mira no mouse, P2 mira na preview e atira por tecla —
    # emulador com 2 guns exige 2º dispositivo, não fingimos um.
    label(content, "Quantos jogadores?", size=16, bold=True).pack(
        anchor="w", padx=32, pady=(12, 2))
    players_frame = tk.Frame(content, bg=BG)
    players_frame.pack(fill="x", padx=28, pady=8)
    player_cards = {}
    players_note = label(content, size=11, color=MUTED, text="",
                         wraplength=820, justify="left")

    def set_players(n):
        if getattr(cfg, "aim_mode", "hand") == "phone":
            n = 1          # celular pistola é 1 jogador
        cfg.players = n
        for key, card in player_cards.items():
            card.set_selected(key == n)
        players_note.config(text=players_note_text(cfg))

    for icon, title, desc, n in (
            ("🎯", "1 jogador", "Padrão: mão mira, outra recarrega", 1),
            ("🎯🎯", "2 jogadores", "P1 mouse · P2 preview + tecla", 2)):
        card = preset_card(players_frame, icon, title, desc,
                           lambda n=n: set_players(n))
        card.pack(side="left", expand=True, fill="x", padx=4)
        player_cards[n] = card
    players_note.pack(anchor="w", padx=32, pady=(0, 4))
    set_players(2 if getattr(cfg, "players", 1) == 2 else 1)
    set_aim("phone" if getattr(cfg, "aim_mode", "hand") == "phone"
            else "hand")

    label(content, "Ajuste fino por ação", size=16, bold=True).pack(
        anchor="w", padx=32, pady=(12, 2))
    for action in ACTIONS:
        card_canvas, frame = rounded_card(content, height=76)
        card_canvas.pack(fill="x", padx=28, pady=5)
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
                              width=18, toggle=True),
            "mouse": button(frame, "", cycle_mouse, size=12,
                            width=18, chip=True),
            "pad": button(frame, "", start_capture, size=12,
                          width=26, chip=True),
        }
        for btn in rows[action].values():
            btn.pack(side="left", expand=True, fill="x",
                     padx=4, pady=8)
        button(frame, "✖", clear_pad, size=12, width=3).pack(
            side="left", padx=(0, 10))

    bottom = tk.Frame(footer, bg=BG)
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

    button(footer, "▶   VOLTAR AO JOGO" if returning else "▶   JOGAR",
           play, primary=True, size=24,
           height=2).pack(fill="x", padx=28, pady=(12, 6))
    label(footer, ("Mira pausada enquanto configura. Salvar volta "
                   "ao jogo sem fechar o programa."
                   if returning else
                   "Depois do JOGAR: levante a mão da mira (ou "
                   "escaneie o QR do celular pistola) e abra o "
                   "RetroBat / Batocera."),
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
