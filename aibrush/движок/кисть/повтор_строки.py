"""Повтор: что он читает из строки журнала без холста — поля (`ПОЛЯ_*`, `СВОБОДНЫЕ`, `НЕ_С_ЯДРОМ`, `НЕ_С_ТОЧКАМИ`, `ПОЛЯ_УГЛОВ`, `_проверить_поля`), кисть строки, точки и углы хода, масштаб и сид строки, отбор строк (`--list`)."""
import json
import os
import warnings
import numpy as np
from .кисть import Кисть, ломаная, _окно
from .инструмент import подсказка, _Краски, Загрузка
from .мм import РОДНОЙ
from .палитра import цвет_из_строки
from .цвет_журнала import _цвет
from .журнал import с_меткой_медиума
from .ресурсы import ПРЕСЕТЫ as _ПРЕСЕТЫ


# Е-7: поля строк журнала. Строка с незнакомым полем — ошибка с номером строки и ближайшим именем; в журнале без
# заголовка "physics" (записан до встроенного журнала) — предупреждение, поле пропускается, как раньше.
ПОЛЯ_ХОЛСТА = {'canvas', 'ground', 'px_per_mm', 'grain', 'physics', 'seed', 'seeds', 'arm', 'underlay', 'tilt', 'toward'}      # 'tilt' — блок 13, Г-2: холст наклонён с начала (`Холст(наклон=)`); 'arm' — Рм-1: кто и какой рукой вёл ходы (`рука/патч.py`); повтор его не читает; 'underlay' — Пл-1: картинка подложки (`кисть/подложка.py`)


ПОЛЯ_НАМЕРЕНИЯ = {'stage', 'object', 'intent'}


ПОЛЯ_МАЗКА = {'lines', 'layer', 'size', 'color', 'colors', 'ctrl', 'points', 'core', 'opacity', 'layout', 'load', 'wipe', 'end',
              'mix_below', 'level', 'ridges', 'reserve', 'touch', 'seed', 'preset', 'paint', 'pressure', 'dry', 'set',
              'pressure_along', 'tool', 'fibers', 'load_along', 'entry', 'angle', 'rotation_along', 'tilt_along',
              'azimuth_along', 'brush_tone', 'stripe', 'stripe_len', 'brush', 'hand', 'path_seed', 'path_rng', 'medium', 'fluid',
              'swatch', 'depth', 'arm_from', 'arm_part', 'arm_fill'} | ПОЛЯ_НАМЕРЕНИЯ      # 'arm_from', 'arm_part' — Рм-1: намерение хода, который провела рука; 'arm_fill' — Рм-4: ход дорисовки руки; повтор их не читает


ПОЛЯ_СУШКИ = {'dry', 'set', 'wet', 'layer', 'area'} | ПОЛЯ_НАМЕРЕНИЯ


ПОЛЯ_НАКЛОНА = {'tilt', 'stand', 'toward'} | ПОЛЯ_НАМЕРЕНИЯ      # блок 13, Г-2: `Холст.наклонить` — угол и время стояния


ПОЛЯ_ПОЛИВА = {'pour', 'drop', 'line', 'lead', 'layer', 'color', 'colors', 'paint', 'swatch', 'rate', 'speed', 'height', 'fluid', 'pause',
               'volume', 'seed', 'visc', 'from', 'throw'} | ПОЛЯ_НАМЕРЕНИЯ      # блок 13, Г-3: `Холст.полить` ("pour") и `Холст.капнуть` ("drop")


ПОЛЯ_СЛОЁВ = {'layer_drop', 'layer_order', 'layer_new'} | ПОЛЯ_НАМЕРЕНИЯ   # Пв-1: "layer_new" — `Холст.слой` нового имени


ПОЛЯ_ЛЕНТЫ = {'tape', 'shape', 'mask', 'layer', 'height', 'untape', 'arm_from'} | ПОЛЯ_НАМЕРЕНИЯ   # Н-3: скотч — лента и снятие


ПОЛЯ_КИСТИ = {'brush', 'def', 'wipe', 'dirt', 'pick', 'colors', 'paint', 'layout', 'pick_linear', 'pick_cover', 'pick_medium', 'swatch', 'left'} | ПОЛЯ_НАМЕРЕНИЯ


ПОЛЯ_ПАЛИТРЫ = {'palette', 'color', 'paint'} | ПОЛЯ_НАМЕРЕНИЯ     # М-1: замес палитры


ПОЛЯ_ЗАГРУЗКИ = {'load_brush', 'wipe', 'rinse', 'color', 'colors', 'paint', 'swatch', 'amount', 'layout'} | ПОЛЯ_НАМЕРЕНИЯ   # Д-1: живая краска кисти


НЕ_С_ЯДРОМ = ('ctrl', 'points', 'end', 'entry', 'pressure', 'angle', 'pressure_along', 'path_seed', 'path_rng') + ('rotation_along', 'tilt_along', 'azimuth_along')


СВОБОДНЫЕ = ('mark', 'note', 'saved')      # строки, которые повтор не исполняет: поля в них — любые


def _кисть(имя, размер, кэш, тон_кисти=None, масштаб=1.0):
    ключ = (имя, round(размер, 2)) if тон_кисти is None else (имя, round(размер, 2), float(тон_кисти))
    if ключ not in кэш:
        if имя is None:
            имя = 'плоская' if размер >= 20 else 'плоская_узкая'
        путь = имя if имя.endswith('.json') else os.path.join(_ПРЕСЕТЫ, имя + '.json')
        замены = {} if тон_кисти is None else {'тон_кисти': float(тон_кисти)}       # 11а: поле журнала "brush_tone"
        к = Кисть.из_файла(путь, ширина=размер, **замены)
        if масштаб != 1.0 and к.шаг_мм is None:      # Д-8: шаг ворса пресета — px журнала, как "size"
            к.шаг = float(к.шаг) * масштаб
        кэш[ключ] = к
    return кэш[ключ]


ПОЛЯ_УГЛОВ = ('rotation_along', 'tilt_along', 'azimuth_along')


def _профиль_угла(профиль, где, предел=None):
    """Профиль угла по ходу — [[доля пути, градусы], …]: доли 0–1 строго по возрастанию, градусы — конечные,
    с пределом (мин, макс) — в нём. Ответ — массив (n, 2) или None. Кривой — ValueError с `где` в начале."""
    if профиль is None:
        return None
    try:
        п = np.asarray(профиль, dtype=np.float64)
    except (TypeError, ValueError):
        п = None
    if п is None or п.ndim != 2 or п.shape[1] != 2 or len(п) < 1 or not np.isfinite(п).all():
        raise ValueError(f'{где}: должен быть списком пар [доля пути, градусы]')
    if (п[:, 0] < 0).any() or (п[:, 0] > 1).any():
        raise ValueError(f'{где}: доля пути вне 0–1')
    if (np.diff(п[:, 0]) <= 0).any():
        raise ValueError(f'{где}: доли пути не по возрастанию')
    if предел is not None and ((п[:, 1] < предел[0]).any() or (п[:, 1] > предел[1]).any()):
        raise ValueError(f'{где}: градусы вне {предел[0]:g}–{предел[1]:g}')
    return п


def _ход_точек(xy):
    """Направление хода у каждой точки ломаной, радианы без скачков: среднее соседних отрезков; у стоящих на месте
    точек — направление ближайшего отрезка с длиной."""
    d = np.diff(xy, axis=0)
    есть = np.hypot(d[:, 0], d[:, 1]) > 1e-6
    if not есть.any():
        return np.zeros(len(xy))
    уг = np.arctan2(d[:, 1], d[:, 0])
    номер = np.arange(len(d))
    к_ближ = np.where(есть, номер, -1)
    np.maximum.accumulate(к_ближ, out=к_ближ)                  # пустой отрезок берёт направление прошлого
    первый = int(np.argmax(есть))
    к_ближ[к_ближ < 0] = первый
    уг = np.unwrap(уг[к_ближ])
    return np.concatenate([[уг[0]], 0.5 * (уг[:-1] + уг[1:]), [уг[-1]]])


def углы_вдоль(точки, поворот=None, наклон=None, азимут=None):
    """К1, поля журнала "rotation_along", "tilt_along", "azimuth_along": профили [[доля пути, градусы], …] -> столбцы
    ядра (наклон °, азимут рад, поворот ° от оси x) у точек мазка (x, y, нажим, dt). Доля пути — по длине ломаной
    точек, как у `нажим_вдоль`; между узлами по прямой. Поворот и азимут — от направления хода в этой точке: кисть
    держится к ходу и на дуге. Нет ни одного профиля — точки как были (тот же объект)."""
    пов = _профиль_угла(поворот, 'rotation_along')
    накл = _профиль_угла(наклон, 'tilt_along', (0.0, 85.0))
    аз = _профиль_угла(азимут, 'azimuth_along')
    т = np.asarray(точки, np.float64)
    if (пов is None and накл is None and аз is None) or т.ndim != 2 or т.shape[1] < 4 or len(т) < 2:
        return точки
    т = т[:, :4]
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(т[:, :2], axis=0).T))])
    д = s / max(s[-1], 1e-9)
    ход = _ход_точек(т[:, :2])

    def по(п):
        return np.zeros(len(т)) if п is None else np.interp(д, п[:, 0], п[:, 1])
    # ядро (`путь._путь`): угол кисти = поворот − 90°, поперёк кисти — её широкая ось; поворот 0 журнала — угол = ход
    return np.column_stack([т, по(накл), ход + np.radians(по(аз)), np.degrees(ход) + по(пов) + 90.0])


НЕ_С_ТОЧКАМИ = ('ctrl', 'end', 'entry', 'pressure', 'angle', 'path_seed', 'path_rng')


def _ход_ломаной(xy, отставание=0.0):
    """Куда тянутся пряди у точек набитой ломаной, радианы без скачков — как без столбца азимута у ядра (`путь._путь`):
    касательная хода, сглаженная окном в 1,5 px, а у плоской кисти — доворот за ходом с отставанием (px пути; тот же
    закон, что у поворота самой кисти). Излом руки пряди проходят на этой длине, а не скачком в одной точке: скачок
    рвал след строкой дыр поперёк кисти."""
    d = np.diff(xy, axis=0)
    длина = np.hypot(d[:, 0], d[:, 1])
    s = np.concatenate([[0.0], np.cumsum(длина)])
    if s[-1] <= 1e-6:
        return np.zeros(len(xy))
    ss = np.linspace(0.0, s[-1], max(int(np.ceil(s[-1] / 0.25)) + 1, 3))
    ds = ss[1] - ss[0]
    есть = np.concatenate([[True], длина > 1e-9])              # стоящие на месте точки длины не дают
    x, y = np.interp(ss, s[есть], xy[есть, 0]), np.interp(ss, s[есть], xy[есть, 1])
    dx, dy = _окно(np.gradient(x, ds), int(1.5 / ds)), _окно(np.gradient(y, ds), int(1.5 / ds))
    ход = np.unwrap(np.arctan2(dy, dx))
    if отставание > 0:
        доля = 1.0 - np.exp(-ds / max(float(отставание), 1e-3))
        ход = ход.tolist()
        у = ход[min(len(ход) - 1, int(2.0 / ds))]
        за_ходом = []
        for ф in ход:
            у += (ф - у) * доля
            за_ходом.append(у)
        ход = np.array(за_ходом)
    return np.interp(s, ss, ход)


def точки_журнала(points, масштаб=1.0, отставание=0.0):
    """К2, поле журнала "points": [[x, y, нажим, dt, наклон, азимут, поворот], …] -> точки ядра (x, y, нажим, dt_мс,
    наклон °, азимут рад, поворот ° ядра) — столько столбцов, сколько дано (без dt — четыре), путь — ломаная по самим
    точкам (`кисть.ломаная`: отрезки набиты точками через полпикселя, нажим и углы между точками руки по прямой).
    Координаты и dt — журнала (× масштаб: скорость руки в ширинах кисти от масштаба не зависит); dt нет или null —
    1 мс на px пути (скорость тела у `путь_с_нажимом`). Поворот — градусы на холсте от оси x, как "angle": направление
    кисти, её широкая сторона встаёт поперёк него. Азимут — градусы от направления хода, как "azimuth_along": 0 — пряди
    тянутся назад по ходу, как без столбца (у одной точки хода нет — от поворота); отставание — px пути, на которых
    пряди плоской кисти доворачиваются за изломом хода: `кисть.отставание · ширина`, у круглой — 0 (так зовёт повтор).
    Ни входа, ни схода, ни сплайна. Кривое поле — ValueError."""
    try:
        п = np.array(points, dtype=np.float64)
    except (TypeError, ValueError):
        п = None
    if п is not None and п.shape == (1, 2):  # З-10: тычок одной точкой [x, y] — как `[(x, y)]` в Python: нажим строит ядро
        return п * масштаб
    if п is None or п.ndim != 2 or not 3 <= п.shape[1] <= 7 or len(п) < 1:
        raise ValueError('points: должен быть списком точек [x, y, нажим, dt, наклон, азимут, поворот], '
                         'столбцов поровну, от трёх до семи (тычок — одна точка, можно [[x, y]])')
    if п.shape[1] == 3:
        п = np.column_stack([п, np.full(len(п), np.nan)])
    нет_dt = np.isnan(п[:, 3])
    п[нет_dt, 3] = 0.0
    if not np.isfinite(п).all():
        raise ValueError('points: нечисло (null можно только в dt)')
    if (п[:, 2] < 0).any() or (п[:, 2] > 1).any():
        raise ValueError('points: нажим вне 0–1')
    if (п[:, 3] < 0).any():
        raise ValueError('points: dt меньше 0')
    if п.shape[1] >= 5 and ((п[:, 4] < 0).any() or (п[:, 4] > 85).any()):
        raise ValueError('points: наклон вне 0–85')
    п[:, :2] *= масштаб
    п[:, 3] *= масштаб
    шаги = np.concatenate([[0.0], np.hypot(*np.diff(п[:, :2], axis=0).T)])
    п[нет_dt, 3] = шаги[нет_dt]
    if п.shape[1] >= 6:
        п[:, 5] = np.radians(п[:, 5])
    п = ломаная(п)
    if п.shape[1] >= 6:                      # азимут — от хода в этой точке ломаной
        if (шаги > 1e-6).any():
            п[:, 5] += _ход_ломаной(п[:, :2], отставание)
        elif п.shape[1] >= 7:
            п[:, 5] += np.radians(п[:, 6])
    if п.shape[1] >= 7:
        п[:, 6] += 90.0
    return п


def _мм_повтора(px_на_мм, масштаб):
    """Д-8: px на мм холста повтора. Журнал без "px_per_mm" писан на родном холсте физики (8 px/мм): в другом масштабе
    холст получает 8 · масштаб, чтобы числа физики шли за ним (`мм.py`); в масштабе 1 — как в журнале."""
    if px_на_мм is None:
        return None if масштаб == 1.0 else РОДНОЙ * float(масштаб)
    return float(px_на_мм) * масштаб


def _дело_кисти(з):
    """Д-1: строка живой краски кисти — {"load_brush": имя, цвет, "amount", "layout"}, {"wipe": имя}, {"rinse": имя} —
    её ключ; иначе None (у мазка "wipe": true — поле, а не строка)."""
    if 'ctrl' in з or 'points' in з or 'core' in з or 'brush' in з:
        return None
    return next((п for п in ('load_brush', 'wipe', 'rinse') if isinstance(з.get(п), str)), None)


def _загрузка_журнала(з, дело, номер, кисти, замесы=None):
    """Д-1: строка живой краски — тем же вызовом кисти, каким её писали: `набрать(цвет, количество)`, `вытереть()`, `промыть()`."""
    к = кисти.get(з[дело])
    if к is None:
        raise ValueError(f'журнал, строка {номер}: кисть {з[дело]} не определена (нет строки {{"brush": "{з[дело]}", "def": …}} выше)')
    if дело == 'wipe':
        к.вытереть()
    elif дело == 'rinse':
        к.промыть()
    else:
        try:
            к.набрать(цвет_из_строки(з, замесы or {}, _цвет(з)), з.get('amount'), з.get('layout', 'полосы'))
        except ValueError as e:
            raise ValueError(f'журнал, строка {номер}: {e}') from None


def _кисть_журнала(з, номер, кисти, масштаб, замесы=None):
    """Строки кисти встроенного журнала (`кисть/журнал.py`): "def" — кисть всеми полями (новая или правленая: грязь и
    набранное у правленой остаются), "wipe", "dirt", "pick" / "pick_linear"."""
    имя = з['brush']
    if 'def' in з:
        поля = dict(з['def'])
        лишние = set(поля) - set(Кисть.__dataclass_fields__)
        if лишние:
            raise ValueError(f'журнал, строка {номер}: кисть {имя}: ' + '; '.join(подсказка(л, Кисть.__dataclass_fields__) for л in sorted(лишние)))
        if масштаб != 1.0 and поля.get('ширина_мм') is None:
            поля['ширина'] = float(поля['ширина']) * масштаб
        if масштаб != 1.0 and поля.get('шаг_мм') is None and 'шаг' in поля:      # Д-8: шаг ворса — px журнала, как ширина
            поля['шаг'] = float(поля['шаг']) * масштаб
        к = кисти.get(имя)
        if к is None:
            кисти[имя] = Кисть.из_словаря(поля)
        else:
            for поле, v in поля.items():
                setattr(к, поле, v)
        return
    к = кисти.get(имя)
    if к is None:
        raise ValueError(f'журнал, строка {номер}: кисть {имя} не определена (нет строки {{"brush": "{имя}", "def": …}} выше)')
    if з.get('wipe'):
        к._остаток = None                   # прежняя строка {"brush", "wipe": true}: подобранного на кончиках нет (живую краску снимает строка {"wipe": имя})
    if 'dirt' in з:
        к._остаток = tuple(np.asarray(a, dtype=np.float64) for a in з['dirt'])
    if 'pick_linear' in з:
        краски = [(np.asarray(c, dtype=np.float64), float(д)) for c, д in з['pick_linear']]
        if з.get('pick_cover') is not None:
            краски = _Краски(краски)
            краски.мутность = float(з['pick_cover'])
        краски = с_меткой_медиума(краски, з.get('pick_medium'))     # долг 3 Нт-5: медиум набора — как был набран
        к._краска, к._набор = (краски, з.get('layout', 'полосы')), None
        if з.get('left') is not None:        # Д-1: живая краска как есть — сколько её в ворсе и на кончиках
            к._краска = Загрузка(к._краска, *з['left'])
    elif 'pick' in з:
        if з['pick'] is None:
            к._краска = к._набор = None
        else:
            к.набрать(цвет_из_строки(з, замесы or {}, _цвет(з, 'pick')), None, з.get('layout', 'полосы'))


def _проверить_поля(з, номер, строгий, сказано):
    """Е-7: незнакомое поле — ошибка с ближайшим именем (у старого журнала — предупреждение раз на поле)."""
    if any(к in з for к in СВОБОДНЫЕ):
        return
    if 'canvas' in з:
        известные = ПОЛЯ_ХОЛСТА
    elif 'palette' in з:
        известные = ПОЛЯ_ПАЛИТРЫ
    elif 'brush' in з and isinstance(з['brush'], str) and not ('core' in з or 'ctrl' in з or 'points' in з):
        известные = ПОЛЯ_КИСТИ
    elif _дело_кисти(з) is not None:
        известные = ПОЛЯ_ЗАГРУЗКИ
    elif 'ctrl' in з or 'points' in з or 'core' in з:
        известные = ПОЛЯ_МАЗКА
    elif 'pour' in з or 'drop' in з:
        известные = ПОЛЯ_ПОЛИВА
    elif 'tilt' in з:
        известные = ПОЛЯ_НАКЛОНА
    elif 'dry' in з or 'set' in з or 'wet' in з:
        известные = ПОЛЯ_СУШКИ
    elif 'layer_drop' in з or 'layer_order' in з or 'layer_new' in з:
        известные = ПОЛЯ_СЛОЁВ
    elif 'tape' in з or 'untape' in з:
        известные = ПОЛЯ_ЛЕНТЫ
    else:
        известные = set()
    лишние = [к for к in з if к not in известные]
    if not лишние:
        return
    if not известные:
        raise ValueError(f'журнал, строка {номер}: не понять, что за строка (поля {sorted(з)}): мазку нужны "ctrl", "points" '
                         'или "core"; сушке — "dry", "set" или "wet"; наклону — "tilt"; поливу — "pour", капле — "drop"; пометке — "mark"; заметке — "note"')
    все = ПОЛЯ_ХОЛСТА | ПОЛЯ_МАЗКА | ПОЛЯ_КИСТИ | ПОЛЯ_СЛОЁВ | ПОЛЯ_ЛЕНТЫ | ПОЛЯ_ПАЛИТРЫ | ПОЛЯ_ЗАГРУЗКИ | ПОЛЯ_НАКЛОНА | ПОЛЯ_ПОЛИВА | set(СВОБОДНЫЕ)
    текст = '; '.join(подсказка(л, известные if подсказка(л, известные) != f'нет поля {л}' else все) for л in лишние)
    if строгий:
        raise ValueError(f'журнал, строка {номер}: {текст}')
    for л in лишние:
        if л not in сказано:
            сказано.add(л)
            warnings.warn(f'журнал, строка {номер}: {подсказка(л, известные)} — журнал без "physics", поле пропущено', stacklevel=4)


def _сид_строки(з, номер, сид, дерево, х, тек):
    """Сид мазка строки: "seed"; без него — у журнала с "seeds": "tree" (А-9) из сида листа, этапа, объекта и точек
    строки ("ctrl" / "points" / "core" как записаны), как `Холст.сид_мазка`; у прежнего журнала — от номера строки."""
    if 'seed' in з:
        return int(з['seed'])
    if not дерево:
        return сид * 1_000_003 + номер
    сырые = з.get('core', з.get('points', з.get('ctrl')))
    return х.сид_мазка(np.asarray(сырые, dtype=np.float64), з.get('stage', тек['stage']), з.get('object', тек['object']),
                       взять=True)


def отобрать(строки, этап=None, объект=None):
    """А-6: строки журнала, у которых "stage" и "object" — эти (None — любое; сравнение строкой, этап 4 и "4" — одно).
    У строки без своих полей они — от последней пометки {"mark": …} выше. Ответ — список (номер строки, запись) мазков,
    снятий, пометок и заметок, поливов, капель и наклонов холста (блок 13, Г-4: "pour", "drop", "tilt")."""
    ответ, тек = [], {'stage': None, 'object': None}
    for номер, строка in enumerate(строки, 1):
        строка = строка.strip()
        if not строка or строка.startswith('#'):
            continue
        з = json.loads(строка)
        if 'mark' in з:
            тек = {п: з.get(п, тек[п]) for п in тек}
        if not any(к in з for к in ('ctrl', 'points', 'core', 'mark', 'note', 'pour', 'drop', 'tilt')):
            continue
        э, о = з.get('stage', тек['stage']), з.get('object', тек['object'])
        if (этап is None or str(э) == str(этап)) and (объект is None or str(о) == str(объект)):
            ответ.append((номер, з))
    return ответ
