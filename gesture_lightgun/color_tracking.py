"""Mira por objeto colorido segurado na mão (ex.: controle da TV).

Ideia do Rafael: um objeto de cor viva na mão é mais fácil de rastrear
que o dedo — a câmera acha o maior bloco da cor escolhida (HSV) e o
centro dele vira a mira. O flick/recuo pra cima do objeto atira, igual
à mão-arma; pinça/punho continuam valendo quando a mão é lida.

Usa OpenCV quando disponível (produção); sem OpenCV cai para uma
conversão HSV em numpy + rotulação simples, o bastante para os testes
sintéticos rodarem em qualquer ambiente.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .gestures import Point

# Presets em HSV do OpenCV (H 0..179, S/V 0..255):
# nome -> (matiz central, saturação mínima, brilho mínimo)
COLOR_PRESETS: dict[str, tuple[int, int, int]] = {
    "vermelho": (0, 90, 60),
    "laranja": (15, 90, 80),
    "amarelo": (30, 80, 80),
    "verde": (60, 70, 50),
    "azul": (110, 80, 50),
    "rosa": (155, 60, 80),
}

DEFAULT_TOLERANCE = 12      # folga de matiz para cada lado (0..179)
DEFAULT_MIN_AREA = 0.0015   # fração do quadro; abaixo disso é ruído
DEFAULT_HOLD_S = 0.25       # segurar a última mira se o objeto sumir


@dataclass
class ColorBlob:
    point: Point                 # centroide normalizado 0..1
    area_px: int
    bbox: tuple[int, int, int, int]  # x, y, w, h em pixels
    contour: object = None       # contorno OpenCV (p/ preview), se houver


def hsv_ranges(color: str = "vermelho", tolerance: float = DEFAULT_TOLERANCE,
               custom_hsv: list | tuple | None = None,
               min_saturation: int | None = None,
               min_value: int | None = None,
               ) -> list[tuple[tuple[int, int, int], tuple[int, int, int]]]:
    """Faixas HSV (lower, upper) da cor, tratando a volta do vermelho.

    Com `custom_hsv` ([h, s, v] amostrado na calibração) a matiz vem da
    amostra e os mínimos de S/V derivam dela com folga, para funcionar
    com a luz real do ambiente do jogador.
    """
    tol = max(1.0, min(float(tolerance), 45.0))
    if custom_hsv is not None:
        hue = float(custom_hsv[0]) % 180
        sat = float(custom_hsv[1]) if len(custom_hsv) > 1 else 150
        val = float(custom_hsv[2]) if len(custom_hsv) > 2 else 150
        s_min = int(max(30, sat * 0.45)) if min_saturation is None \
            else int(min_saturation)
        v_min = int(max(25, val * 0.4)) if min_value is None \
            else int(min_value)
    else:
        if color not in COLOR_PRESETS:
            raise ValueError(f"cor desconhecida: {color!r} "
                             f"(opções: {', '.join(COLOR_PRESETS)})")
        hue, s_def, v_def = COLOR_PRESETS[color]
        s_min = s_def if min_saturation is None else int(min_saturation)
        v_min = v_def if min_value is None else int(min_value)
    lo, hi = hue - tol, hue + tol
    ranges = []
    if lo < 0:  # matiz dá a volta (vermelho fica no 0/179)
        ranges.append(((int(lo + 180), s_min, v_min), (179, 255, 255)))
        lo = 0
    if hi > 179:
        ranges.append(((0, s_min, v_min), (int(hi - 180), 255, 255)))
        hi = 179
    ranges.append(((int(lo), s_min, v_min), (int(hi), 255, 255)))
    return ranges


def bgr_to_hsv(frame_bgr: np.ndarray) -> np.ndarray:
    """BGR uint8 -> HSV no formato OpenCV (H 0..179, S/V 0..255)."""
    try:
        import cv2
        return cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    except ImportError:
        pass
    bgr = frame_bgr.astype(np.float32) / 255.0
    b, g, r = bgr[..., 0], bgr[..., 1], bgr[..., 2]
    mx = bgr.max(axis=2)
    mn = bgr.min(axis=2)
    diff = mx - mn
    hue = np.zeros_like(mx)
    nz = diff > 1e-6
    safe = np.where(nz, diff, 1.0)  # evita divisão por zero no fundo
    # Matiz em graus, por canal dominante.
    idx = nz & (mx == r)
    hue[idx] = (60 * ((g - b) / safe) + 360)[idx] % 360
    idx = nz & (mx == g)
    hue[idx] = (60 * ((b - r) / safe) + 120)[idx]
    idx = nz & (mx == b)
    hue[idx] = (60 * ((r - g) / safe) + 240)[idx]
    sat = np.where(mx > 1e-6, diff / np.maximum(mx, 1e-6), 0.0)
    hsv = np.stack([hue / 2.0, sat * 255.0, mx * 255.0], axis=2)
    return np.clip(hsv, 0, 255).astype(np.uint8)


def color_mask(frame_bgr: np.ndarray, color: str = "vermelho",
               tolerance: float = DEFAULT_TOLERANCE,
               custom_hsv: list | tuple | None = None,
               min_saturation: int | None = None,
               min_value: int | None = None) -> np.ndarray:
    """Máscara binária (0/255) dos pixels da cor escolhida."""
    hsv = bgr_to_hsv(frame_bgr)
    ranges = hsv_ranges(color, tolerance, custom_hsv,
                        min_saturation, min_value)
    try:
        import cv2
        mask = None
        for lower, upper in ranges:
            part = cv2.inRange(hsv, np.array(lower), np.array(upper))
            mask = part if mask is None else cv2.bitwise_or(mask, part)
        # Limpa pontinhos soltos e fecha buracos do objeto.
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        return mask
    except ImportError:
        h = hsv[..., 0].astype(np.int16)
        s = hsv[..., 1].astype(np.int16)
        v = hsv[..., 2].astype(np.int16)
        mask = np.zeros(h.shape, dtype=bool)
        for (lh, ls, lv), (uh, us, uv) in ranges:
            mask |= ((h >= lh) & (h <= uh) & (s >= ls) & (s <= us)
                     & (v >= lv) & (v <= uv))
        return (mask * 255).astype(np.uint8)


def _largest_blob_cv2(mask: np.ndarray, min_area_px: float):
    import cv2
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    # Área real de pixels da cor dentro do contorno (não a do polígono).
    filled = np.zeros_like(mask)
    cv2.drawContours(filled, [contour], -1, 255, -1)
    area = int(np.count_nonzero(mask & filled))
    if area < min_area_px:
        return None
    ys, xs = np.nonzero(mask & filled)
    h, w = mask.shape[:2]
    x, y, bw, bh = cv2.boundingRect(contour)
    return ColorBlob(point=(float(xs.mean()) / w, float(ys.mean()) / h),
                     area_px=area, bbox=(x, y, bw, bh), contour=contour)


def _largest_blob_fallback(mask: np.ndarray, min_area_px: float):
    """Maior componente conectado sem OpenCV (grade reduzida + BFS)."""
    step = 2
    small = mask[::step, ::step] > 0
    sh, sw = small.shape
    seen = np.zeros_like(small)
    best: list[tuple[int, int]] = []
    for sy in range(sh):
        for sx in range(sw):
            if not small[sy, sx] or seen[sy, sx]:
                continue
            stack, comp = [(sy, sx)], []
            seen[sy, sx] = True
            while stack:
                cy, cx = stack.pop()
                comp.append((cy, cx))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = cy + dy, cx + dx
                    if (0 <= ny < sh and 0 <= nx < sw
                            and small[ny, nx] and not seen[ny, nx]):
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            if len(comp) > len(best):
                best = comp
    area = len(best) * step * step
    if not best or area < min_area_px:
        return None
    ys = np.array([c[0] for c in best], dtype=float) * step
    xs = np.array([c[1] for c in best], dtype=float) * step
    h, w = mask.shape[:2]
    bbox = (int(xs.min()), int(ys.min()),
            int(xs.max() - xs.min()) + step, int(ys.max() - ys.min()) + step)
    return ColorBlob(point=(float(xs.mean()) / w, float(ys.mean()) / h),
                     area_px=int(area), bbox=bbox)


def find_color_blob(frame_bgr: np.ndarray, color: str = "vermelho",
                    tolerance: float = DEFAULT_TOLERANCE,
                    custom_hsv: list | tuple | None = None,
                    min_area: float = DEFAULT_MIN_AREA,
                    min_saturation: int | None = None,
                    min_value: int | None = None,
                    ) -> tuple[ColorBlob | None, np.ndarray]:
    """Maior bloco da cor no quadro + máscara (p/ preview).

    Blocos menores que `min_area` (fração do quadro) são ruído e são
    ignorados — pontinho colorido no fundo não rouba a mira.
    """
    mask = color_mask(frame_bgr, color, tolerance, custom_hsv,
                      min_saturation, min_value)
    h, w = mask.shape[:2]
    min_area_px = max(20.0, float(min_area) * w * h)
    try:
        blob = _largest_blob_cv2(mask, min_area_px)
    except ImportError:
        blob = _largest_blob_fallback(mask, min_area_px)
    return blob, mask


def sample_center_color(frame_bgr: np.ndarray,
                        frac: float = 0.18) -> list[int]:
    """Amostra a cor do objeto no centro do quadro (calibração).

    Mediana HSV da caixinha central, preferindo pixels saturados (o
    objeto) e ignorando fundo apagado quando há pixels coloridos.
    """
    h, w = frame_bgr.shape[:2]
    cw, ch = max(4, int(w * frac)), max(4, int(h * frac))
    x0, y0 = (w - cw) // 2, (h - ch) // 2
    hsv = bgr_to_hsv(frame_bgr[y0:y0 + ch, x0:x0 + cw])
    pixels = hsv.reshape(-1, 3).astype(np.float32)
    colorful = pixels[pixels[:, 1] > 60]
    sample = colorful if len(colorful) >= 20 else pixels
    # Matiz é circular (vermelho 0/179): média vetorial, não mediana.
    angles = np.deg2rad(sample[:, 0] * 2.0)
    mean_angle = np.arctan2(np.sin(angles).mean(), np.cos(angles).mean())
    hue = (np.rad2deg(mean_angle) / 2.0) % 180
    return [int(round(hue)),
            int(round(float(np.median(sample[:, 1])))),
            int(round(float(np.median(sample[:, 2]))))]


@dataclass
class ObjectRecoil:
    """🔫 Flick do objeto pra cima = tiro (mesma lógica da mão-arma)."""
    recoil_speed: float = 1.1        # telas/segundo p/ cima
    rearm_speed: float = 0.35        # abaixo disso voltou à mira
    cooldown_s: float = 0.18
    _prev_y: float | None = None
    _prev_t: float | None = None
    _armed: bool = True
    _last_shot: float = -1e9

    def reset(self) -> None:
        self._prev_y = self._prev_t = None
        self._armed = True

    def update(self, point: Point | None, t: float) -> bool:
        """True no quadro em que o flick dispara o tiro (uma vez só)."""
        if point is None:
            self.reset()
            return False
        fired = False
        if self._prev_y is not None and self._prev_t is not None:
            dt = t - self._prev_t
            if dt > 0:
                vy = (point[1] - self._prev_y) / dt  # y menor = subindo
                if vy > -self.rearm_speed:
                    self._armed = True
                if (vy < -self.recoil_speed and self._armed
                        and t - self._last_shot >= self.cooldown_s):
                    fired = True
                    self._armed = False
                    self._last_shot = t
        self._prev_y, self._prev_t = point[1], t
        return fired


@dataclass
class ColorAimTracker:
    """Objeto colorido -> ponto de mira, segurando a última posição.

    Se o objeto some por um instante (mão virou, luz piscou), a mira
    fica onde estava por `hold_s` em vez de pular/sumir; depois disso
    devolve None e quem chama decide (avisar, parar de mover).
    """
    color: str = "vermelho"
    tolerance: float = DEFAULT_TOLERANCE
    custom_hsv: list | tuple | None = None
    min_area: float = DEFAULT_MIN_AREA
    min_saturation: int | None = None
    min_value: int | None = None
    hold_s: float = DEFAULT_HOLD_S
    _last_point: Point | None = None
    _last_seen_t: float = -1e9
    last_blob: ColorBlob | None = field(default=None, repr=False)
    last_mask: np.ndarray | None = field(default=None, repr=False)

    def reset(self) -> None:
        self._last_point = None
        self._last_seen_t = -1e9
        self.last_blob = None

    def update(self, frame_bgr: np.ndarray, t: float,
               ) -> tuple[Point | None, bool]:
        """(ponto de mira ou None, True se é posição segurada)."""
        blob, mask = find_color_blob(
            frame_bgr, self.color, self.tolerance, self.custom_hsv,
            self.min_area, self.min_saturation, self.min_value)
        self.last_blob, self.last_mask = blob, mask
        if blob is not None:
            self._last_point = blob.point
            self._last_seen_t = t
            return blob.point, False
        if (self._last_point is not None
                and t - self._last_seen_t <= self.hold_s):
            return self._last_point, True
        self._last_point = None
        return None, False
