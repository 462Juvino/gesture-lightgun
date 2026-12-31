"""Tema visual profissional do Mão na Mira (v0.18).

Componentes desenhados em canvas (sem framework novo): gradiente,
cards arredondados com sombra suave, botões pill com hover/press,
toggles e chips. Compartilhado pela tela inicial e atualização.
"""
from __future__ import annotations

BG = "#070b14"
BG_TOP = "#0d1830"
BG_BOTTOM = "#05070d"
PANEL = "#111a2c"
PANEL_2 = "#18243c"
PANEL_HOVER = "#213154"
BORDER = "#2b3d63"
TEXT = "#f2f6ff"
MUTED = "#9db0d1"
ACCENT = "#2ee66b"
ACCENT_HOVER = "#5cf08a"
ACCENT_DARK = "#0d3d20"
CYAN = "#38d6f5"
RED = "#ff4d4d"
FONT = "Segoe UI"


def font(size: int, bold: bool = False):
    return (FONT, size, "bold") if bold else (FONT, size)


def _hex_rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, t):
    ra, rb = _hex_rgb(a), _hex_rgb(b)
    return "#%02x%02x%02x" % tuple(
        round(ra[i] + (rb[i] - ra[i]) * t) for i in range(3))


def draw_gradient(canvas, width, height, top=BG_TOP, bottom=BG_BOTTOM):
    """Gradiente vertical suave (faixas finas, barato de desenhar)."""
    steps = max(24, min(96, height // 6 or 24))
    band = height / steps
    for i in range(steps):
        y0 = i * band
        canvas.create_rectangle(
            0, y0, width, y0 + band + 1,
            fill=_mix(top, bottom, i / max(steps - 1, 1)), outline="",
            tags="gradient")


def rounded_rect(canvas, x0, y0, x1, y1, radius=16, **kw):
    """Retângulo de cantos arredondados de verdade (polígono suave)."""
    r = max(0, min(radius, (x1 - x0) / 2, (y1 - y0) / 2))
    points = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
              x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
              x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return canvas.create_polygon(points, smooth=True, **kw)


def draw_card(canvas, x0, y0, x1, y1, *, fill=PANEL, outline=BORDER,
              radius=18, shadow=True):
    if shadow:
        rounded_rect(canvas, x0, y0 + 4, x1, y1 + 4, radius,
                     fill="#02040a", outline="")
    return rounded_rect(canvas, x0, y0, x1, y1, radius,
                        fill=fill, outline=outline, width=1)


def style_window(root, title: str, size: str) -> None:
    root.title(title)
    root.geometry(size)
    root.configure(bg=BG)
    root.resizable(False, False)
    try:
        import base64
        import tkinter as tk
        from .shortcut import icon_png
        img = tk.PhotoImage(data=base64.b64encode(icon_png(64)))
        root.iconphoto(True, img)
        root._mao_icon = img
    except Exception:
        pass
    try:
        root.update_idletasks()
        w, h = (int(p) for p in size.split("x"))
        x = (root.winfo_screenwidth() - w) // 2
        y = (root.winfo_screenheight() - h) // 2
        root.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")
    except Exception:
        pass


def draw_crosshair(canvas, cx: int, cy: int, r: int = 34) -> None:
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


class PillButton:
    """Botão pill desenhado em canvas, com hover/press e toggle.

    Compatível com o uso antigo: pack/grid, config(text=, bg=, fg=),
    cget("bg"). Altura em pixels (height=2 vira botão alto).
    """

    def __init__(self, parent, text, command, *, primary=False,
                 size=13, width=None, height=2, toggle=False,
                 chip=False):
        import tkinter as tk
        self.command = command
        self.primary = primary
        self.toggle = toggle
        self.chip = chip
        self._text = text
        self._size = size
        self._bg = ACCENT if primary else PANEL_2
        self._fg = "#06270f" if primary else TEXT
        self._hover = ACCENT_HOVER if primary else PANEL_HOVER
        self._base_bg = self._bg
        self._state = "normal"
        px_h = 64 if height and height >= 2 else 44
        if chip:
            px_h = 40
        px_w = (width * 9 + 28) if width else 180
        self.canvas = tk.Canvas(parent, width=px_w, height=px_h,
                                bg=parent.cget("bg") if hasattr(
                                    parent, "cget") else BG,
                                highlightthickness=0, cursor="hand2")
        self.canvas.bind("<Configure>", lambda _e: self._draw())
        self.canvas.bind("<Enter>", lambda _e: self._set_hover(True))
        self.canvas.bind("<Leave>", lambda _e: self._set_hover(False))
        self.canvas.bind("<ButtonPress-1>", lambda _e: self._press())
        self.canvas.bind("<ButtonRelease-1>",
                         lambda _e: self._release())
        self._hovering = False
        self._pressed = False
        self._draw()

    # -- desenho -------------------------------------------------
    def _colors(self):
        bg = self._bg
        if self._pressed:
            bg = _mix(bg, "#000000", 0.18)
        elif self._hovering:
            bg = self._hover if self._bg == self._base_bg else \
                _mix(self._bg, "#ffffff", 0.10)
        outline = CYAN if self._hovering else BORDER
        if self.primary:
            outline = ACCENT
        return bg, outline

    def _draw(self):
        c = self.canvas
        w = max(c.winfo_width(), int(c.cget("width")))
        h = max(c.winfo_height(), int(c.cget("height")))
        c.delete("all")
        bg, outline = self._colors()
        radius = min(22, h // 2)
        rounded_rect(c, 2, 5, w - 2, h - 1, radius,
                     fill="#02040a", outline="")
        rounded_rect(c, 2, 2, w - 2, h - 4, radius,
                     fill=bg, outline=outline, width=1)
        if self.toggle:
            on = self._bg == ACCENT_DARK or self._fg == ACCENT
            track_x1 = w - 14
            track_x0 = track_x1 - 38
            cy = h // 2 - 1
            rounded_rect(c, track_x0, cy - 10, track_x1, cy + 10, 10,
                         fill=ACCENT if on else "#33415f", outline="")
            knob_x = track_x1 - 11 if on else track_x0 + 11
            c.create_oval(knob_x - 8, cy - 8, knob_x + 8, cy + 8,
                          fill="#ffffff", outline="")
            c.create_text(16, cy, text=self._text, anchor="w",
                          fill=self._fg, font=font(self._size, True))
        else:
            c.create_text(w // 2, h // 2 - 1, text=self._text,
                          anchor="center", fill=self._fg,
                          font=font(self._size, True))

    def _set_hover(self, on):
        self._hovering = on
        if not on:
            self._pressed = False
        self._draw()

    def _press(self):
        self._pressed = True
        self._draw()

    def _release(self):
        was = self._pressed
        self._pressed = False
        self._draw()
        if was and self.command:
            self.command()

    # -- compatibilidade tk --------------------------------------
    def pack(self, **kw):
        self.canvas.pack(**kw)
        return self

    def grid(self, **kw):
        self.canvas.grid(**kw)
        return self

    def config(self, **kw):
        if "text" in kw:
            self._text = kw.pop("text")
        if "bg" in kw:
            self._bg = kw.pop("bg")
            self._base_bg = self._bg
        if "fg" in kw:
            self._fg = kw.pop("fg")
        if "command" in kw:
            self.command = kw.pop("command")
        self._draw()

    configure = config

    def cget(self, key):
        return {"bg": self._bg, "text": self._text,
                "fg": self._fg}[key]


def button(parent, text, command, *, primary=False, size=13,
           width=None, height=2, toggle=False, chip=False):
    return PillButton(parent, text, command, primary=primary,
                      size=size, width=width, height=height,
                      toggle=toggle, chip=chip)


class PresetCard:
    """Card visual de preset: ícone, título, descrição, selecionado."""

    def __init__(self, parent, icon, title, desc, command):
        import tkinter as tk
        self.command = command
        self.selected = False
        self._hover = False
        self.icon, self.title, self.desc = icon, title, desc
        self.canvas = tk.Canvas(parent, height=104, bg=BG,
                                highlightthickness=0, cursor="hand2")
        self.canvas.bind("<Configure>", lambda _e: self._draw())
        self.canvas.bind("<Enter>", lambda _e: self._set_hover(True))
        self.canvas.bind("<Leave>", lambda _e: self._set_hover(False))
        self.canvas.bind("<ButtonRelease-1>",
                         lambda _e: self.command())
        self._draw()

    def _set_hover(self, on):
        self._hover = on
        self._draw()

    def set_selected(self, on):
        self.selected = bool(on)
        self._draw()

    def _draw(self):
        c = self.canvas
        w = max(c.winfo_width(), 220)
        h = 104
        c.delete("all")
        fill = ACCENT_DARK if self.selected else (
            PANEL_HOVER if self._hover else PANEL)
        outline = ACCENT if self.selected else (
            CYAN if self._hover else BORDER)
        draw_card(c, 3, 3, w - 3, h - 7, fill=fill, outline=outline,
                  radius=20)
        c.create_text(24, 30, text=self.icon, anchor="w",
                      font=font(24), fill=TEXT)
        c.create_text(24, 62, text=self.title, anchor="w",
                      font=font(14, True),
                      fill=ACCENT if self.selected else TEXT)
        c.create_text(24, 84, text=self.desc, anchor="w",
                      font=font(11), fill=MUTED)
        if self.selected:
            c.create_oval(w - 38, 14, w - 16, 36, fill=ACCENT,
                          outline="")
            c.create_text(w - 27, 25, text="✓", anchor="center",
                          font=font(13, True), fill="#06270f")

    def pack(self, **kw):
        self.canvas.pack(**kw)
        return self


def preset_card(parent, icon, title, desc, command):
    return PresetCard(parent, icon, title, desc, command)


def rounded_card(parent, height=76):
    """Card arredondado com frame interno p/ filhos (labels/botões).

    Devolve (canvas, frame): empacote o canvas; ponha filhos no frame.
    """
    import tkinter as tk
    canvas = tk.Canvas(parent, height=height, bg=BG,
                       highlightthickness=0)
    frame = tk.Frame(canvas, bg=PANEL)
    win = canvas.create_window(14, 8, window=frame, anchor="nw")

    def redraw(_e=None):
        w = max(canvas.winfo_width(), 300)
        canvas.delete("card")
        card = draw_card(canvas, 3, 3, w - 3, height - 7, radius=20)
        canvas.itemconfig(card, tags="card")
        canvas.tag_lower("card")
        canvas.itemconfigure(win, width=w - 28, height=height - 22)

    canvas.bind("<Configure>", redraw)
    redraw()
    return canvas, frame


def label(parent, text, *, size=12, bold=False, color=TEXT, **kw):
    import tkinter as tk
    return tk.Label(parent, text=text, font=font(size, bold),
                    bg=kw.pop("bg", BG), fg=color, **kw)


def panel(parent, **kw):
    import tkinter as tk
    return tk.Frame(parent, bg=PANEL, highlightthickness=1,
                    highlightbackground=BORDER, **kw)
