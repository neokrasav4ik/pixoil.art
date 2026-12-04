"""Общая память процессов счёта мазков: `_общий`, `_в_общей`, `_в_общую` (Рф-2.5: из `холст.py`; там эти имена
остаются импортом)."""
import mmap
import numpy as np
from .плитки import Плитки


def _общий(форма, чем=0.0):
    """Массив float32 в общей памяти (анонимный mmap, полон нулями или `чем`): процессы счёта мазков (`ядра.py`) пишут
    в него же. Занимает память, как обычный: страницы берутся, когда в них пишут."""
    n = 4 * int(np.prod(форма))
    if n == 0:
        return np.zeros(форма, np.float32)
    a = np.frombuffer(mmap.mmap(-1, n), dtype=np.float32).reshape(форма)
    if чем:
        a[...] = чем
    return a


def _в_общей(a):
    if isinstance(a, Плитки):
        return a.общая
    while isinstance(a, np.ndarray):         # вид вида …: в конце цепочки — владелец памяти
        a = a.base
    if isinstance(a, memoryview):
        a = a.obj
    return isinstance(a, mmap.mmap)


def _в_общую(a):
    """Копия массива в общей памяти (сам он — если уже там)."""
    if isinstance(a, Плитки):
        return a if a.общая else a.своя(общая=True)
    if a is None or _в_общей(a) or a.nbytes == 0 or a.dtype != np.float32:
        return a
    н = _общий(a.shape)
    н[...] = a
    return н
