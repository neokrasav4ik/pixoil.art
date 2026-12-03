# Поиск лиц маленькой сетью YuNet (232 КБ, лицензия MIT, opencv_zoo): рамка лица + 5 точек (глаза, нос, углы рта).
# Сеть гоняется на чистом numpy (лица_numpy.py), веса — сети/yunet.npz (получены из onnx скриптом сети/в_npz.py).
import numpy as np, os
from PIL import Image
ТУТ = os.path.dirname(os.path.abspath(__file__))
_сеть = None

def _прогон(x):
    global _сеть
    if _сеть is None:
        import лица_numpy                       # чистый numpy: тот же код работает в браузере (Pyodide)
        _сеть = лица_numpy.Сеть(os.path.join(ТУТ, 'сети', 'yunet.npz'))
    return _сеть(x)

_кэш = {}
def найти_лица(rgb, порог=0.6):
    ключ = (rgb.shape, float(np.asarray(rgb)[::37, ::41].sum()), порог)      # смена 6: одна картинка — один прогон сети
    if ключ not in _кэш: _кэш.clear(); _кэш[ключ] = _найти(rgb, порог)
    return [dict(a) for a in _кэш[ключ]]

def _найти(rgb, порог=0.6):
    """rgb — массив H×W×3 (0..255). Возвращает список лиц: dict(рамка=(x, y, w, h), точки=5×2, вес) в пикселях rgb.
    Точки: правый глаз человека (левый на картинке), левый глаз, нос, правый угол рта, левый угол рта."""
    h, w = rgb.shape[:2]; m = 640; к = m / max(h, w)
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((max(1, round(w * к)), max(1, round(h * к))), Image.BILINEAR)
    x = np.zeros((m, m, 3), np.float32); x[:im.size[1], :im.size[0]] = np.asarray(im, np.float32)[..., ::-1]
    вых = _прогон(x.transpose(2, 0, 1)[None])
    лица = []
    for s in (8, 16, 32):
        n = m // s
        оц = np.sqrt(np.clip(вых[f'cls_{s}'][0, :, 0], 0, 1) * np.clip(вых[f'obj_{s}'][0, :, 0], 0, 1))
        for i in np.nonzero(оц > порог)[0]:
            r, c = divmod(int(i), n); b = вых[f'bbox_{s}'][0, i]; k = вых[f'kps_{s}'][0, i]
            cx, cy = (c + b[0]) * s, (r + b[1]) * s; bw, bh = np.exp(b[2]) * s, np.exp(b[3]) * s
            т = np.stack([(k[0::2] + c) * s, (k[1::2] + r) * s], 1) / к
            лица.append(dict(рамка=((cx - bw / 2) / к, (cy - bh / 2) / к, bw / к, bh / к), точки=т, вес=float(оц[i])))
    # подавление повторов
    лица.sort(key=lambda л: -л['вес']); итог = []
    for л in лица:
        x0, y0, bw, bh = л['рамка']; ок = True
        for д in итог:
            a0, b0, aw, ah = д['рамка']
            ix = max(0, min(x0 + bw, a0 + aw) - max(x0, a0)); iy = max(0, min(y0 + bh, b0 + ah) - max(y0, b0))
            if ix * iy > 0.3 * min(bw * bh, aw * ah): ок = False; break
        if ок: итог.append(л)
    return итог

if __name__ == '__main__':
    import sys
    from PIL import ImageDraw
    for п in sys.argv[1:]:
        im = Image.open(п).convert('RGB'); л = найти_лица(np.asarray(im, float)); d = ImageDraw.Draw(im)
        print(п, [(round(a['вес'], 2), [round(v) for v in a['рамка']]) for a in л])
        for a in л:
            x, y, w, h = a['рамка']; d.rectangle((x, y, x + w, y + h), outline=(0, 255, 0), width=2)
            for q in a['точки']: d.ellipse((q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3), fill=(255, 255, 0))
        im.save('/tmp/claude-0/-home-user/4ccef567-89c6-5105-a02a-6c9836ea0c95/scratchpad/лицо_' + os.path.basename(п) + '.png')
