# «Умный художник»: мелкие общие помощники планировщика (свет в линейный и обратно, круг и штамп следа хода).
# Перенесены из умный_план.py копией (смена 28, шаг «Устройство»).
import numpy as np

ПОЛЕ_ШАГ = 4          # px холста на точку поля направлений (поле гладкое, мельче незачем; это не сетка письма)


def в_лин(rgb8):
    c = np.asarray(rgb8, np.float32) / 255.0; return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def из_лин8(lin):
    c = np.clip(lin, 0, 1); return (np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8)


_круги = {}
def круг(r):
    """маска круга радиуса r px (bool, (2r+1)²)."""
    r = int(r); м = _круги.get(r)
    if м is None:
        y, x = np.ogrid[-r:r + 1, -r:r + 1]; м = _круги[r] = (x * x + y * y) <= (r + 0.5) ** 2
    return м


def штамп(маска, точки, r, значение=True, считать=None):
    """поставить круги радиуса r в `точки` (x, y) на булеву маску. считать — другая булева маска того же размера:
    вернуть (сколько её истинных точек легло под след, сколько всего точек следа)."""
    H, W = маска.shape; r = int(max(0, r)); К = круг(r); под = всего = 0
    if считать is not None:                          # счёт без двойного учёта: по рамке следа
        P = np.asarray(точки, float); x0 = max(0, int(P[:, 0].min()) - r); x1 = min(W, int(P[:, 0].max()) + r + 1); y0 = max(0, int(P[:, 1].min()) - r); y1 = min(H, int(P[:, 1].max()) + r + 1)
        if x1 <= x0 or y1 <= y0: return 0, 0
        след = np.zeros((y1 - y0, x1 - x0), bool)
        for x, y in точки:
            cx, cy = int(x) - x0, int(y) - y0; a0, a1, b0, b1 = max(0, cy - r), min(y1 - y0, cy + r + 1), max(0, cx - r), min(x1 - x0, cx + r + 1)
            if a1 > a0 and b1 > b0: след[a0:a1, b0:b1] |= К[a0 - cy + r:a1 - cy + r, b0 - cx + r:b1 - cx + r]
        return int((след & считать[y0:y1, x0:x1]).sum()), int(след.sum())
    for x, y in точки:
        cx, cy = int(x), int(y); a0, a1, b0, b1 = max(0, cy - r), min(H, cy + r + 1), max(0, cx - r), min(W, cx + r + 1)
        if a1 > a0 and b1 > b0:
            к = К[a0 - cy + r:a1 - cy + r, b0 - cx + r:b1 - cx + r]
            if значение: маска[a0:a1, b0:b1] |= к
            else: маска[a0:a1, b0:b1] &= ~к
    return под, всего
