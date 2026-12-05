"""Цвет строки журнала: "color"/"pick", "colors" и "paint" — чтение строки (обратное `журнал.цвет_строки`), ниже повтора; его берут повтор, однообразие и хранилище.
`Замес` (краска с именем; pickle — по адресу `кисть.палитра.Замес`) и `имена_цвета` (поле "swatch") — ниже палитры и
журнала (Рф-5.3): их берут оба, палитра — по прежним адресам."""
from .краска import Краска
from .инструмент import _число, _Краски


def _цвет(з, поле='color'):
    """Цвет строки: "color" (или "pick") / "colors" и "paint" — вид одной краски, всех красок набора или списком по
    краске. "color": null — None (мазок набранной краской)."""
    набор = 'colors' in з or поле == 'pick' and isinstance(з[поле], list) and len(з[поле]) > 0 and isinstance(з[поле][0], list)
    цвет = з['colors'] if 'colors' in з else з.get(поле, (0, 0, 0))
    if цвет is None or 'paint' not in з:
        return цвет
    if not набор:
        return Краска(цвет, з['paint'])
    виды = з['paint'] if isinstance(з['paint'], list) else [з['paint']] * len(цвет)
    if len(виды) != len(цвет):
        raise ValueError('"paint" списком — по виду на каждую краску "colors"')
    return [(Краска(э[:3] if len(э) != 2 else э[0], в), э[3] if len(э) == 4 else э[1] if len(э) == 2 else 1.0)
            for э, в in zip(цвет, виды)]


class Замес(Краска):
    """Цвет замеса палитры: `Краска` с именем (`имя`). Идёт везде, где цвет; журнал пишет рядом с цветом имя."""
    def __new__(cls, rgb, вид='кроющая', имя=''):
        с = super().__new__(cls, rgb, вид)
        с.имя = str(имя)
        return с

    def __reduce__(self):
        return (Замес, (tuple(self), self.вид, self.имя))

    def __repr__(self):
        return f'Замес({self.имя!r}, ({", ".join(_число_строкой(v) for v in self)}))'
Замес.__module__ = 'кисть.палитра'       # адрес для pickle — прежний (tools/перенос.py, правило 6)


def _число_строкой(v):
    return str(int(v)) if float(v).is_integer() else repr(float(v))


def имена_цвета(цвет):
    """Имя замеса одной краски (str), список имён набора по краскам (None — краска без имени) или None — имён нет."""
    if цвет is None:
        return None
    if isinstance(цвет, Замес):
        return цвет.имя
    if isinstance(цвет, Краска):
        return None
    ц = list(цвет)
    if ц and _число(ц[0]):
        return None
    имена = []
    for э in ц:
        if isinstance(э, Замес):
            имена.append(э.имя)
        elif isinstance(э, (list, tuple)) and len(э) == 2 and isinstance(э[0], Замес):
            имена.append(э[0].имя)
        else:
            имена.append(None)
    return имена if any(и is not None for и in имена) else None


def с_меткой_медиума(краски, метка):
    """Долг 3 Нт-5: краски набранного (список пар), прочитанные из "pick_linear" или состояния повтора, — с меткой
    медиума `метка` ("pick_medium": true, список по краскам или None — метки нет, краски как есть)."""
    if метка is None:
        return краски
    if not isinstance(краски, _Краски):
        краски = _Краски(краски)
    if метка is True:
        краски.медиум = True
    else:
        if len(метка) != len(краски):
            raise ValueError(f'"pick_medium" списком — по метке на каждую краску "pick_linear" ({len(краски)})')
        краски.без_пигмента = tuple(bool(м) for м in метка)
    return краски
