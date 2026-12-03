# pixoil.art — конвейер сайта: картинка → раскладка (сетка с многоцветными клетками) → письмо мазками aibrush.
# Работает в Pyodide (один поток) и в обычном Python. Код раскладывателя, письма и движка не правится:
# здесь только склейка и показ письма по ходу.
import os, sys, io, json, time, shutil

ТУТ = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault('KIST_CORES', '1')
os.environ.setdefault('AIBRUSH', next((п for п in (os.path.join(ТУТ, 'aibrush', 'движок'), os.path.join(ТУТ, '..', 'aibrush', 'движок')) if os.path.isdir(п)), ''))
for п in (os.path.join(ТУТ, 'раскладка'), os.path.join(ТУТ, 'письмо'), os.environ['AIBRUSH']):
    if п not in sys.path: sys.path.insert(0, п)

import numpy as np
from PIL import Image

РАБ = os.environ.get('PIXOIL_WORK', '/tmp/pixoil')
_р = None            # последняя раскладка
_вход = None         # путь к картинке


def _png(rgb, макс=None):
    im = Image.fromarray(np.ascontiguousarray(np.clip(rgb, 0, 255).astype(np.uint8)))
    if макс and max(im.size) > макс:
        k = макс / max(im.size); im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.BILINEAR)
    б = io.BytesIO(); im.save(б, 'PNG', compress_level=1); return б.getvalue()


def импорт():
    t = time.time()
    import раскладка, письмо4, кисть  # noqa: F401
    return round(time.time() - t, 2)


def разложить(путь, N='авто'):
    """N — число клеток по длинной стороне или 'авто'. Ответ: сведения + PNG схемы клеток (для мгновенного показа)."""
    global _р, _вход
    import раскладка
    t = time.time()
    _вход = путь
    р = раскладка.разложить(путь, N if N == 'авто' else int(N))
    _р = р
    кл = max(2, int(round(640 / max(р['H'], р['W']))))
    схема = раскладка.картинка_загрузок(р, кл, палитрой=True)
    return dict(N=int(max(р['H'], р['W'])), N_совет=int(р['N_совет']), H=int(р['H']), W=int(р['W']),
                красок=len(р['палитра']), сек=round(time.time() - t, 2)), _png(схема)


def писать(t, сид=1, кадр=None, каждые=10, кадр_px=900, сторона=1280, не_чаще=1.0):
    """Пишет последнюю раскладку письмом смены «Художник 4» (письмо4.написать).
    кадр(png_bytes, мазок, всего_примерно) зовётся по ходу раз в `каждые` мазков. Ответ: (сведения, PNG итога)."""
    import раскладка, письмо4, contextlib
    if _р is None: raise RuntimeError('сначала разложить')
    кат = os.path.join(РАБ, 'сетка')
    shutil.rmtree(кат, ignore_errors=True)
    раскладка.сохранить(_р, кат)

    было = [0.0]
    def кадр_(номер, всего, взять):
        if кадр is None or time.time() - было[0] < не_чаще: return
        rgb = взять(); k = max(1, int(np.ceil(max(rgb.shape[:2]) / кадр_px)))
        кадр(_png(rgb[::k, ::k]), int(номер), int(всего))
        было[0] = time.time()          # отсчёт после показа: дорогой кадр не съедает письмо

    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):     # движок печатает «подсказки» — на сайте не нужны
        картинка, итог = письмо4.написать(кат, t=float(t), сид=int(сид), кадр=кадр_ if кадр else None, каждые=int(каждые), сторона=int(сторона))
    png = _png(картинка)
    итог = {k: v for k, v in итог.items() if k != 'приёмы'}
    итог['всего_с'] = round(time.time() - t0, 1)
    return json.loads(json.dumps(итог, ensure_ascii=False, default=str)), png


if __name__ == '__main__':
    # проверка в обычном Python: python3 конвейер.py картинка.png t [N] [сид]
    print('импорт', импорт())
    инфо, схема = разложить(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else 'авто'); print(инфо)
    os.makedirs('проверка', exist_ok=True); open('проверка/схема.png', 'wb').write(схема)
    n = [0]
    def кадр(png, м, всего): n[0] += 1; open(f'проверка/кадр{n[0]:03d}.png', 'wb').write(png); print('кадр', м, всего)
    итог, png = писать(float(sys.argv[2]), int(sys.argv[4]) if len(sys.argv) > 4 else 1, кадр)
    open('проверка/итог.png', 'wb').write(png); print(итог)
