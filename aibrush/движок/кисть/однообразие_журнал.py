"""Журнал → мазки для зеркала однообразия (Рф-5.5а, перенос из кисть.однообразие): строки журнала (`_строки`: путь, строки, байты), разбор с памятью `_Чтец` (кисти, набранное, пометка, вытертые), цвет набора `'намешано'` (`_цвет_намешано`), мазки разом (`мазки_журнала`) и по мере роста файла (`Дочитка`, С14); ниже однообразия — там те же имена импортом."""
import json
import os

import numpy as np

from .цвет_журнала import _цвет, с_меткой_медиума
from .инструмент import разобрать_цвет
from .краска import в_линейный, из_линейного
from .набор import намешать, НАМЕШАНО


_БЕЗ = ('имя', 'ширина', 'ширина_мм')                            # поля кисти, что не делают её другой


def _строки(журнал):
    if isinstance(журнал, (str, os.PathLike)):
        with open(os.path.expanduser(os.fspath(журнал)), encoding='utf-8') as f:
            for номер, s in enumerate(f, 1):
                yield номер, s
    else:
        for номер, s in enumerate(журнал, 1):
            yield номер, (s.decode('utf-8') if isinstance(s, bytes) else s)


class _Чтец:
    """Разбор журнала по строкам с памятью (кисти, набранное, пометка, вытертые) — `мазки_журнала` разом, `Дочитка`
    — по мере роста файла."""

    def __init__(self, кисти=None, мета=None):
        self.кисти = {} if кисти is None else кисти
        self.мета = {} if мета is None else мета
        self.набрано, self.мазки, self.px_мм, self.чистые = {}, [], None, set()
        self.замесы, self.замес_кисти = {}, {}      # М-1: палитра по строкам "palette" и замес, набранный кистью
        self.строка_набора = {}                      # долг 2 Нт-5: строка набора кисти и поле цвета в ней — для 'намешано'
        self.тек = {'stage': None, 'object': None}
        self.поливы = []                             # разбор «лого_поллак», Е: строки "pour" и "drop" — зеркалу поливов

    def строки(self, пары):
        кисти, набрано, тек, чистые = self.кисти, self.набрано, self.тек, self.чистые
        for номер, s in пары:
            s = s.strip()
            if not s or s.startswith('#'):
                continue
            з = json.loads(s)
            if 'canvas' in з:
                self.px_мм = з.get('px_per_mm')
                self.мета['холст'], self.мета['px_на_мм'] = tuple(з['canvas'][:2]), self.px_мм
            if isinstance(з.get('brush'), str) and ('wipe' in з or 'def' in з) and 'ctrl' not in з \
                    and 'points' not in з and 'core' not in з:
                чистые.add(з['brush'])
            if 'mark' in з:
                тек = self.тек = {п: з.get(п, тек[п]) for п in тек}
            if 'def' in з and isinstance(з.get('brush'), str):
                д, px_мм = з['def'], self.px_мм
                ш = (д['ширина_мм'] * px_мм) if д.get('ширина_мм') and px_мм else д.get('ширина')
                кисти[з['brush']] = (json.dumps({к: v for к, v in д.items() if к not in _БЕЗ}, sort_keys=True), ш)
            if 'palette' in з:
                self.замесы[з['palette']] = з.get('color')
                continue
            if 'pick' in з and isinstance(з.get('brush'), str):
                набрано[з['brush']] = з['pick']
                self.замес_кисти[з['brush']] = з.get('swatch')
                self.строка_набора[з['brush']] = (з, 'pick')
            if 'pick_linear' in з and isinstance(з.get('brush'), str):     # Уб-2 (Пр449): набор линейным светом — как "pick"
                набрано[з['brush']] = _набор_линейный(з['pick_linear'])
                self.замес_кисти[з['brush']] = з.get('swatch')
                self.строка_набора[з['brush']] = (з, 'pick_linear')
            if isinstance(з.get('load_brush'), str):          # Д-1: набор живой краски — как "pick"
                набрано[з['load_brush']] = з.get('color', з.get('colors'))
                self.замес_кисти[з['load_brush']] = з.get('swatch')
                self.строка_набора[з['load_brush']] = (з, 'color')
            if 'layer_drop' in з:
                self.мазки = [м for м in self.мазки if м['слой'] != з['layer_drop']]
                self.поливы = [м for м in self.поливы if м['слой'] != з['layer_drop']]
            if ('pour' in з or 'drop' in з) and not any(к in з for к in ('ctrl', 'points', 'core')):
                ц, замес = з.get('color', з.get('colors')), з.get('swatch')
                if isinstance(замес, str) and self.замесы.get(замес) is not None:
                    ц = self.замесы[замес]               # правленый замес: цвет — из строки палитры, как у повтора
                elif ц is not None and len(ц) and isinstance(ц[0], (list, tuple)):
                    ц = _цвет_полива(з)                  # несколько красок: в банке они размешаны
                if isinstance(замес, list) and any(и is None for и in замес):
                    замес = None
                self.поливы.append({'номер': номер, 'запись': з, 'этап': з.get('stage', тек['stage']),
                                    'объект': з.get('object', тек['object']), 'слой': з.get('layer', 'основа'),
                                    'капля': 'pour' not in з, 'px_мм': self.px_мм,
                                    'цвет': None if ц is None else tuple(float(v) for v in list(ц)[:3]),
                                    'замес': (замес if isinstance(замес, str) else None if замес is None
                                              else ' + '.join(sorted(set(замес))))})
                continue
            сырые = з.get('ctrl', з.get('points', з.get('core')))
            if сырые is None or 'tool' in з or 'mark' in з:
                continue
            имя = з.get('brush')
            ключ, ш0 = кисти.get(имя, (str(имя), None))
            ц = з.get('color', з.get('colors'))
            замес = з.get('swatch')
            откуда = (з, 'color')
            if ц is None:
                ц = набрано.get(имя)
                замес = self.замес_кисти.get(имя)
                откуда = self.строка_набора.get(имя)
            if isinstance(замес, str) and self.замесы.get(замес) is not None:
                ц = self.замесы[замес]                   # правленый замес: цвет — из строки палитры, как у повтора
            elif з.get('layout') == НАМЕШАНО and откуда is not None and ц is not None:
                ц = _цвет_намешано(*откуда) or ц         # долг 2 Нт-5: краски слиты на кисти — цвет хода их смесь, не первая
            if isinstance(замес, list) and any(и is None for и in замес):
                замес = None                             # набор, где не всё с палитры, — не с палитры
            if ц is not None and len(ц) and isinstance(ц[0], (list, tuple)):
                ц = ц[0]
            вытерта = имя in чистые or bool(з.get('wipe'))
            чистые.discard(имя)
            self.мазки.append({'номер': номер, 'запись': з, 'этап': з.get('stage', тек['stage']),
                               'объект': з.get('object', тек['object']), 'слой': з.get('layer', 'основа'), 'кисть': ключ,
                               'имя кисти': str(имя), 'вытерта': вытерта, 'ширина': float(з.get('size') or ш0 or 1.0),
                               'цвет': None if ц is None else tuple(float(v) for v in list(ц)[:3]),
                               'замес': (замес if isinstance(замес, str) else None if замес is None
                                         else ' + '.join(sorted(set(замес))))})
        return self.мазки


def _набор_линейный(пары):
    """Уб-2 (Пр449): краски строки "pick_linear" ([[линейный rgb, доля], …]) — как у строки "pick": одна — [r, g, b],
    несколько — [[r, g, b, доля], …] (как "colors"), sRGB 0–255; круглятся до 1e-6, чтобы тот же цвет, набранный строкой
    "pick", был тем же числом."""
    if not пары:
        return None
    ц = [[round(float(v), 6) for v in 255.0 * из_линейного(np.asarray(c, dtype=np.float64))] + [float(д)] for c, д in пары]
    return ц[0][:3] if len(ц) == 1 else ц


def _цвет_полива(з):
    """Цвет полива из нескольких красок — их смесь по долям в линейном свете, как у холста (`_краска_полива`), sRGB 0–255."""
    краски = разобрать_цвет(_цвет(з, 'color'), в_линейный)
    лин = np.sum([np.asarray(c, np.float64) * д for c, д in краски], axis=0)
    return [float(v) for v in 255.0 * из_линейного(лин)]


def _цвет_намешано(з, поле):
    """Долг 2 Нт-5: цвет хода с раскладкой 'намешано' — смесь набора строки `з` (поле "color" / "colors" или "pick",
    вид — "paint") тем же счётом, что у холста: `инструмент.разобрать_цвет`, затем `набор.намешать` (медиум разбавляет,
    не белит), sRGB 0–255. Одна краска — None (цвет хода — она сама)."""
    if поле == 'pick_linear':                   # Уб-2: набор линейным светом — краски как есть, с меткой медиума
        if not з.get('pick_linear') or len(з['pick_linear']) < 2:
            return None
        краски = с_меткой_медиума([(np.asarray(c, dtype=np.float64), float(д)) for c, д in з['pick_linear']], з.get('pick_medium'))
        [(лин, _)] = намешать(краски)
        return [float(v) for v in 255.0 * из_линейного(лин)]
    цвет = _цвет(з, поле)
    if цвет is None or not len(цвет) or not isinstance(цвет[0], (list, tuple)):
        return None
    краски = разобрать_цвет(цвет, в_линейный)
    if len(краски) < 2:
        return None
    [(лин, _)] = намешать(краски)
    return [float(v) for v in 255.0 * из_линейного(лин)]


def мазки_журнала(журнал, кисти=None, мета=None):
    """Мазки журнала (путь, строки или байты) — список словарей: 'номер' (строка журнала), 'запись' (сама строка),
    'этап', 'объект', 'слой', 'кисть' (ключ полей кисти), 'имя кисти', 'ширина', 'цвет' (sRGB первой краски набора или
    None; у раскладки 'намешано' — смеси набора, как её кладёт холст),
    'вытерта' (кисть вытерта или заведена между прошлым своим ходом и этим). кисти — {имя: (ключ, ширина px)} из начала
    журнала (для куска, чьи кисти заведены раньше); дополняется. мета — словарь: в него 'холст' (ширина, высота) и
    'px_на_мм' из строки "canvas"."""
    if isinstance(журнал, (bytes, bytearray)):
        журнал = bytes(журнал).decode('utf-8').splitlines()
    return _Чтец(кисти, мета).строки(_строки(журнал))


def журнал_зеркала(журнал, мета=None):
    """Мазки и поливы журнала разом: (мазки — как `мазки_журнала`, поливы — строки "pour" и "drop" словарями:
    'номер', 'запись', 'этап', 'объект', 'слой', 'капля' (строка "drop"), 'px_мм' журнала, 'цвет', 'замес')."""
    if isinstance(журнал, (bytes, bytearray)):
        журнал = bytes(журнал).decode('utf-8').splitlines()
    ч = _Чтец(None, мета)
    ч.строки(_строки(журнал))
    return ч.мазки, ч.поливы


class Дочитка:
    """Журнал листа, что растёт по ходу письма (подсказка С14): каждый `мазки()` дочитывает только новые полные строки.
    Файл переписан (перезапуск с сохранения обрезал его, лист с начала) — последняя прочитанная строка не на месте, —
    читается с начала. Признаки мазков (`_признаки_мазка`) считаются раз."""

    def __init__(self, путь):
        self.путь = os.fspath(путь)
        self._сначала()

    def _сначала(self):
        self.чтец, self.место, self.номер, self.хвост = _Чтец(), 0, 0, b''

    def мазки(self):
        with open(self.путь, 'rb') as f:
            if self.место:
                f.seek(self.место - len(self.хвост))
                if f.read(len(self.хвост)) != self.хвост:
                    self._сначала()
                    f.seek(0)
            новое = f.read()
        конец = новое.rfind(b'\n') + 1
        if конец:
            строки = новое[:конец].split(b'\n')[:-1]
            n0 = self.номер
            self.чтец.строки((n0 + i, s.decode('utf-8')) for i, s in enumerate(строки, 1))
            self.номер += len(строки)
            self.место += конец
            self.хвост = строки[-1][-64:] + b'\n'
        return self.чтец.мазки

    @property
    def мета(self):
        return self.чтец.мета

    @property
    def поливы(self):
        """Поливы и капли журнала, дочитанные последним `мазки()`."""
        return self.чтец.поливы
