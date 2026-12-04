"""Цвет: OKLab (Б. Оттоссон, 2020) и светлота L серой шкалы sRGB 0–255 — `oklab`, `из_oklab`, `светлота`, `цвет`,
`лцх`, `шестн`, `разность_цветов` (Рф-2.1: из `глаз.py`; там эти имена остаются импортом)."""
import numpy as np


# OKLab (Б. Оттоссон, 2020): линейный sRGB -> LMS -> корень кубический -> Lab
_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])


_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])


_M1i, _M2i = np.linalg.inv(_M1), np.linalg.inv(_M2)


def _lin(c):
    c = np.asarray(c, np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srgb(l):
    l = np.clip(np.asarray(l, np.float64), 0.0, 1.0)
    return 255.0 * np.where(l <= 0.0031308, 12.92 * l, 1.055 * l ** (1 / 2.4) - 0.055)


def oklab(rgb):
    """sRGB 0–255 (…, 3) -> OKLab (…, 3): L 0–1, a, b."""
    return np.cbrt(_lin(rgb) @ _M1.T) @ _M2.T


def из_oklab(lab):
    """OKLab (…, 3) -> sRGB 0–255 (…, 3), float, обрезано в 0–255."""
    return _srgb((np.asarray(lab, np.float64) @ _M2i.T) ** 3 @ _M1i.T)


def _L(lab_L):
    """L OKLab (0–1) -> L серой шкалы 0–255."""
    return _srgb(np.asarray(lab_L, np.float64) ** 3)


def _из_L(L):
    """L серой шкалы 0–255 -> L OKLab 0–1."""
    return np.cbrt(_lin(L))


def светлота(rgb):
    """L серой шкалы: светлота OKLab цвета sRGB 0–255 (…, 3), выраженная серым sRGB 0–255 (серый (v, v, v) — L = v)."""
    return _L(oklab(rgb)[..., 0])


def цвет(L, C, h):
    """Цвет из L серой шкалы 0–255, хромы C OKLab и тона h (градусы, 0 — к красному, 90 — к жёлтому) -> sRGB.
    Числа — кортеж (r, g, b) целых 0–255 (годится в `мазок`); массивы — float (…, 3). `цвет(246, 0.034, 72)` —
    (255, 243, 222), #fff3de. Вне охвата sRGB — обрезано в 0–255. Обратно — `лцх`."""
    скаляр = all(np.ndim(v) == 0 for v in (L, C, h))
    L, C, h = (np.asarray(v, np.float64) for v in (L, C, h))
    lab = np.stack(np.broadcast_arrays(_из_L(L), C * np.cos(np.radians(h)), C * np.sin(np.radians(h))), -1)
    rgb = из_oklab(lab)
    return tuple(int(v) for v in np.round(rgb)) if скаляр else rgb


def лцх(rgb):
    """sRGB 0–255 -> (L, C, h): L серой шкалы 0–255, хрома OKLab, тон в градусах 0–360. Обратное к `цвет`.
    Для массива (…, 3) — три массива."""
    lab = oklab(rgb)
    L, C = светлота(rgb), np.hypot(lab[..., 1], lab[..., 2])
    h = np.where(C < 1e-6, 0.0, np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360.0)
    if np.ndim(L) == 0:
        return round(float(L), 2), round(float(C), 4), round(float(h), 1)
    return L, C, h


def шестн(rgb):
    """sRGB 0–255 -> '#rrggbb'."""
    return '#%02x%02x%02x' % tuple(int(v) for v in np.clip(np.round(np.asarray(rgb, np.float64)), 0, 255))


def разность_цветов(a, b):
    """Разность двух цветов sRGB 0–255 (или массивов): dL = L(a) − L(b) в серой шкале; da, db — в плоскости a, b
    OKLab; dab — длина (da, db). Числа — словарь {'dL', 'da', 'db', 'dab'}."""
    la, lb = oklab(a), oklab(b)
    dL = светлота(a) - светлота(b)
    da, db = la[..., 1] - lb[..., 1], la[..., 2] - lb[..., 2]
    if np.ndim(dL) == 0:
        return {'dL': round(float(dL), 2), 'da': round(float(da), 4), 'db': round(float(db), 4),
                'dab': round(float(np.hypot(da, db)), 4)}
    return {'dL': dL, 'da': da, 'db': db, 'dab': np.hypot(da, db)}
