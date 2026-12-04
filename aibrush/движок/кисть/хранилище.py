"""Перенесено из `кисть.холст` скриптом `tools/перенос.py`: _писать_png, _по_порядку, _Сжатое, _сжать_npy, _Отдать, _вписать_сжатое, _ТИП_СЖАТИЯ, в_16, Сохранено, _найти_журнал, _до_сохранения."""
import json
import os
import struct
import zlib
import numpy as np
from .быстро import зажать
import zipfile
from .краска import Краска
from .плитки import Плитки
from .подсказки import Подсказки, включены as _подсказки_включены
from .слой import Слой
from .холст_рука import _рука_по_ручке
from .палитра import замес
from .цвет_журнала import _цвет


def _писать_png(путь, высота, ширина, каналов, полосы, текст=None):
    """Свой писатель PNG 16 бит (Pillow не пишет 16-битный RGB/RGBA).
    полосы — генератор массивов uint16 (строк, ширина, каналов). текст — {ключ: значение} ASCII: куски tEXt (М-10: мм на
    уровень серого у карт толщины и высот); пиксели от них не меняются."""
    тип = {1: 0, 2: 4, 3: 2, 4: 6}[каналов]

    def кусок(имя, данные):
        return (struct.pack('>I', len(данные)) + имя + данные
                + struct.pack('>I', zlib.crc32(имя + данные) & 0xffffffff))

    bpp = 2 * каналов
    with open(путь, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        f.write(кусок(b'IHDR', struct.pack('>IIBBBBB', ширина, высота, 16, тип, 0, 0, 0)))
        f.write(кусок(b'gAMA', struct.pack('>I', 45455)))
        f.write(кусок(b'sRGB', b'\x00'))
        for к, v in (текст or {}).items():
            f.write(кусок(b'tEXt', str(к).encode('latin-1') + b'\x00' + str(v).encode('latin-1')))
        сжатие = zlib.compressobj(4)
        for п in полосы:
            п = np.ascontiguousarray(п, dtype=np.uint16).reshape(п.shape[0], ширина * каналов)
            б = п.astype('>u2').view(np.uint8).reshape(п.shape[0], ширина * bpp)
            строки = np.empty((б.shape[0], б.shape[1] + 1), np.uint8)
            строки[:, 0] = 1                                   # фильтр Sub
            строки[:, 1:bpp + 1] = б[:, :bpp]
            строки[:, bpp + 1:] = б[:, bpp:] - б[:, :-bpp]
            д = сжатие.compress(строки.tobytes())
            if д:
                f.write(кусок(b'IDAT', д))
        д = сжатие.flush()
        if д:
            f.write(кусок(b'IDAT', д))
        f.write(кусок(b'IEND', b''))


def _по_порядку(f, куски, n):
    """М-9: f(*кусок) для каждого куска — в n потоках (numpy отпускает GIL), ответы — по порядку кусков; вперёд считается
    не больше n + 1 кусков (память — как у n + 1 полос). n = 1 — по одному в этом потоке, как прежде. Пока вызывающий
    сжимает готовую полосу, потоки считают следующие: файл тот же байт в байт — сжатие идёт по порядку, одним потоком."""
    if n <= 1:
        for к in куски:
            yield f(*к)
        return
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(n) as пул:
        очередь = deque()
        for к in куски:
            очередь.append(пул.submit(f, *к))
            if len(очередь) > n:
                yield очередь.popleft().result()
        while очередь:
            yield очередь.popleft().result()


class _Сжатое:
    """М-9: поле .npy, уже сжатое (`_сжать_npy`): куски deflate, crc32 и длина несжатого."""
    __slots__ = ('куски', 'crc', 'длина', '_z')

    def __init__(self):
        self.куски, self.crc, self.длина = [], 0, 0

    def write(self, данные):
        м = memoryview(данные)
        self.crc = zlib.crc32(м, self.crc)
        self.длина += м.nbytes
        self.куски.append(self._z.compress(м))
        return м.nbytes


def _сжать_npy(a):
    """М-9: массив -> `_Сжатое`: .npy (`np.lib.format.write_array`) тем же deflate, что пишет zipfile в ZIP_DEFLATED
    (уровень по умолчанию, сырой поток) — в своём потоке, пока прочие поля пишутся. zlib отпускает GIL."""
    с = _Сжатое()
    с._z = zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15)
    np.lib.format.write_array(с, np.asanyarray(a), allow_pickle=False)
    с.куски.append(с._z.flush())
    del с._z
    return с


class _Отдать:
    """Вместо сжимателя записи zipfile: при закрытии отдаёт готовые сжатые байты."""
    def __init__(self, куски):
        self._куски = куски

    def compress(self, данные):          # не зовётся: в запись пишется уже сжатое
        raise RuntimeError('М-9: запись поля уже сжата')

    def flush(self):
        к, self._куски = self._куски, []
        return b''.join(к)


def _вписать_сжатое(f, готово):
    """М-9: в открытую запись zipfile — уже сжатое поле. Внутренности записи у zipfile CPython не на виду: если они не те,
    что ждём (другая версия Python), — False, и поле пишется прежним путём (то же, только дольше)."""
    if not (isinstance(готово, _Сжатое) and type(getattr(f, '_compressor', None)) is _ТИП_СЖАТИЯ
            and getattr(f, '_crc', None) == 0 and getattr(f, '_file_size', None) == 0 and getattr(f, '_compress_size', None) == 0):
        return False
    f._compressor, f._crc, f._file_size = _Отдать(готово.куски), готово.crc, готово.длина
    return True


_ТИП_СЖАТИЯ = type(zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15))


def в_16(гамма01):
    return (зажать(гамма01, 0.0, 1.0) * 65535.0 + 0.5).astype(np.uint16)


class Сохранено:
    """М-2+М-4-2: ответ `х.сохранить` — путь, мазков в холсте (`счётчик`), `подсказки`: новые с прошлой
    выдачи и `сводка` (Св-1) — сводка этапа строкой, пустая — в этапе мазков нет или подсказки выключены."""
    __slots__ = ('путь', 'счётчик', 'подсказки', 'сводка')

    def __init__(self, путь, счётчик, подсказки, сводка=''):
        self.путь, self.счётчик, self.подсказки, self.сводка = путь, int(счётчик), list(подсказки), сводка

    def __repr__(self):
        return (f'Сохранено({os.fspath(self.путь) if isinstance(self.путь, (str, os.PathLike)) else self.путь!r}, '
                f'мазков {self.счётчик}' + ''.join(f'\n  {т}' for т in self.подсказки) + ')')


def _найти_журнал(запись, путь_npz):
    """М-10 (а): журнал, названный в `<.npz>.путь_журнала` — рядом с файлом (тем же относительным путём, папку можно переносить), иначе
    по полному пути. Нет ни того, ни другого — None (ошибка — словами при чтении, `Холст._путь_журнала`)."""
    if not isinstance(путь_npz, (str, os.PathLike)):
        return None
    рядом = os.path.join(os.path.dirname(os.path.abspath(путь_npz)), запись.get('рядом', ''))
    for п in (рядом, запись.get('путь')):
        if п and os.path.isfile(п):
            return os.path.normpath(п)
    return None


def _до_сохранения(путь_журнала, путь_npz, счётчик):
    """М-10 (а): байт конца строки {"saved": <этот файл>, "counter": счётчик} в журнале, если после неё в журнале есть
    ещё строки (лист писался дальше этого сохранения) — читать его надо до неё; иначе None (журнал как есть)."""
    имя = os.path.basename(os.fspath(путь_npz))
    конец, место = None, 0
    with open(путь_журнала, 'rb') as f:
        for s in f:
            место += len(s)
            if s.startswith(b'{"saved"') and b'"counter"' in s:
                try:
                    з = json.loads(s)
                except ValueError:
                    continue
                if з.get('saved') == имя and int(з.get('counter', -1)) == счётчик:
                    конец = место
    return None if конец is None or конец >= место else конец


class _Хранение:
    """Часть класса `Холст` — хранение (Рф-4.2): `сохранить` в `.npz`, путь журнала рядом с файлом (`_записать_путь_журнала`,
    `журнал_путь`)."""

    # ------------------------------------------------------------ сохранение
    def сохранить(self, путь, сверх=None):
        """Состояние холста в .npz: слои целиком (и след текучей кисти, К4), счётчик мазков, грунт, зерно.
        сверх (К3) — (словарь, массивы) того, кто пишет файл: словарь (JSON) — в мету, массивы — рядом под именами
        `x_<имя>`; так `кисть.повтор` кладёт в файл кисти и место в журнале. Тот же холст — тот же файл байт в байт.
        Ответ — `Сохранено`: путь, счётчик мазков, `подсказки` — новые с прошлой выдачи (М-2+М-4-2)."""
        self._граница()
        мета = {'ширина': self.ширина, 'высота': self.высота, 'грунт': self.грунт_srgb,
                'слои': list(self.слои), 'счётчик': self._счётчик}
        if self._повторы is not None and (self.сид or self._этап is not None or self._объект is not None):
            мета.update(сид=self.сид, этап=self._этап, объект=self._объект)
        if self.зерно is not None:
            мета.update(зерно=self.зерно, px_на_мм=self.px_на_мм)
        elif self.px_на_мм is not None:
            мета.update(px_на_мм=self.px_на_мм)
        if self.__dict__.get('_замесы'):     # М-1: палитра — с холстом (повтор с точки, `загрузить`)
            from .журнал import цвет_строки
            мета['палитра'] = [[и, цвет_строки(Краска(tuple(з), з.вид))] for и, з in self._замесы.items()]
        if self._пишет() is not None:
            self.журнал.сохранён(путь, self._счётчик)       # А-1: строка {"saved": …} — `загрузить(…, журнал=)` продолжит с неё
        п, сводка = self._п(), ''
        if п is not None:
            сводка = п.сохранён(self, путь)                          # 5б: счёт подсказок на это сохранение; граница
        if сверх is not None:
            мета['сверх'] = сверх[0]
        if self.__dict__.get('_ленты'):       # Н-3: ленты скотча — с холстом: маска, что под ней, затёк
            мета['ленты'], ленты_м = [], {}
            имена = list(self.слои)
            for j, л in enumerate(self._ленты):
                мета['ленты'].append({'имя': л.имя, 'слой': л.слой, 'высота_мм': л.высота_мм,
                                      'под': {и: sorted(поля) for и, поля in л.под.items() if и in имена}})   # слой убран — его нет
                ленты_м[f'L{j}m'] = л.маска
                ленты_м[f'L{j}z'] = л.затёк
                for и, поля in л.под.items():
                    for поле, a in (sorted(поля.items()) if и in имена else ()):
                        ленты_м[f'L{j}_{имена.index(и)}_{поле}'] = a
        массивы = {'мета': np.array(json.dumps(мета, ensure_ascii=False))}
        if self._повторы:                    # А-9: мазки, уже легшие с теми же точками в объекте
            к = np.array(sorted(self._повторы), dtype=np.uint64)
            массивы['повторы'] = np.column_stack([к, np.array([self._повторы[int(v)] for v in к], dtype=np.uint64)])
        for i, с in enumerate(self.слои.values()):
            массивы[f'c{i}'] = с.цвет
            массивы[f'a{i}'] = с.покрытие
            массивы[f'h{i}'] = с.толщина
            массивы[f'w{i}'] = с.влажность
            массивы[f's{i}'] = с.схват
            if с.пропуск is not None:
                массивы[f't{i}'] = с.пропуск
            if с.текучая is not None:
                массивы[f'l{i}'] = с.текучая
        if мета.get('ленты'):
            массивы.update(ленты_м)
        if сверх is not None:
            массивы.update((f'x_{имя}', a) for имя, a in сверх[1].items())
        ответ = Сохранено(путь, self._счётчик, [] if п is None else п.новые(), сводка)
        # как np.savez_compressed, но время записи в архив не идёт: один холст — один файл. Пишется рядом и встаёт на
        # место целиком (1г): обрыв не оставляет битого файла, а файл, на который смотрит жёсткая ссылка (точка повтора
        # под тем же `--save`), не переписывается на месте — ссылка рвётся, точка остаётся как была
        цель = os.fspath(путь) if isinstance(путь, (str, os.PathLike)) else None
        куда = путь if цель is None else f'{цель}.часть{os.getpid()}'
        try:
            with zipfile.ZipFile(куда, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as z:
                # М-9: поля сжимаются в потоках, по порядку и тем же zlib, что у zipfile, — файл тот же байт в байт
                сжатые = _по_порядку(_сжать_npy, ((a,) for a in массивы.values()), self._потоков())
                for (имя, a), готово in zip(массивы.items(), сжатые):
                    запись = zipfile.ZipInfo(имя + '.npy', date_time=(1980, 1, 1, 0, 0, 0))
                    запись.compress_type = zipfile.ZIP_DEFLATED
                    with z.open(запись, 'w', force_zip64=True) as f:
                        if not _вписать_сжатое(f, готово):
                            np.lib.format.write_array(f, np.asanyarray(a), allow_pickle=False)
            if цель is not None:
                os.replace(куда, цель)
        except BaseException:
            if цель is not None and os.path.exists(куда):
                os.remove(куда)
            raise
        self._записать_путь_журнала(путь)
        if п is not None and цель is not None:      # Св-1: сводка — файлом рядом; пустая — прежний файл рядом убирается
            рядом = цель + '.сводка.txt'
            try:
                if сводка:
                    with open(рядом, 'w', encoding='utf-8') as f:
                        f.write(сводка + '\n')
                elif os.path.exists(рядом):
                    os.remove(рядом)
            except OSError:
                pass
        return ответ

    def _записать_путь_журнала(self, путь):
        """М-10 (а): путь журнала, которым описан холст, — в файл рядом `<путь>.путь_журнала` (полный и относительно `.npz`):
        `загрузить` без `журнал=` возьмёт его для чтения. Не в сам `.npz`: тот же холст — тот же файл байт в байт, с каким
        бы журналом и где он ни писался (повтор, два процесса). Журнала нет — прежний файл рядом убирается."""
        if not isinstance(путь, (str, os.PathLike)):
            return
        рядом = os.fspath(путь) + '.путь_журнала'
        ж = self.журнал_путь
        if ж is None:
            if os.path.exists(рядом):
                os.remove(рядом)
            return
        з = {'путь': os.path.abspath(ж), 'рядом': os.path.relpath(os.path.abspath(ж), os.path.dirname(os.path.abspath(путь))),
             'счётчик': self._счётчик}
        with open(рядом + '.часть', 'w', encoding='utf-8') as f:
            json.dump(з, f, ensure_ascii=False)
        os.replace(рядом + '.часть', рядом)

    @property
    def журнал_путь(self):
        """М-10 (а): путь журнала, которым описан холст — тот, что он пишет (`журнал=`), или взятый для чтения из `.npz`
        (`загрузить` без `журнал=`, пока на холст не легло новых мазков); None — журнала нет. По нему читают
        `однообразие`, `регулярность`, `виды`, `манера`; его же — `python3 -m кисть.повтор <путь>`."""
        ж = getattr(self, 'журнал', None)
        if ж is not None:
            return ж.путь
        ч = self.__dict__.get('_журнал_чтения')
        if ч is None or ч[0] is None or ч[1] != self._счётчик:
            return None
        return ч[0]

    @classmethod
    def загрузить(cls, путь, сверх=False, журнал=None, ядра=None, подсказки=None):
        """Холст из файла `сохранить`. сверх=True (К3) — ответ (холст, словарь, массивы): что положил в файл пишущий
        (`сохранить(…, сверх=)`); словарь None — в файле этого нет. журнал (А-1) — путь журнала, с которым холст писался:
        журнал обрезается до строки {"saved": …} этого файла и пишется дальше (правка этапа 5 с `этап4.npz` — строки
        этапов 5… уходят). Без `журнал=` (М-10 (а)) — журнал из `<путь>.путь_журнала` только для чтения (`журнал_путь`). В журнале такой строки нет — ValueError. ядра, подсказки — как у `Холст(…)`; с журналом подсказки
        берут свой счёт на этом сохранении (`<журнал>.подсказки.json`)."""
        with np.load(путь) as д:
            мета = json.loads(str(д['мета']))
            поля = {}
            if 'px_на_мм' in мета:
                поля['px_на_мм'] = мета['px_на_мм']
            if 'зерно' in мета:
                поля['зерно'] = мета['зерно']
            х = cls(мета['ширина'], мета['высота'], мета['грунт'], ядра=ядра, подсказки=False if журнал is not None else подсказки, **поля)
            общая = lambda a, пусто=0.0: Плитки.из(a, пусто, общая=х._ядер != 1)   # 2в: плитками; 2б: на ядрах — в общей памяти
            х._счётчик = мета.get('счётчик', 0)
            х.сид, х._этап, х._объект = int(мета.get('сид', 0)), мета.get('этап'), мета.get('объект')
            if 'повторы' in д:
                х._повторы = {int(к): int(n) for к, n in д['повторы']}
            if мета.get('палитра'):
                х._замесы = {и: замес(и, _цвет(поля_цвета)) for и, поля_цвета in мета['палитра']}
            for i, имя in enumerate(мета['слои']):
                с = Слой.__new__(Слой)
                с.цвет = общая(д[f'c{i}'])
                с.покрытие = общая(д[f'a{i}'])
                с.толщина = общая(д[f'h{i}'])
                с.влажность = общая(д[f'w{i}'])
                с.схват = общая(np.clip(д[f's{i}'], 0.0, 1.0)) if f's{i}' in д else общая(np.zeros(с.влажность.shape, np.float32))
                с.пропуск = общая(д[f't{i}'], 1.0) if f't{i}' in д else None
                с.текучая = общая(д[f'l{i}']) if f'l{i}' in д else None
                х._слои[имя] = с
            if мета.get('ленты'):                # Н-3: ленты скотча
                from .скотч import Лента
                х._ленты = []
                for j, о in enumerate(мета['ленты']):
                    л = Лента(о['имя'], д[f'L{j}m'], о['слой'], о['высота_мм'])
                    л.затёк = np.array(д[f'L{j}z'])
                    л.под = {и: {п: np.array(д[f'L{j}_{мета["слои"].index(и)}_{п}']) for п in поля} for и, поля in о['под'].items()}
                    х._ленты.append(л)
            х._загружен_из = os.path.basename(os.fspath(путь)) if isinstance(путь, (str, os.PathLike)) else None
            if журнал is not None:
                from .журнал import Журнал
                х.журнал = Журнал(журнал, х, продолжить=(путь, х._счётчик))
                х._этап, х._объект = х.журнал.этап, х.журнал.объект
                х._рука = _рука_по_ручке(журнал)       # Рм-3: рука.json; человек и зерно — из журнала, если там есть
                if х._рука is not None:
                    х.журнал.строка({'note': 'рука', 'arm': х._рука.заголовок()})
                х._подсказки = Подсказки(х, _подсказки_включены(подсказки), журнал, новый=False)
                if х._подсказки.вкл:
                    х._подсказки.загружен(х, путь, х._счётчик)    # 5б: С3 — пуск с этого сохранения
            elif isinstance(путь, (str, os.PathLike)) and os.path.isfile(os.fspath(путь) + '.путь_журнала'):
                with open(os.fspath(путь) + '.путь_журнала', encoding='utf-8') as f:     # М-10 (а): только для чтения
                    запись = json.load(f)
                ж = _найти_журнал(запись, путь)
                х._журнал_чтения = (ж, х._счётчик, запись.get('путь'),
                                    None if ж is None else _до_сохранения(ж, путь, х._счётчик))
            if сверх:
                return х, мета.get('сверх'), {имя[2:]: д[имя] for имя in д.files if имя.startswith('x_')}
        return х
