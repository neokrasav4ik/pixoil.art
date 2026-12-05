"""Пл-1: подложка — чужая картинка нижним сухим слоем холста (`Холст(…, подложка='картинка.png', вписать=)`).

Картинка, которую дал человек, читается (`прочесть`: Pillow только открывает файл), вписывается в холст своим счётом
в линейном свете (`вписать`: уменьшение — средним по площади пикселя с долями, увеличение — билинейно; numpy, без
BLAS — одни и те же числа на любом числе ядер и в любом процессе) и ложится слоем 'подложка' (`положить`): цвет —
линейный, как у грунта и красок; покрытие — 1 (у прозрачной картинки — её альфа); толщина, влажность и схват — 0
(высохшая своя краска). Журнал — поле заголовка "underlay" (путь — `в_журнал`); повтор находит файл (`найти`). Исключение из
«пиксели только из мазков» — только этот слой; поверх него — мазки модели."""
import hashlib
import os

import numpy as np

from .краска import в_линейный

ИМЯ = 'подложка'                       # имя слоя подложки: первый снизу в `х.слои`
ВПИСАТЬ = ('целиком', 'заполнить')     # 'целиком' — вся картинка, стороны те же, по центру, поля — грунт; 'заполнить' — по меньшей стороне холста, лишнее срезано поровну
НЕ_ДЛЯ_МАЗКОВ = 'подложка — не для мазков: мазки — в свой слой поверх'


def хеш(путь):
    """sha256 файла (hex)."""
    h = hashlib.sha256()
    with open(путь, 'rb') as f:
        for кусок in iter(lambda: f.read(1 << 20), b''):
            h.update(кусок)
    return h.hexdigest()


def прочесть(путь):
    """Картинка файла -> (sRGB float64 (h, w, 3) 0..255, альфа float64 (h, w) 0..1 или None). Pillow только читает:
    поворот по EXIF, `convert('RGBA')`; 16-битный серый — делением на 257 (convert обрезал бы его в 0 и 255)."""
    from PIL import Image, ImageOps, UnidentifiedImageError
    путь = os.fspath(путь)
    if not os.path.isfile(путь):
        raise ValueError(f'подложка: файла нет — {путь}')
    try:
        with Image.open(путь) as im:
            im.load()
            im = ImageOps.exif_transpose(im)
            if im.mode in ('I;16', 'I;16L', 'I;16B', 'I;16N', 'I'):
                серый = np.clip(np.asarray(im, dtype=np.float64) / 257.0, 0.0, 255.0)
                return np.repeat(серый[..., None], 3, axis=2), None
            есть_альфа = im.mode in ('RGBA', 'LA', 'PA') or (im.mode == 'P' and 'transparency' in im.info) \
                or (im.mode in ('RGB', 'L') and 'transparency' in im.info)
            a = np.asarray(im.convert('RGBA'), dtype=np.float64)
    except (UnidentifiedImageError, OSError, SyntaxError) as e:
        raise ValueError(f'подложка: {путь} — не картинка ({type(e).__name__}: {e})') from None
    if a.ndim != 3 or a.shape[0] < 1 or a.shape[1] < 1:
        raise ValueError(f'подложка: {путь} — пустая картинка')
    альфа = a[..., 3] / 255.0 if есть_альфа else None
    if альфа is not None and (альфа >= 1.0).all():
        альфа = None
    return a[..., :3], альфа


def _веса(n_in, n_out):
    """Пересчёт одной оси n_in -> n_out: (индексы (n_out, K), веса (n_out, K)), сумма весов строки — 1. Уменьшение —
    средним по площади: выходной пиксель j накрывает [j·r, (j+1)·r) входных (r = n_in / n_out), вес — доля накрытой
    длины; увеличение (и тот же размер) — билинейно по центрам пикселей, у края — крайним пикселем."""
    j = np.arange(n_out, dtype=np.float64)
    if n_out < n_in:
        r = n_in / n_out
        a, b = j * r, (j + 1) * r
        i0 = np.floor(a).astype(np.int64)
        K = int(np.ceil(r)) + 1
        idx = i0[:, None] + np.arange(K)[None, :]
        лев = np.maximum(idx, a[:, None])
        прав = np.minimum(idx + 1, b[:, None])
        w = np.clip(прав - лев, 0.0, None)
        idx = np.minimum(idx, n_in - 1)
        w = w / w.sum(axis=1, keepdims=True)
        return idx, w
    src = np.clip((j + 0.5) * (n_in / n_out) - 0.5, 0.0, n_in - 1)
    i0 = np.floor(src).astype(np.int64)
    f = src - i0
    i1 = np.minimum(i0 + 1, n_in - 1)
    return np.stack([i0, i1], 1), np.stack([1.0 - f, f], 1)


def _по_оси(a, n_out, ось):
    """Пересчёт массива по оси 0 или 1 (`_веса`): сумма по весам поэлементно, float64 — без BLAS, порядок сложения один."""
    idx, w = _веса(a.shape[ось], n_out)
    out = None
    for k in range(idx.shape[1]):
        if ось == 0:
            ч = a[idx[:, k]] * w[:, k].reshape((-1,) + (1,) * (a.ndim - 1))
        else:
            ч = a[:, idx[:, k]] * w[:, k].reshape((1, -1) + (1,) * (a.ndim - 2))
        out = ч if out is None else out + ч
    return out


def пересчитать(a, ширина, высота):
    """Массив (h, w[, c]) -> (высота, ширина[, c]) (`_веса`): сначала по высоте, затем по ширине; float64."""
    a = np.asarray(a, np.float64)
    if a.shape[0] != высота:
        a = _по_оси(a, высота, 0)
    if a.shape[1] != ширина:
        a = _по_оси(a, ширина, 1)
    return a


def место(w, h, ширина, высота, как='целиком'):
    """Где картинка w×h ляжет на холсте ширина×высота: (размер пересчёта (ow, oh), рамка на холсте (x0, y0, x1, y1),
    срез пересчитанной картинки (sx, sy))."""
    if как not in ВПИСАТЬ:
        raise ValueError(f'подложка: вписать — {" или ".join(repr(в) for в in ВПИСАТЬ)}, дано {как!r}')
    if как == 'целиком':
        s = min(ширина / w, высота / h)
        ow, oh = min(ширина, max(1, int(round(w * s)))), min(высота, max(1, int(round(h * s))))
        x0, y0 = (ширина - ow) // 2, (высота - oh) // 2
        return (ow, oh), (x0, y0, x0 + ow, y0 + oh), (0, 0)
    s = max(ширина / w, высота / h)
    ow, oh = max(ширина, int(round(w * s))), max(высота, int(round(h * s)))
    return (ow, oh), (0, 0, ширина, высота), ((ow - ширина) // 2, (oh - высота) // 2)


def вписать(srgb, альфа, ширина, высота, как='целиком'):
    """Картинка (`прочесть`) -> поля слоя холста ширина×высота: (цвет линейный float32 (В, Ш, 3), покрытие float32
    (В, Ш), рамка (x0, y0, x1, y1)). Счёт — в линейном свете; у прозрачной картинки цвет пересчитывается умноженным на
    альфу (край без ореола) и делится обратно; вне рамки — покрытие 0, цвет 0 (там грунт)."""
    h, w = srgb.shape[:2]
    (ow, oh), рамка, (sx, sy) = место(w, h, ширина, высота, как)
    лин = в_линейный(srgb)
    if альфа is not None:
        лин = лин * альфа[..., None]
    лин = пересчитать(лин, ow, oh)[sy:sy + рамка[3] - рамка[1], sx:sx + рамка[2] - рамка[0]]
    цвет = np.zeros((высота, ширина, 3), np.float32)
    покрытие = np.zeros((высота, ширина), np.float32)
    x0, y0, x1, y1 = рамка
    if альфа is None:
        цвет[y0:y1, x0:x1] = лин
        покрытие[y0:y1, x0:x1] = 1.0
    else:
        a = пересчитать(альфа, ow, oh)[sy:sy + y1 - y0, sx:sx + x1 - x0]
        есть = a > 0
        ц = np.zeros_like(лин)
        ц[есть] = лин[есть] / a[есть][:, None]
        цвет[y0:y1, x0:x1] = np.clip(ц, 0.0, 1.0)
        покрытие[y0:y1, x0:x1] = np.clip(a, 0.0, 1.0)
    return цвет, покрытие, рамка


def положить(х, путь, как='целиком'):
    """Слой 'подложка' на чистом холсте `х` (первым снизу) и `х.подложка` — словарь: 'файл' (полный путь), 'sha256',
    'размер' (w, h картинки), 'вписать', 'рамка' (x0, y0, x1, y1 на холсте). Зовёт `Холст.__init__` до заголовка журнала."""
    if х._слои:
        raise ValueError('подложка: кладётся на чистый холст — первым слоем')
    if как not in ВПИСАТЬ:
        raise ValueError(f'подложка: вписать — {" или ".join(repr(в) for в in ВПИСАТЬ)}, дано {как!r}')
    путь = os.path.abspath(os.fspath(путь))
    srgb, альфа = прочесть(путь)
    цвет, покрытие, рамка = вписать(srgb, альфа, х.ширина, х.высота, как)
    с = х._слой(ИМЯ)
    с.цвет[:] = цвет
    с.покрытие[:] = покрытие          # толщина, влажность, схват — 0: высохшая плёнка без рельефа
    х.подложка = {'файл': путь, 'sha256': хеш(путь), 'размер': (int(srgb.shape[1]), int(srgb.shape[0])), 'вписать': как,
                  'рамка': tuple(int(v) for v in рамка)}


def в_журнал(файл, путь_журнала):
    """Путь картинки для поля "file" заголовка журнала ("underlay", `журнал.Журнал`): от папки журнала, если файл в ней
    или глубже, иначе полный."""
    папка = os.path.dirname(os.path.abspath(os.fspath(путь_журнала)))
    от = os.path.relpath(файл, папка)
    if not (от == os.pardir or от.startswith(os.pardir + os.sep) or os.path.isabs(от)):
        файл = от.replace(os.sep, '/')
    return файл


def из_меты(д):
    """`х.подложка` из меты `.npz` (`сохранить`): кортежи на месте списков."""
    if д is None:
        return None
    return {'файл': д['файл'], 'sha256': д['sha256'], 'размер': tuple(д['размер']), 'вписать': д['вписать'],
            'рамка': tuple(д['рамка'])}


def найти(поле, ключ=None, журнал=None):
    """Файл подложки для повтора по полю заголовка "underlay": сначала `ключ` (`--underlay`, `повторить(…, подложка=)`),
    затем путь заголовка (относительный — от папки журнала `журнал`; её нет — от текущей), затем то же имя рядом с
    журналом. Первый найденный файл сверяется по sha256. Ответ — путь. Нет файла — ValueError с перечнем мест; хеш
    другой — ValueError с обоими хешами."""
    if not isinstance(поле, dict) or not isinstance(поле.get('file'), str) or not isinstance(поле.get('sha256'), str):
        raise ValueError('журнал, строка 1: "underlay" — {"file": путь, "sha256": хеш, "size": [w, h], "fit": …}')
    папка = None if журнал is None else os.path.dirname(os.path.abspath(os.fspath(журнал)))
    файл = поле['file']
    места = [] if ключ is None else [os.fspath(ключ)]
    места.append(файл if os.path.isabs(файл) or папка is None else os.path.join(папка, файл))
    if папка is not None:
        места.append(os.path.join(папка, os.path.basename(файл)))
    for м in места:
        if os.path.isfile(м):
            h = хеш(м)
            if h != поле['sha256']:
                raise ValueError(f'подложка {м}: sha256 {h}, а в журнале {поле["sha256"]} — картинка не та, что под листом')
            return м
    раз = list(dict.fromkeys(места))
    raise ValueError(f'подложка {файл!r}: файла нет — искал: {", ".join(раз)}; дать путь — `--underlay ФАЙЛ` '
                     '(в Python `повторить(…, подложка=)`)')
