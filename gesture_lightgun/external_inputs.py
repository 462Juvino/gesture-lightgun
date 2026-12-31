"""Leitura leve de joystick e botões do mouse (sem biblioteca nova).

- Windows: XInput via ctypes (controle Xbox e compatíveis) +
  GetAsyncKeyState p/ botões do mouse.
- Linux/Batocera: evdev (já é dependência) p/ joystick e mouse.
Sem controle/sem permissão: retorna vazio, nunca trava o programa.
O clique físico do mouse passa direto pro jogo; aqui só lemos o
estado p/ traduzir start/coin e mapear botão na tela inicial.
"""
from __future__ import annotations

import sys

XINPUT_BUTTONS = {
    0x0001: "DPAD_CIMA", 0x0002: "DPAD_BAIXO", 0x0004: "DPAD_ESQ",
    0x0008: "DPAD_DIR", 0x0010: "START", 0x0020: "BACK",
    0x0040: "L3", 0x0080: "R3", 0x0100: "LB", 0x0200: "RB",
    0x1000: "A", 0x2000: "B", 0x4000: "X", 0x8000: "Y",
}


class ExternalInputs:
    def __init__(self):
        self.gamepad_name: str | None = None
        self._xinput = None
        self._evdev_pads: list = []
        self._evdev_mice: list = []
        if sys.platform.startswith("win"):
            self._init_windows()
        elif sys.platform.startswith("linux"):
            self._init_linux()

    # ---------- Windows ----------
    def _init_windows(self) -> None:
        import ctypes

        class _Gamepad(ctypes.Structure):
            _fields_ = [("buttons", ctypes.c_ushort),
                        ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                        ("lx", ctypes.c_short), ("ly", ctypes.c_short),
                        ("rx", ctypes.c_short), ("ry", ctypes.c_short)]

        class _State(ctypes.Structure):
            _fields_ = [("packet", ctypes.c_ulong),
                        ("gamepad", _Gamepad)]

        self._state_cls = _State
        for dll in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
            try:
                self._xinput = ctypes.windll.LoadLibrary(dll)
                break
            except OSError:
                continue
        if self._xinput and self._poll_xinput():
            self.gamepad_name = "Controle (XInput)"

    def _poll_xinput(self) -> set[str] | None:
        if not self._xinput:
            return None
        pressed: set[str] = set()
        found = False
        for idx in range(4):
            state = self._state_cls()
            if self._xinput.XInputGetState(idx, byref(state)) == 0:
                found = True
                mask = state.gamepad.buttons
                pressed |= {name for bit, name in XINPUT_BUTTONS.items()
                            if mask & bit}
                if state.gamepad.lt > 200:
                    pressed.add("LT")
                if state.gamepad.rt > 200:
                    pressed.add("RT")
        return pressed if found else None

    def _mouse_windows(self) -> set[str]:
        import ctypes
        get = ctypes.windll.user32.GetAsyncKeyState
        out = set()
        for vk, name in ((0x01, "left"), (0x02, "right"),
                         (0x04, "middle")):
            if get(vk) & 0x8000:
                out.add(name)
        return out

    # ---------- Linux ----------
    def _init_linux(self) -> None:
        try:
            import evdev
        except ImportError:
            return
        for path in evdev.list_devices():
            try:
                dev = evdev.InputDevice(path)
                caps = dev.capabilities()
                keys = set(caps.get(evdev.ecodes.EV_KEY, []))
                if evdev.ecodes.BTN_SOUTH in keys or \
                        evdev.ecodes.BTN_TRIGGER in keys:
                    self._evdev_pads.append(dev)
                    self.gamepad_name = dev.name
                elif evdev.ecodes.BTN_LEFT in keys:
                    self._evdev_mice.append(dev)
            except (OSError, PermissionError):
                continue

    def _poll_evdev(self, devices, wanted: dict) -> set[str]:
        pressed: set[str] = set()
        for dev in devices:
            try:
                active = set(dev.active_keys())
            except OSError:
                continue
            for code, name in wanted.items():
                if code in active:
                    pressed.add(name)
        return pressed

    # ---------- API ----------
    def gamepad_pressed(self) -> set[str]:
        if sys.platform.startswith("win"):
            pressed = self._poll_xinput()
            if pressed is not None:
                self.gamepad_name = self.gamepad_name or \
                    "Controle (XInput)"
                return pressed
            return set()
        try:
            import evdev
            ec = evdev.ecodes
            wanted = {ec.BTN_SOUTH: "A", ec.BTN_EAST: "B",
                      ec.BTN_NORTH: "X", ec.BTN_WEST: "Y",
                      ec.BTN_TL: "LB", ec.BTN_TR: "RB",
                      ec.BTN_TL2: "LT", ec.BTN_TR2: "RT",
                      ec.BTN_START: "START", ec.BTN_SELECT: "BACK",
                      ec.BTN_TRIGGER: "GATILHO", ec.BTN_THUMB: "POLEGAR"}
            return self._poll_evdev(self._evdev_pads, wanted)
        except ImportError:
            return set()

    def mouse_pressed(self) -> set[str]:
        if sys.platform.startswith("win"):
            return self._mouse_windows()
        try:
            import evdev
            ec = evdev.ecodes
            return self._poll_evdev(
                self._evdev_mice,
                {ec.BTN_LEFT: "left", ec.BTN_RIGHT: "right",
                 ec.BTN_MIDDLE: "middle"})
        except ImportError:
            return set()


def byref(obj):
    import ctypes
    return ctypes.byref(obj)
