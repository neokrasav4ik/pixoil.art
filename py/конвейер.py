# pixoil.art — конвейер сайта: картинка → раскладка (сетка с многоцветными клетками) → письмо мазками aibrush.
# Работает в Pyodide (один поток) и в обычном Python. Код раскладывателя, письма и движка не правится:
# здесь только склейка и показ письма по ходу.
import os, sys, io, json, time, shutil

ТУТ = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault('KIST_CORES', '1')
os.environ.setdefault('KIST_HINTS', '0')       # подсказки движка на сайте не нужны (и дешевле)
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


_кэш = {}            # последняя раскладка без дерева: ползунок «умные клетки» пересобирает только дерево (доли секунды)


def разложить(путь, N='авто', обобщение=0.0, ид=None):
    """N — число клеток по длинной стороне или 'авто'. обобщение 0…1 — «умные клетки» (дерево.py): 0 — ровная сетка,
    больше — мелкие клетки собираются в листья разного размера (ровному крупные мазки, деталям мелкие); N тогда — самая
    мелкая клетка, 'авто' берёт её вдвое мельче совета ровной сетки. ид — метка картинки для кэша.
    Ответ: сведения + PNG схемы клеток (для мгновенного показа)."""
    global _р, _вход
    import раскладка
    t = time.time()
    _вход = путь; обобщение = float(обобщение or 0.0); дерево_ = обобщение > 0.001
    if дерево_:
        import дерево
        if N == 'авто':
            совет = _кэш.get(('совет', ид)) if ид is not None else None
            if совет is None: совет = int(раскладка.подобрать_N(путь)); _кэш[('совет', ид)] = совет
            N = int(np.clip(round(2 * совет / 8) * 8, 64, 112))
            совет = N
        else: совет = None
        ключ = (ид, int(N))
        if ид is None or _кэш.get('ключ') != ключ:
            _кэш['р0'] = раскладка.разложить(путь, int(N), **дерево.ручки_разложить(int(N))); _кэш['ключ'] = ключ if ид is not None else None
        р = дерево.построить(dict(_кэш['р0']), обобщение=обобщение)
        if совет is None: совет = int(np.clip(round(2 * int(р['N_совет']) / 8) * 8, 64, 112))
        _р = р
        кл = max(2, int(round(640 / max(р['H'], р['W']))))
        схема = дерево.картинка_дерева(р, кл, сетка=True, накладки=True)
        д = р['дерево']
        return dict(N=int(max(р['H'], р['W'])), N_совет=int(совет), H=int(р['H']), W=int(р['W']), красок=len(р['палитра']),
                    листьев=int(д['листьев']), N_экв=float(д['N_экв']), сек=round(time.time() - t, 2)), _png(схема)
    р = раскладка.разложить(путь, N if N == 'авто' else int(N))
    _р = р
    кл = max(2, int(round(640 / max(р['H'], р['W']))))
    схема = раскладка.картинка_загрузок(р, кл, палитрой=True)
    return dict(N=int(max(р['H'], р['W'])), N_совет=int(р['N_совет']), H=int(р['H']), W=int(р['W']),
                красок=len(р['палитра']), сек=round(time.time() - t, 2)), _png(схема)


ЖУРНАЛ = os.path.join(РАБ, 'журнал.jsonl')     # журнал мазков последнего письма: по нему — экспорт в большом размере
_LUT = None
def _в_srgb8(lin):
    """линейный свет 0..1 → sRGB uint8 таблицей (быстрее из_линейного; расхождение не больше 1 уровня)."""
    global _LUT
    if _LUT is None:
        from кисть.краска import из_линейного
        _LUT = (np.clip(из_линейного(np.linspace(0, 1, 65536)), 0, 1) * 255 + 0.5).astype(np.uint8)
    return _LUT[(np.clip(lin, 0, 1) * 65535 + 0.5).astype(np.uint16)]


def писать(t, сид=1, кадр=None, каждые=10, кадр_px=900, сторона=1280, не_чаще=1.0, поверхность='полуматовое'):
    """Пишет последнюю раскладку письмом смены «Художник 4» (письмо4.написать).
    кадр(png_bytes, мазок, всего_примерно) зовётся по ходу не чаще раза в `не_чаще` с (проверка раз в `каждые` мазков).
    Ответ: (сведения, PNG итога со светом рельефа, PNG итога без света)."""
    import раскладка, письмо4, contextlib
    if _р is None: raise RuntimeError('сначала разложить')
    кат = os.path.join(РАБ, 'сетка')
    shutil.rmtree(кат, ignore_errors=True)
    дерево_ = 'листья' in _р
    if дерево_:
        import дерево, письмо_дин
        дерево.сохранить(_р, кат)
    else: раскладка.сохранить(_р, кат)

    холсты = []
    Исходный = письмо4.Холст
    class Холст(Исходный):                       # запомнить холст письма: нужен вид без света и дешёвые кадры
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw); холсты.append(self)

    было = [0.0]
    def кадр_(номер, всего, взять):
        if кадр is None or time.time() - было[0] < не_чаще: return
        х = холсты[-1]
        k = max(1, int(np.ceil(max(х.ширина, х.высота) / кадр_px)))
        кадр(_png(_в_srgb8(х.картинка(свет=False)[::k, ::k])), int(номер), int(всего))
        было[0] = time.time()          # отсчёт после показа: дорогой кадр не съедает письмо

    t0 = time.time()
    if os.path.exists(ЖУРНАЛ): os.remove(ЖУРНАЛ)
    письмо4.Холст = Холст
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            картинка, итог = (письмо_дин if дерево_ else письмо4).написать(кат, t=float(t), сид=int(сид), кадр=кадр_ if кадр else None, каждые=int(каждые),
                                               сторона=int(сторона), поверхность=поверхность, журнал=ЖУРНАЛ)
    finally:
        письмо4.Холст = Исходный
    png = _png(картинка)
    без_света = _png(_в_srgb8(холсты[-1].картинка(свет=False)))
    итог = {k: v for k, v in итог.items() if k not in ('приёмы', 'ходов_по_размерам')}
    итог['всего_с'] = round(time.time() - t0, 1)
    return json.loads(json.dumps(итог, ensure_ascii=False, default=str)), png, без_света


def экспорт(масштаб, ход=None, поверхность='полуматовое'):
    """Переиграть мазки последнего письма по журналу в `масштаб` раз крупнее (те же мазки, настоящая фактура в высоком
    разрешении). ход(доля, мазков) — по ходу. Ответ: (сведения, PNG со светом, PNG без света)."""
    import contextlib
    from кисть.повтор import повторить
    with open(ЖУРНАЛ, encoding='utf-8') as ф: строки = ф.read().splitlines()
    шапка = json.loads(строки[0]); ш, в = шапка['canvas']
    всего = len(строки); было = [0.0]
    def точка(положена, з, тек, n):
        if ход is not None and time.time() - было[0] > 1.0:
            ход(положена / всего, int(n)); было[0] = time.time()
    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        х, n = повторить(строки, ширина=ш, высота=в, масштаб=float(масштаб), ядра=1, точка=точка)
        if float(масштаб) != 1.0:       # крупнее ворс ложится иначе — новые просветы до грунта латаются цветом соседей
            import письмо4
            n += письмо4.залатать_по_соседям(х, масштаб)
        картинка = np.asarray(х.взгляд((0, 0, х.ширина, х.высота), 1, поверхность=поверхность))
    png = _png(картинка); плоско = _png(_в_srgb8(х.картинка(свет=False)))
    del х
    return dict(мазков=int(n), W=int(картинка.shape[1]), H=int(картинка.shape[0]), всего_с=round(time.time() - t0, 1)), png, плоско


if __name__ == '__main__':
    # проверка в обычном Python: python3 конвейер.py картинка.png t [N] [сид] [обобщение]
    print('импорт', импорт())
    инфо, схема = разложить(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else 'авто', float(sys.argv[5]) if len(sys.argv) > 5 else 0.0); print(инфо)
    os.makedirs('проверка', exist_ok=True); open('проверка/схема.png', 'wb').write(схема)
    n = [0]
    def кадр(png, м, всего): n[0] += 1; open(f'проверка/кадр{n[0]:03d}.png', 'wb').write(png); print('кадр', м, всего)
    итог, png, плоско = писать(float(sys.argv[2]), int(sys.argv[4]) if len(sys.argv) > 4 else 1, кадр)
    open('проверка/итог.png', 'wb').write(png); open('проверка/итог_без_света.png', 'wb').write(плоско); print(итог)
