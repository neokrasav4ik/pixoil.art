# «Умный художник», шаг 2. Вход и выход сетей анализатора — один код для стенда (onnxruntime) и сайта (onnxruntime-web).
# Сами сети считает исполнитель; здесь только подготовка входа на PIL и разбор ответа. Вход готовится ТОЛЬКО здесь:
# уменьшение картинки холстом браузера меняет метки сети сцены на 2,5–6 % (смена 21, brauzer_sverka/ВЫВОД.md).
import numpy as np
from PIL import Image

# имя → (файл весов, порядок осей входа)
СЕТИ = {'глубина': ('da2s_h.onnx', 'nchw'), 'человек': ('selfie_h.onnx', 'nhwc'), 'сцена': ('ade_mnv2.onnx', 'nhwc'), 'предмет': ('u2netp_h.onnx', 'nchw')}
ПОРЯДОК = ('глубина', 'человек', 'сцена', 'предмет')
_ср, _ст = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)


def вход(im, имя):
    """im — PIL RGB любого размера (после EXIF). Возвращает float32 с осью пачки: то, что подаётся сети."""
    W, H = im.size
    if имя == 'глубина':        # Depth Anything V2 Small: 518×518, фото сжато в квадрат
        return np.ascontiguousarray(((np.asarray(im.resize((518, 518), Image.BICUBIC), np.float32) / 255 - _ср) / _ст).transpose(2, 0, 1)[None])
    if имя == 'человек':        # MediaPipe selfie multiclass: 256×256
        return np.ascontiguousarray((np.asarray(im.resize((256, 256), Image.BILINEAR), np.float32) / 255)[None])
    if имя == 'сцена':          # DeepLabV3-MobileNetV2 ADE20K: 513 по длинной стороне, поля нулями
        k = 513 / max(W, H); a = np.asarray(im.resize((round(W * k), round(H * k)), Image.LANCZOS), np.float32)
        p = np.zeros((513, 513, 3), np.float32); p[:a.shape[0], :a.shape[1]] = a / 127.5 - 1
        return p[None]
    if имя == 'предмет':        # U2-Net-p: 320×320
        return np.ascontiguousarray(((np.asarray(im.resize((320, 320), Image.BICUBIC), np.float32) / 255 - _ср) / _ст).transpose(2, 0, 1)[None])
    raise KeyError(имя)


def выход(имя, y, размер_фото):
    """y — первый выход сети (с осью пачки), размер_фото — (W, H). Возвращает «сырьё» в том виде, в каком его ждёт карта.собрать."""
    y = np.asarray(y); W, H = размер_фото
    if имя == 'глубина': return y[0].astype(np.float32)                     # «близость» 518×518 (больше — ближе)
    if имя == 'человек': return y[0].astype(np.float16)                     # 256×256×6 логитов: фон, волосы, кожа тела, кожа лица, одежда, вещи
    if имя == 'сцена':                                                      # оценки 151 класса на сетке 129×129 → вероятности без полей
        k = 513 / max(W, H); hh, ww = int(np.ceil(round(H * k) / 4)), int(np.ceil(round(W * k) / 4))
        y = y[0][:hh, :ww].astype(np.float32); e = np.exp(y - y.max(-1, keepdims=True)); return (e / e.sum(-1, keepdims=True)).astype(np.float16)
    if имя == 'предмет': return y[0, 0].astype(np.float32)                  # 320×320, «заметный предмет» 0..1
    raise KeyError(имя)


def лица(im):
    """YuNet на numpy (py/раскладка/лица.py, уже есть на сайте): рамки и 5 точек в долях сторон фото, N×15."""
    import лица as _л
    W, H = im.size; k = 1280 / max(W, H); a = np.asarray(im.resize((round(W * k), round(H * k)), Image.BILINEAR))
    л = _л.найти_лица(a)
    return np.array([[*(np.array(q['рамка']) / [a.shape[1], a.shape[0], a.shape[1], a.shape[0]]), q['вес'], *(np.asarray(q['точки']) / [a.shape[1], a.shape[0]]).ravel()] for q in л], np.float32).reshape(-1, 15)
