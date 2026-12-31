"""Tema visual do Mão na Mira (v0.15): escuro gamer, sem cara de
Windows antigo. Compartilhado pela tela inicial e pela janela de
atualização: fundo azul-noite, painéis, acento verde/ciano da mira,
botões grandes com hover e ícone de mira desenhado na hora."""
from __future__ import annotations

BG = "#0b0f1a"          # azul-noite
PANEL = "#151c2e"       # painel
PANEL_2 = "#1c2740"     # painel claro / botão
BORDER = "#2a3a5c"
TEXT = "#eef3ff"
MUTED = "#93a4c4"
ACCENT = "#2ee66b"      # verde da mira
ACCENT_DARK = "#0d3d20"
CYAN = "#38d6f5"
RED = "#ff4d4d"
FONT = "Segoe UI"       # Windows; Linux cai p/ fonte padrão parecida


def font(size: int, bold: bool = False):
    return (FONT, size, "bold") if bold else (FONT, size)


def style_window(root, title: str, size: str) -> None:
    root.title(title)
    root.geometry(size)
    root.configure(bg=BG)
    root.resizable(False, False)
    try:  # ícone da mira na barra de título/taskbar
        import base64
        import tkinter as tk
        from .shortcut import icon_png
        img = tk.PhotoImage(data=base64.b64encode(icon_png(64)))
        root.iconphoto(True, img)
        root._mao_icon = img            # segurar a referência
    except Exception:
        pass
    try:  # centralizar na tela
        root.update_idletasks()
        w, h = (int(p) for p in size.split("x"))
        x = (root.winfo_screenwidth() - w) // 2
        y = (root.winfo_screenheight() - h) // 2
        root.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")
    except Exception:
        pass


def draw_crosshair(canvas, cx: int, cy: int, r: int = 34) -> None:
    """Mira verde/ciano com centro vermelho, igual ao ícone."""
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                       outline=ACCENT, width=4)
    canvas.create_oval(cx - r * 0.62, cy - r * 0.62,
                       cx + r * 0.62, cy + r * 0.62,
                       outline=CYAN, width=2)
    for x0, y0, x1, y1 in ((cx, cy - r - 10, cx, cy - 12),
                           (cx, cy + 12, cx, cy + r + 10),
                           (cx - r - 10, cy, cx - 12, cy),
                           (cx + 12, cy, cx + r + 10, cy)):
        canvas.create_line(x0, y0, x1, y1, fill=ACCENT, width=4,
                           capstyle="round")
    canvas.create_oval(cx - 6, cy - 6, cx + 6, cy + 6,
                       fill=RED, outline="")


def button(parent, text, command, *, primary=False, size=13,
           width=None, height=2):
    """Botão grande escuro com hover; primary = verde JOGAR."""
    import tkinter as tk
    bg = ACCENT if primary else PANEL_2
    fg = "#06270f" if primary else TEXT
    hover = "#5cf08a" if primary else "#27355a"
    btn = tk.Button(parent, text=text, command=command,
                    font=font(size, bold=True), bg=bg, fg=fg,
                    activebackground=hover, activeforeground=fg,
                    relief="flat", bd=0, cursor="hand2",
                    highlightthickness=1, highlightbackground=BORDER,
                    highlightcolor=CYAN, width=width, height=height,
                    padx=14, pady=6)
    btn.bind("<Enter>", lambda _e: btn.config(bg=hover))
    btn.bind("<Leave>", lambda _e: btn.config(bg=bg))
    btn._base_bg = bg
    return btn


def label(parent, text, *, size=12, bold=False, color=TEXT, **kw):
    import tkinter as tk
    return tk.Label(parent, text=text, font=font(size, bold),
                    bg=kw.pop("bg", BG), fg=color, **kw)


def panel(parent, **kw):
    import tkinter as tk
    return tk.Frame(parent, bg=PANEL, highlightthickness=1,
                    highlightbackground=BORDER, **kw)
