# Ф7 «Что не писать?» (шаг 7б, смены 148–150): какие целые вещи живописец мог бы оставить за картиной. Только по кнопке и только
# показать: включает находку человек.
#
# Прежний поиск судил пятно по его цвету, и лист, голова, рама картины были для него такими же вещами, как урна у стены: часть
# отличается от соседей не хуже целого. Где кончается вещь, знает сеть глубины: внутри неё сидит DINOv2, и его клетки (токены)
# одной вещи похожи между собой и не похожи на соседей. Поэтому:
#   1) фото режется на мелкие клетки по цвету; прямые тонкие вещи и пятна — сразу свои клетки;
#   2) клетка получает вид (48 главных осей токенов), цвет, глубину, класс сцены, «человек ли»;
#   3) самые похожие соседи сливаются, и так до всего кадра — три раза, с разным весом вида, цвета и глубины. Каждый узел этих
#      деревьев — вариант вещи: лист, ветка, куст — все здесь, до 2500 на фото;
#   4) у всех вариантов меряется: чем он отличается от окружения и с худшей стороны, резок ли край, цел ли он (докуда тянется
#      то же самое, если идти от него дальше), есть ли рядом такие же, что это и на чём стоит;
#   5) что из этого важно, не придумано, а выучено на фото, где вещи размечены рамками (kod/учить.py смены 148).
# Чего не предлагаем вовсе (замеры справочника, ekspert/otvet_1.md смены 148): людей и то, что к ним вплотную; вещь, которой при этом
# числе мазков и так не видно; вещь крупнее, чем «убрать» умеет закрыть фоном без заплаты.
# Сети — те же, что у анализа; смотрят ещё раз на четыре плитки кадра, крупнее: мелкая вещь на целом фото меньше одного токена.
import heapq, math
import numpy as np
import scipy.sparse as sp
from scipy import ndimage as ndi
from scipy.sparse.csgraph import connected_components
from убрать import _лаб, _ужать

ДОЛЯ = 0.6          # сторона плитки, доля кадра
ПЛИТКИ = [(x, y, x + ДОЛЯ, y + ДОЛЯ) for y in (0, 1 - ДОЛЯ) for x in (0, 1 - ДОЛЯ)]
МЕЛКО, КРУПНО = 0.012, 0.09          # вещь: не мельче этой доли длинной стороны, не больше этой доли кадра
ШАГ = 13          # сторона клетки
ДЕРЕВЬЯ = ((1.0, 0.5, 0.7), (1.6, 0.2, 0.8), (0.45, 1.0, 0.4))          # вес вида, цвета и глубины в каждом из трёх
ЛЮДИ = ('лицо', 'кожа', 'волосы', 'одежда', 'вещь при человеке', 'человек')
ЖИВЫЕ = ЛЮДИ + ('животное',)
# «на стене» и «на полу» не говорим: скатерть и стол анализ зовёт то стеной, то полом
ГДЕ = {'небо': ('в небе', 'in the sky'), 'вода': ('на воде', 'on the water'), 'постройка': ('на постройке', 'on the building'), 'дорога': ('на дороге', 'on the road'),
       'земля': ('на земле', 'on the ground'), 'трава': ('в траве', 'in the grass'), 'дерево': ('в листве', 'in the foliage'), 'скала': ('на скале', 'on the rock'), 'цветы': ('в цветах', 'among flowers')}
# классы сцены (ADE20K) по родам
РОДА = dict(человек=[13], животное=[127], растение=[5, 18, 67, 73, 30, 10], стройка=[2, 26, 49, 62, 85, 80, 1, 6, 33, 43, 41], проём=[9, 15, 59, 64, 19], картина=[23, 101], мебель=[8, 11, 16, 20, 24, 25, 31, 34, 36, 38, 40, 45, 48, 51, 57, 58, 65, 66, 70, 71, 74, 76, 98, 100, 111],
            машина=[21, 84, 81, 103, 117, 128, 77, 91, 104], знак=[44, 88, 94, 137, 124, 150, 145], мелочь=[99, 116, 109, 120, 121, 126, 136, 139, 143, 149, 42, 68, 144, 148, 132, 82, 113], свет=[37, 83, 86, 135], опора=[4, 7, 10, 14, 12, 29, 47, 53, 55, 92, 95, 27, 22, 61, 129, 110, 114, 105], небо=[3], камень=[35, 17, 69])


# ---------- поля: ответы сетей с плиток — на одной сетке кадра ----------
def _сшить(плитки, G):
    """ответы по четырём плиткам (h×w×C, в долях плитки) → сетка кадра G; к внутреннему краю плитки её вес падает."""
    gh, gw = G; y = (np.arange(gh) + 0.5) / gh; x = (np.arange(gw) + 0.5) / gw; Σ = 0; В = 0
    for (ox, oy, _, _), t in zip(ПЛИТКИ, плитки):
        h, w = t.shape[:2]; t = t.astype(np.float32); u, v = (y - oy) / ДОЛЯ, (x - ox) / ДОЛЯ
        кр = lambda a, o: np.clip(np.minimum(a / 0.15 + (9 if o == 0 else 0), (1 - a) / 0.15 + (0 if o == 0 else 9)), 0, 1) * ((a >= 0) & (a <= 1))
        в = (кр(u, oy)[:, None] * кр(v, ox)[None]).astype(np.float32); iy, ix = np.clip(u * h - 0.5, 0, h - 1), np.clip(v * w - 0.5, 0, w - 1); y0, x0 = np.floor(iy).astype(int), np.floor(ix).astype(int); y1, x1 = np.minimum(y0 + 1, h - 1), np.minimum(x0 + 1, w - 1)
        fy, fx = (iy - y0).astype(np.float32)[:, None, None], (ix - x0).astype(np.float32)[None, :, None]; r = t[y0] * (1 - fy) + t[y1] * fy; Σ = Σ + (r[:, x0] * (1 - fx) + r[:, x1] * fx) * в[..., None]; В = В + в[..., None]
    return Σ / np.maximum(В, 1e-6)


def _по_клеткам(M, поле):
    """среднее поля (сетка gh×gw×C в долях кадра) по каждой клетке."""
    h, w = M.shape; gh, gw, C = поле.shape; n = int(M.max()) + 1; Y, X = np.mgrid[0:h:2, 0:w:2]; Y, X = Y.ravel(), X.ravel(); к = M[Y, X]
    нет = np.nonzero(np.bincount(к, minlength=n) == 0)[0]
    if len(нет): _, пер = np.unique(M, return_index=True); Y, X, к = np.r_[Y, пер[нет] // w], np.r_[X, пер[нет] % w], np.r_[к, нет]
    iy, ix = np.clip((Y + 0.5) / h * gh - 0.5, 0, gh - 1), np.clip((X + 0.5) / w * gw - 0.5, 0, gw - 1); y0, x0 = iy.astype(int), ix.astype(int); y1, x1 = np.minimum(y0 + 1, gh - 1), np.minimum(x0 + 1, gw - 1); fy, fx = iy - y0, ix - x0
    W = sp.coo_matrix((np.r_[(1 - fy) * (1 - fx), (1 - fy) * fx, fy * (1 - fx), fy * fx], (np.tile(к, 4), np.r_[y0 * gw + x0, y0 * gw + x1, y1 * gw + x0, y1 * gw + x1])), shape=(n, gh * gw)).tocsr()
    return np.asarray(W @ поле.reshape(-1, C).astype(np.float64)) / np.bincount(к, minlength=n)[:, None]


# ---------- клетки ----------
def _части(L):
    """каждой связной части метки — свой номер."""
    h, w = L.shape; P = np.arange(h * w).reshape(h, w); r, d = L[:, 1:] == L[:, :-1], L[1:] == L[:-1]; i, j = np.r_[P[:, 1:][r], P[1:][d]], np.r_[P[:, :-1][r], P[:-1][d]]
    return connected_components(sp.coo_matrix((np.ones(len(i), np.int8), (i, j)), shape=(h * w, h * w)), directed=False)[1].reshape(h, w)


def _клетки(I, готовые, комп=9.0, кругов=4):
    """мелкие клетки по цвету и месту (SLIC); готовые — вещи, чью границу клетка не переходит; мельче шестой доли — к самому похожему соседу."""
    h, w = I.shape[:2]; ny, nx = max(1, round(h / ШАГ)), max(1, round(w / ШАГ)); gy, gx = np.minimum(np.arange(h) * ny // h, ny - 1), np.minimum(np.arange(w) * nx // w, nx - 1); L = gy[:, None] * nx + gx[None]; n = ny * nx; yy, xx = np.mgrid[:h, :w].astype(np.float32)
    F = np.concatenate([I, (yy * комп / ШАГ)[..., None], (xx * комп / ШАГ)[..., None]], -1).astype(np.float32); ср = lambda L: (np.stack([np.bincount(L.ravel(), F[..., c].ravel(), n) for c in range(5)], -1) / np.maximum(np.bincount(L.ravel(), minlength=n), 1)[:, None]).astype(np.float32); Ц = ср(L)
    for _ in range(кругов):
        луч = np.full((h, w), np.inf, np.float32); Lн = L.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                k = np.clip(gy + dy, 0, ny - 1)[:, None] * nx + np.clip(gx + dx, 0, nx - 1)[None]; д = F - Ц[k]; д = np.einsum('ijk,ijk->ij', д, д); м = д < луч; луч[м] = д[м]; Lн[м] = k[м]
        L = Lн; Ц = ср(L)
    M = _части(L + n * готовые.astype(np.int64))
    for _ in range(6):
        n = int(M.max()) + 1; S = np.bincount(M.ravel(), minlength=n); мел = S < ШАГ * ШАГ / 6
        if not мел.any(): break
        Ц = np.stack([np.bincount(M.ravel(), I[..., c].ravel(), n) for c in range(3)], -1) / S[:, None]; a, b = np.r_[M[:, 1:].ravel(), M[1:].ravel()], np.r_[M[:, :-1].ravel(), M[:-1].ravel()]; q = a != b; a, b = np.r_[a[q], b[q]], np.r_[b[q], a[q]]; q = мел[a]; a, b = a[q], b[q]
        о = np.lexsort((((Ц[a] - Ц[b]) ** 2).sum(1), a)); a, b = a[о], b[о]; пер = np.r_[True, a[1:] != a[:-1]]; к = np.arange(n); a, b = a[пер], b[пер]; о = (S[b] > S[a]) | ((S[b] == S[a]) & (b < a)) | ~мел[b]; к[a[о]] = b[о]
        for _ in range(8): к = к[к]
        M = np.unique(к[M], return_inverse=True)[1].reshape(h, w)
    return M


def _соседи(M):
    """пары соседних клеток и длина их общей границы."""
    n = int(M.max()) + 1; a, b = np.r_[M[:, 1:].ravel(), M[1:].ravel()].astype(np.int64), np.r_[M[:, :-1].ravel(), M[:-1].ravel()].astype(np.int64); q = a != b; a, b = a[q], b[q]; к, д = np.unique(np.minimum(a, b) * n + np.maximum(a, b), return_counts=True); return к // n, к % n, д


# ---------- деревья и варианты ----------
def _дерево(F, S, A, B):
    """сливать самых похожих соседей (расстояние черт; мелкое — охотнее) до всего кадра → слияния [(a, b)] и их высоты."""
    n = len(S); sc = n / S.sum(); X = np.zeros((2 * n, F.shape[1])); X[:n] = F; пл = np.zeros(2 * n); пл[:n] = S; со = [set() for _ in range(n)] + [None] * n; жив = bytearray([1] * n + [0] * n)
    for a, b in zip(A.tolist(), B.tolist()): со[a].add(b); со[b].add(a)
    куча = list(zip((np.sqrt(((F[A] - F[B]) ** 2).sum(1)) * (np.minimum(S[A], S[B]) * sc) ** 0.35).tolist(), A.tolist(), B.tolist())); heapq.heapify(куча); дети = []; выс = []; k = n
    while куча:
        д, a, b = heapq.heappop(куча)
        if not (жив[a] and жив[b]): continue
        жив[a] = жив[b] = 0; жив[k] = 1; пл[k] = пл[a] + пл[b]; X[k] = (X[a] * пл[a] + X[b] * пл[b]) / пл[k]; сс = со[a] | со[b]; сс.discard(a); сс.discard(b); со[k] = сс; со[a] = со[b] = None; дети.append((a, b)); выс.append(д)
        if сс:
            кл = list(сс); r = X[кл] - X[k]
            for q, e in zip(кл, (np.sqrt(np.einsum('ij,ij->i', r, r)) * (np.minimum(пл[k], пл[кл]) * sc) ** 0.35).tolist()): t = со[q]; t.discard(a); t.discard(b); t.add(k); heapq.heappush(куча, (e, k, q))
        k += 1
    return дети, np.array(выс)


def _узлы(F, S, A, B, от, до, ключи):
    """узлы одного дерева от «от» до «до» точек, что держатся дольше, чем складывались → [(клетки, ключ, насколько держится)]."""
    n = len(S); дети, выс = _дерево(F, S, A, B); m = n + len(дети); род = np.full(m, -1); пл = np.r_[S, np.zeros(len(дети))]; H = np.r_[np.zeros(n), выс]; чис = np.r_[np.ones(n, int), np.zeros(len(дети), int)]; нач = np.zeros(m, int); поз = 0; out = []
    for k, (a, b) in enumerate(дети): пл[n + k] = пл[a] + пл[b]; род[a] = род[b] = n + k; чис[n + k] = чис[a] + чис[b]
    for q in range(m - 1, -1, -1):
        if род[q] < 0: нач[q] = поз; поз += чис[q]
        if q >= n: a, b = дети[q - n]; нач[a] = нач[q]; нач[b] = нач[q] + чис[a]
    пор = np.zeros(n, int); пор[нач[:n]] = np.arange(n); К = np.r_[0.0, np.cumsum(ключи[пор])]
    for q in np.nonzero((пл >= от) & (пл <= до))[0]:
        H1 = H[род[q]] if род[q] >= 0 else H.max()
        if H1 >= 1.2 * H[q]: out.append((np.sort(пор[нач[q]:нач[q] + чис[q]]), round(float(К[нач[q] + чис[q]] - К[нач[q]]), 7), H1 - H[q], min(8.0, H1 / max(H[q], 0.05))))
    return out


def разобрать(rgb, с, основа, сколько=2500):
    """rgb — картинка карты (длинная сторона 1920); с — ответы сетей: глубина (518×518, весь кадр), предмет, токены, сцена и человек по
    плиткам; основа — среднее токена по месту плитки и главные оси → клетки, их черты и варианты вещей."""
    I = _ужать(_лаб(rgb), 2); h, w = I.shape[:2]; дл = max(h, w); готовые = np.zeros((h, w), np.int32); k = 1; прямые = []
    for л in _прямые(I, дл):
        q = _вещь_по_оси(I, л)
        if q is not None: готовые[q[0]][q[1]] = k; k += 1; прямые.append((л[0], л[1], *q))
    for sl, м in sorted(_пятна(I, дл), key=lambda q: -q[1].sum()):
        if 25 <= м.sum() < 0.03 * h * w: готовые[sl][м] = k; k += 1
    M = _клетки(I, готовые); n = int(M.max()) + 1; S = np.bincount(M.ravel(), minlength=n).astype(np.float64); A, B, L = _соседи(M); ср = lambda a: np.bincount(M.ravel(), a.ravel(), n) / S; yy, xx = np.mgrid[:h, :w]
    ц = np.stack([ср(I[..., c]) for c in range(3)], -1); т = _по_клеткам(M, _сшить([t.reshape(37, 37, -1).astype(np.float32) @ основа['оси'] - основа['место'] for t in с['токены']], (62, 62)))
    ч = []
    for q in с['человек']: q = q.astype(np.float32); q = np.exp(q - q.max(-1, keepdims=True)); ч.append(q / q.sum(-1, keepdims=True))
    ч = 1 - _по_клеткам(M, _сшить(ч, (160, 160)))[:, 0]; сц = _по_клеткам(M, np.stack([q[..., [k for k in v if k < q.shape[-1]]].sum(-1) for q in [_сшить(с['сцена'], (129, 129))] for v in РОДА.values()], -1))
    г = np.asarray(с['глубина'], np.float32); д = _по_клеткам(M, г[..., None])[:, 0]; гл = д / max(1e-3, float(np.quantile(г, 0.95) - np.quantile(г, 0.05))); ранг = (np.argsort(np.argsort(д)) + 0.5) / n
    # токен крупнее клетки и на краю вещи смешан с фоном: клетка берёт вид у соседей своего цвета
    в = np.exp(-((ц[A] - ц[B]) ** 2).sum(1) / (2 * 7.0 ** 2)); W = sp.coo_matrix((np.r_[в * S[B], в * S[A]], (np.r_[A, B], np.r_[B, A])), shape=(n, n)).tocsr() + sp.diags(S * 0.6); W = sp.diags(1 / np.asarray(W.sum(1)).ravel()) @ W
    for _ in range(3): т = W @ т
    т = т / math.sqrt(float((((т - т.mean(0)) ** 2).sum(1) * S).sum() / S.sum()))
    ключи = np.random.default_rng(1).random(n); есть = set(); У = []
    for wт, wц, wг in ДЕРЕВЬЯ:
        for у in _узлы(np.concatenate([т * wт, ц / 25 * wц, гл[:, None] * wг], 1), S, A, B, (МЕЛКО * дл) ** 2 * 1.3, КРУПНО * h * w, ключи):
            if у[1] not in есть: есть.add(у[1]); У.append(у)
    if len(У) > сколько: лу = np.sort(np.argsort([-у[2] for у in У], kind='stable')[:сколько]); У = [У[i] for i in лу]
    V = sp.csr_matrix((np.ones(sum(len(у[0]) for у in У), np.float32), np.concatenate([у[0] for у in У]) if У else np.zeros(0, int), np.r_[0, np.cumsum([len(у[0]) for у in У])].astype(int)), shape=(len(У), n))
    return dict(I=I, M=M, S=S, прямые=прямые, A=A, B=B, L=L, ц=ц, т=т, ч=ч, сц=сц, гл=гл, ранг=ранг, пр=_по_клеткам(M, с['предмет'].astype(np.float32)[..., None])[:, 0], Y=ср(yy.astype(float)), X=ср(xx.astype(float)), V=V, стойко=np.array([у[3] for у in У]))


# ---------- меры ----------
def _кв(г, d, s, v, доли):
    """взвешенные квантили d внутри групп г (0…v−1)."""
    o = np.argsort(г * (float(d.max()) + 1.0) * 1.000001 + (d - min(0.0, float(d.min()))), kind='stable') if len(d) and d.min() >= 0 else np.lexsort((d, г)); г, d, s = г[o], d[o], s[o]; Σ = np.bincount(г, s, v); нач = np.r_[0, np.cumsum(Σ)][:-1]; доля = (np.cumsum(s) - нач[г]) / np.maximum(Σ[г], 1e-9); out = []
    for q in доли: ок = np.nonzero(доля >= q - 1e-9)[0]; k = np.full(v, -1); k[г[ок][::-1]] = ок[::-1]; out.append(np.where(k >= 0, d[np.maximum(k, 0)], 0.0))
    return out


def меры(р):
    """меры сразу всех вариантов: разреженные матрицы «вариант × клетка»."""
    V, S, т, ц, гл, A, B, L = (р[k] for k in ('V', 'S', 'т', 'ц', 'гл', 'A', 'B', 'L')); v, n = V.shape; h, w = р['M'].shape; дл = max(h, w); Σ = np.asarray(V @ S); корень = lambda a: np.sqrt((a ** 2).sum(1))
    ср = lambda a: np.asarray(V @ (a * (S[:, None] if a.ndim > 1 else S))) / (Σ[:, None] if a.ndim > 1 else Σ); т0, ц0, г0 = ср(т), ср(ц), ср(гл); Y, X = р['Y'], р['X']; cy, cx = ср(Y), ср(X); rэ = np.sqrt(Σ / math.pi)
    G = (sp.coo_matrix((np.ones(2 * len(A), np.float32), (np.r_[A, B], np.r_[B, A])), shape=(n, n)) + sp.identity(n, dtype=np.float32)).tocsr()
    # окружение: 2–5 клеток вокруг, по размеру вещи
    хоп = np.clip(np.round(0.9 * rэ / ШАГ), 2, 5).astype(int); R = V.copy(); кол = []
    for k in range(1, 6):
        R = R @ G; R.data[:] = 1; свои = np.nonzero(хоп == k)[0]
        if len(свои): q = R[свои].tocoo(); кол.append((свои[q.row], q.col))
    gi, gj = np.concatenate([a for a, _ in кол]).astype(np.int64), np.concatenate([b for _, b in кол]).astype(np.int64); vc = V.tocoo(); vi, vj = vc.row.astype(np.int64), vc.col.astype(np.int64); вн = np.sort(vi * n + vj); чужой = lambda к: вн[np.minimum(np.searchsorted(вн, к), len(вн) - 1)] != к
    нр = чужой(gi * n + gj); gi, gj = gi[нр], gj[нр]; so, sv = S[gj], S[vj]; Σo = np.maximum(np.bincount(gi, so, v), 1e-9); Wо = sp.csr_matrix((so, (gi, gj)), shape=(v, n)); сро = lambda a: np.asarray(Wо @ a) / (Σo[:, None] if a.ndim > 1 else Σo)
    дт, дц, дг = корень(т[gj] - т0[gi]), корень(ц[gj] - ц0[gi]), г0[gi] - гл[gj]; внт, внц = np.sqrt(np.bincount(vi, ((т[vj] - т0[vi]) ** 2).sum(1) * sv, v) / Σ), np.sqrt(np.bincount(vi, ((ц[vj] - ц0[vi]) ** 2).sum(1) * sv, v) / Σ)
    т10, т30, т50, т80 = _кв(gi, дт, so, v, (0.1, 0.3, 0.5, 0.8)); ц10, ц30, ц50 = _кв(gi, дц, so, v, (0.1, 0.3, 0.5)); г10, г50 = _кв(gi, дг - дг.min(), so, v, (0.1, 0.5)); г10, г50 = г10 + дг.min(), г50 + дг.min()
    ks = gi * 8 + ((np.arctan2(Y[gj] - cy[gi], X[gj] - cx[gi]) + math.pi) / (2 * math.pi) * 7.999).astype(int); вс = np.bincount(ks, so, v * 8); сс = np.where(вс > 0, np.bincount(ks, (дт + дц / 30) * so, v * 8) / np.maximum(вс, 1e-9), np.nan).reshape(v, 8); сс = np.sort(сс, 1); тo, цo = сро(т), сро(ц)
    фт, фц = np.sqrt(np.bincount(gi, ((т[gj] - тo[gi]) ** 2).sum(1) * so, v) / Σo), np.sqrt(np.bincount(gi, ((ц[gj] - цo[gi]) ** 2).sum(1) * so, v) / Σo)
    # край: перепад через границу, взвешенный её длиной
    i_, j_, l_ = np.r_[A, B], np.r_[B, A], np.r_[L, L].astype(float); о = np.argsort(i_, kind='stable'); i_, j_, l_ = i_[о], j_[о], l_[о]; п0 = np.searchsorted(i_, np.arange(n + 1)); сч = п0[vj + 1] - п0[vj]; ii, ив = np.repeat(vi, сч), np.repeat(vj, сч); поз = np.repeat(п0[vj] - np.r_[0, np.cumsum(сч)[:-1]], сч) + np.arange(int(сч.sum())); jj, ll = j_[поз], l_[поз]
    нр = чужой(ii * n + jj); ii, ив, jj, ll = ii[нр], ив[нр], jj[нр], ll[нр]; пер = np.bincount(ii, ll, v); к20ц, к50ц = _кв(ii, корень(ц[ив] - ц[jj]), ll, v, (0.2, 0.5)); к20т, к50т = _кв(ii, корень(т[ив] - т[jj]), ll, v, (0.2, 0.5))
    # целое: от куска по соседям, пока вид ближе к нему, чем к дальнему окружению, — какая доля найденного сам кусок
    Rб = 1.6 * np.maximum(60.0, 3.5 * rэ); бл = []
    for a in range(0, v, 256): i, j = np.nonzero((Y[None] - cy[a:a + 256, None]) ** 2 + (X[None] - cx[a:a + 256, None]) ** 2 < Rб[a:a + 256, None] ** 2); бл.append((i + a, j))
    бi, бj = np.concatenate([a for a, _ in бл]), np.concatenate([b for _, b in бл]); dт, dц = корень(т[бj] - т0[бi]), корень(ц[бj] - ц0[бi]); дал = np.maximum(_кв(бi, dт, S[бj], v, (0.7,))[0] - внт, 0); цел, повт = [], []
    for q in (0.35, 0.55):
        ок = dт < (внт + q * дал)[бi]; O = sp.csr_matrix((np.ones(int(ок.sum()), np.float32), (бi[ок], бj[ок])), shape=(v, n)); повт.append(Σ / np.maximum(np.asarray(O @ S), Σ)); W = V.copy()
        for _ in range(12):
            W2 = ((W @ G).multiply(O) + V).tocsr(); W2.data[:] = 1; стой = W2.nnz == W.nnz; W = W2
            if стой: break
        цел.append(Σ / np.asarray(W @ S))
    ок = (dт < (внт + 0.35 * дал)[бi]) & (dц < 14); так = np.bincount(бi[ок], S[бj][ок], v) / Σ
    y0, y1, x0, x1 = np.full(v, 1e9), np.zeros(v), np.full(v, 1e9), np.zeros(v); np.minimum.at(y0, vi, Y[vj]); np.maximum.at(y1, vi, Y[vj]); np.minimum.at(x0, vi, X[vj]); np.maximum.at(x1, vi, X[vj]); вы, ши = y1 - y0 + ШАГ, x1 - x0 + ШАГ
    M = р['M']; рам = np.bincount(np.r_[M[0], M[-1], M[:, 0], M[:, -1]], minlength=n).astype(float); з = lambda a: np.nan_to_num(a, nan=0.0)
    return dict(площадь=Σ / (h * w), стойко=р['стойко'], т10=т10, т30=т30, т50=т50, т80=т80, ц10=ц10, ц30=ц30, ц50=ц50, г10=г10, г50=г50, внт=внт, внц=внц, сек1=з(сс[:, 0]), сек2=з(сс[:, :2].mean(1)), сек4=з(сс[:, :4].mean(1)), фт=фт, фц=фц, к20ц=к20ц, к50ц=к50ц, к20т=к20т, к50т=к50т, цел1=цел[0], цел2=цел[1], повт1=повт[0], повт2=повт[1], так=так,
                рамка=np.asarray(V @ рам) / np.sqrt(Σ), пер=пер / np.sqrt(Σ), плотно=Σ / (вы * ши), вытянут=np.maximum(вы, ши) / np.minimum(вы, ши), стоя=вы / (вы + ши), cy=cy / h, cx=cx / w, выс=вы / дл, шир=ши / дл, чел=ср(р['ч']), чело=сро(р['ч']), пр=ср(р['пр']), про=сро(р['пр']), ранг=ср(р['ранг']), ранго=сро(р['ранг']),
                сц=ср(р['сц']), сцо=сро(р['сц']), т=т0, то=тo, ц=ц0, цо=цo, рам_ящ=np.stack([x0 - 6, y0 - 6, x1 + 6, y1 + 6], 1) / np.array([w, h, w, h]))


# ---------- готовые вещи: пятна и прямые ----------
def _пятна(I, дл):
    """пятна, что выбиваются из местного цвета, на трёх масштабах → [(окно, маска)]; широкая округа считается на мелком снимке."""
    h, w = I.shape[:2]; гл = lambda a, s: ndi.gaussian_filter(a, s, mode='nearest', truncate=3.0); out = []
    for s, кр in ((дл / 110.0, 1), (дл / 45.0, 2), (дл / 20.0, 4)):
        J = I if кр == 1 else _ужать(I, кр); s = s / кр; вес = np.ones(J.shape[:2], np.float32)
        for _ in range(4):          # местный цвет без самого пятна: точки, что выбиваются, выходят из среднего
            Σ = np.maximum(гл(вес, s), 0.02); B = np.stack([гл(J[..., c] * вес, s) for c in range(3)], -1) / Σ[..., None]; r = np.sqrt(((J - B) ** 2).sum(-1)); σ = np.sqrt(гл(r * r * вес, s) / Σ); вес = (r < 2.5 * np.maximum(σ, 1.0)).astype(np.float32)
        if кр > 1:
            вв = lambda a: ndi.zoom(a, кр, order=1, mode='nearest', grid_mode=True)[:h, :w]; B, σ = np.stack([вв(B[..., c]) for c in range(3)], -1), вв(σ); r = np.sqrt(((I - B) ** 2).sum(-1))
        мет, n = ndi.label(ndi.binary_closing((r > 3.0 * np.maximum(σ, 1.5)) & (r > 9.0), np.ones((3, 3), bool), iterations=2), np.ones((3, 3), bool))
        for i, sl in enumerate(ndi.find_objects(мет), 1): out.append((sl, мет[sl] == i))
    return out


def _сдвиг(A, dy, dx):
    """A, сдвинутая на целые клетки; за краем — край."""
    h, w = A.shape[:2]; return A[np.clip(np.arange(h) + dy, 0, h - 1)[:, None], np.clip(np.arange(w) + dx, 0, w - 1)[None]]


def _прямые(I, дл):
    """длинные прямые тонкие вещи (столб, провод, рукоять): поперёк — другой цвет, чем по обе стороны, а стороны между собой
    схожи. Отклик копится вдоль линии в 16 направлениях; держаться должна каждая четверть её длины (≥ дл/12), а не середина за всех.
    Толстое ищется на вдвое более мелком снимке."""
    out = []
    for т, кр in ((1.5, 1), (3.0, 2), (6.0, 2)):
        J = I if кр == 1 else _ужать(I, кр); h, w = J.shape[:2]; т_ = т / кр; L = max(10, int(дл / 12 / кр)); Jт = np.stack([ndi.gaussian_filter(J[..., c], 0.35 * т_) for c in range(3)], -1).astype(np.float32); карта = np.zeros((h, w), np.float32); угол = np.zeros((h, w), np.int8); t = np.linspace(-L / 2, L / 2, 16)
        for k in range(16):
            θ = math.pi * k / 16; dy, dx = int(round(math.cos(θ) * (т_ + 1.5))), int(round(-math.sin(θ) * (т_ + 1.5))); a, b = _сдвиг(Jт, dy, dx), _сдвиг(Jт, -dy, -dx)
            д = np.sqrt(np.minimum(((Jт - a) ** 2).sum(-1), ((Jт - b) ** 2).sum(-1))) - 0.7 * np.sqrt(((a - b) ** 2).sum(-1)); д = np.pad(np.clip(д, 0.0, 14.0), L); ч = []
            for j in range(4): ч.append(sum(д[L + int(round(q * math.sin(θ))):L + int(round(q * math.sin(θ))) + h, L + int(round(q * math.cos(θ))):L + int(round(q * math.cos(θ))) + w] for q in t[4 * j:4 * j + 4]) / 4.0)
            Σ = np.min(ч, 0); лучше = Σ > карта; карта[лучше] = Σ[лучше]; угол[лучше] = k
        мет, n = ndi.label(карта > 5.0, np.ones((3, 3), bool))
        for i, sl in enumerate(ndi.find_objects(мет), 1):
            м = мет[sl] == i; yy, xx = np.nonzero(м); дл_ = math.hypot(np.ptp(yy), np.ptp(xx)) + 1
            if дл_ < 0.7 * L: continue
            P = np.stack([xx + sl[1].start, yy + sl[0].start], 1).astype(float); вес = карта[sl][м]; ц = np.average(P, 0, вес); e = np.linalg.svd((P - ц) * np.sqrt(вес)[:, None], full_matrices=False)[2][0]; s = (P - ц) @ e; поп = np.abs((P - ц) @ np.array([-e[1], e[0]]))
            if np.quantile(поп, 0.9) > 2.5 * т_ + 0.03 * дл_: continue          # не прямая: ветка, контур, рисунок
            out.append((ц * кр, e, кр * (float(np.quantile(s, 0.01)) - 0.3 * L), кр * (float(np.quantile(s, 0.99)) + 0.3 * L), т))
    return out


def _вещь_по_оси(I, линия):
    """прямая вещь целиком: вдоль оси, пока держится её цвет → (окно, маска) или None."""
    ц, e, a, b, т = линия; h, w = I.shape[:2]; n = np.array([-e[1], e[0]]); д0 = b - a; s0, s1 = a, b; s = np.arange(a - 1.2 * д0, b + 1.2 * д0, 1.0); u = np.arange(-4 * т - 3, 4 * т + 4, 1.0)
    X = ц[0] + s[:, None] * e[0] + u[None] * n[0]; Y = ц[1] + s[:, None] * e[1] + u[None] * n[1]; вн = (X >= 0) & (X < w - 1) & (Y >= 0) & (Y < h - 1)
    V = np.stack([ndi.map_coordinates(I[..., c], [Y, X], order=1, mode='nearest') for c in range(3)], -1); сер = np.abs(u) <= max(1.0, 0.6 * т); бок = np.abs(u) >= 2.2 * т + 1.5
    Vс = np.median(V[:, сер], 1); Vл, Vп = np.median(V[:, бок & (u < 0)], 1), np.median(V[:, бок & (u > 0)], 1); д = np.minimum(np.sqrt(((Vс - Vл) ** 2).sum(1)), np.sqrt(((Vс - Vп) ** 2).sum(1))); д = ndi.median_filter(д, 9); есть = (д > 4.0) & вн[:, len(u) // 2]; свой = есть & (s >= s0) & (s < s1)
    if not свой.any(): return None
    ц_ = np.median(Vс[свой], 0); похож = np.sqrt(((Vс - ц_) ** 2).sum(1)) < 16.0; есть = (есть & (похож | свой)) | ((д > 2.0) & похож & вн[:, len(u) // 2])          # где фон сзади сменился и вещь на нём видна слабее, она всё та же вещь: столб идёт от неба до земли
    есть = ndi.binary_closing(np.pad(есть, 12), iterations=8)[12:-12]; лб, m = ndi.label(есть)
    if not m: return None
    k = int(np.bincount(лб[свой], minlength=m + 1)[1:].argmax()) + 1; g = np.nonzero(лб == k)[0]
    фон = 0.5 * (Vл + Vп)[:, None]; ближе = (((V - Vс[:, None]) ** 2).sum(-1) < ((V - фон) ** 2).sum(-1)); ближе[:, np.abs(u) > 2.5 * т + 1] = False; ближе &= вн; ближе[[q for q in range(len(s)) if лб[q] != k]] = False
    if ближе.sum() < 0.5 * len(g): return None
    М = np.zeros((h, w), bool); М[np.round(Y[ближе]).astype(int), np.round(X[ближе]).astype(int)] = True; М = ndi.binary_closing(np.pad(М, 2), np.ones((3, 3), bool))[2:-2, 2:-2]; ys, xs = np.nonzero(М)
    if not len(ys): return None
    sl = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; return sl, М[sl]


# ---------- отбор: выучен на размеченных фото ----------
_ЛОГ = ('площадь', 'стойко', 'т10', 'т30', 'т50', 'т80', 'внт', 'внц', 'сек1', 'сек2', 'сек4', 'фт', 'фц', 'к20т', 'к50т', 'ц10', 'ц30', 'ц50', 'к20ц', 'к50ц', 'так', 'пер', 'вытянут', 'выс', 'шир')
_ПРЯМО = ('г10', 'г50', 'цел1', 'цел2', 'повт1', 'повт2', 'рамка', 'плотно', 'стоя', 'cy', 'cx', 'чел', 'чело', 'пр', 'про', 'ранг', 'ранго')
_МАЛО = {'площадь': 1e-3, 'выс': 1e-3, 'шир': 1e-3, 'внц': 1.0, 'фц': 1.0, 'к20ц': 1.0, 'к50ц': 1.0, 'ц10': 1.0, 'ц30': 1.0, 'ц50': 1.0}


def иксы(m):
    """меры вариантов → черты для отбора (строка на вариант)."""
    э = lambda a, b, о=0.05: np.log((m[a] + о) / (m[b] + о)); с = lambda a: np.sqrt(np.clip(a, 0, 1))
    к = [np.log(np.maximum(m[k], 0) + _МАЛО.get(k, 0.05)) for k in _ЛОГ] + [m[k] for k in _ПРЯМО]
    к += [э('т10', 'внт'), э('т30', 'внт'), э('т30', 'фт'), э('ц30', 'внц', 1.0), э('ц30', 'фц', 1.0), m['ранг'] - m['ранго'], m['пр'] - m['про'], m['чел'] - m['чело'], np.abs(m['cx'] - 0.5), np.minimum(m['рамка'], 0.2)]
    return np.concatenate([np.stack(к, 1), с(m['сц']), с(m['сцо']), m['ц'] / 30, m['цо'] / 30, (m['ц'] - m['цо']) / 30, m['т'] * 3, m['то'] * 3], 1).astype(np.float32)


def судить(X, с):
    """черты → насколько вариант похож на вещь, которую можно не писать (0…1): среднее нескольких малых сетей."""
    X = np.clip((X - с['среднее']) / с['разброс'], -5, 5); return 1.0 / (1.0 + np.exp(-np.mean([np.tanh(X @ W + b) @ v + X @ u + c for W, b, v, u, c in zip(с['W'], с['b'], с['v'], с['u'], с['c'])], 0)))


ПОРОГ = 0.85
ВИДНО = ((60, 300, 1000, 3000), (0.08, 0.025, 0.012, 0.008))          # с какого размера (√площади, доля длинной стороны) видна хотя бы каждая пятая вещь при стольких мазках
ЧЕЛОВЕК = 0.45          # выше — находка сама человек (смена 153: люди целиком от 0,55 и группа на пляже 0,47; вещи до 0,43; из 400 находок зря уходят две)
ЗАКРОЕМ, ЗАКРОЕМ_ПЁСТРО = 0.16, 0.05          # крупнее «убрать» оставляет заплату: на спокойном и на пёстром (листва, камни)


def _пёстро(I, М):
    """мелкая пестрота вокруг места, ΔE на масштабе кисти."""
    к = ndi.binary_dilation(М, iterations=14) & ~ndi.binary_dilation(М, iterations=3)
    if not к.any(): return 0.0
    ys, xs = np.nonzero(к); о = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; J = I[о]; return float(np.sqrt(((J - np.stack([ndi.gaussian_filter(J[..., c], 5.0) for c in range(3)], -1)) ** 2).sum(-1)[к[о]].mean()))


def похож_на_человека(р, данные):
    """доля «человек» в клетках: сеть сцены и вид клетки пополам. Мелкую фигуру сеть «человек» и карта не видят, сеть сцены видит, но
    находит людей и в тёмных вещах; вид (токены) таких вещей на людей не похож. Чему токены учились: крупные люди, где обе сети согласны."""
    W = данные['человек']; return 0.5 * р['сц'][:, 0] + 0.5 / (1.0 + np.exp(-(р['т'] @ W[:-1] + W[-1])))


def выбрать(р, m, p, бюджет=300, люди=None, порог=ПОРОГ, сколько=5, фигура=0.0):
    """варианты по силе → [(клетки, сила)]: целые, видимые, закрываемые, не у людей. Две соседние находки вплотную — куски одной вещи:
    сливаются в одну. люди — доля человека в клетках по карте, фигура — по сети
    сцены и виду (похож_на_человека)."""
    h, w = р['M'].shape; дл = max(h, w); разм = np.sqrt(m['площадь'] * h * w) / дл; мин = float(np.exp(np.interp(math.log(max(1, бюджет)), np.log(ВИДНО[0]), np.log(ВИДНО[1])))); V, S = р['V'], р['S']; n = V.shape[1]
    чел = (р['ч'] > 0.5) if люди is None else (р['ч'] > 0.5) | (люди > 0.3); А, Б, L = р['A'], р['B'], р['L'].astype(float); out = []
    def годна(вн):
        пл = S * вн; r = math.sqrt(пл.sum()) / дл; гр = вн[А] != вн[Б]; сосед = np.where(вн[А], Б, А)[гр]
        if (пл * фигура).sum() > ЧЕЛОВЕК * пл.sum(): return False          # сама человек, пусть и мелкий
        if r > ЗАКРОЕМ or (пл * чел).sum() > 0.05 * пл.sum() or (L[гр] * чел[сосед]).sum() > 0.2 * L[гр].sum(): return False          # при человеке: держит, надето, стоит вплотную
        return r <= ЗАКРОЕМ_ПЁСТРО or _пёстро(р['I'], вн[р['M']]) <= 6.0
    def вплотную(а, б):
        гр = (а[А] & б[Б]) | (а[Б] & б[А]); края = [L[q[А] != q[Б]].sum() for q in (а, б)]; return L[гр].sum() > 0.12 * min(края)
    for i in np.argsort(-p, kind='stable')[:400]:
        if p[i] < порог: break
        if разм[i] < мин or (бюджет < 1000 and m['ц50'][i] < 18): continue
        вн = np.zeros(n, bool); вн[V.indices[V.indptr[i]:V.indptr[i + 1]]] = True
        if any((S * (вн & q)).sum() > 0.1 * (S * вн).sum() for q, _ in out) or not годна(вн): continue
        рядом = [k for k, (q, _) in enumerate(out) if вплотную(вн, q)]
        if рядом:
            k = рядом[0]; вместе = out[k][0] | вн
            if (S * (вн & (р['сц'][:, 0] > 0.5))).sum() <= 0.05 * (S * вн).sum() and годна(вместе): out[k] = (вместе, out[k][1])          # кусок, где сцена видит человека, к вещи не приклеивать
        elif len(out) < сколько: out.append((вн & ~np.any([q for q, _ in out], 0) if out else вн, float(p[i])))
    return out


ЧЕЛОВЕК_ОТ = 10          # точек карты: мельче — не фигура, а край клетки
СОТРЁТ = 0.03          # №175: столько человека рядом «убрать» может задеть каймой; больше — вещь не предлагают
НА_ЧЕЛОВЕКЕ = (0.06, 0.15)          # №177: вещь касается человека такой долей края и меньше такой доли его самого — она на нём (обувь, шапка, сумка)


def _с_опорой(М, прямые):
    """№173 (смена 158): вещь берут вместе с тем, на чём она стоит. Голова фонаря — одна вещь для сети и цвета, столб под ней — другая,
    и «убрать» оставляло столб без фонаря. Прямая стойка, которая начинается у нижнего края вещи и идёт вниз, — её часть. (Продолжение
    провода по его же линии пробовали: за деревом цеплялись ветки.)"""
    h, w = М.shape; ys, xs = np.nonzero(М); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max(); вс, шс = y1 - y0 + 1, x1 - x0 + 1; out = М.copy(); рядом = ndi.binary_dilation(М, iterations=max(3, int(0.012 * max(h, w))))
    for цл, ел, sl, м in прямые:
        if (м & М[sl]).sum() > 0.6 * м.sum() or not (м & рядом[sl]).any(): continue
        yy, xx = np.nonzero(м); yy = yy + sl[0].start; xx = xx + sl[1].start; дл = math.hypot(np.ptp(yy), np.ptp(xx)) + 1
        стойка = abs(ел[1]) > 0.93 and yy.max() > y1 + 0.35 * вс and yy.min() > y0 + 0.3 * вс and x0 + 0.1 * шс <= xx[yy <= yy.min() + 3].mean() <= x1 - 0.1 * шс and дл < 8 * вс
        if стойка:          # столб за машиной сливался с её тёмным стеклом: берётся только ширина самого столба
            поп = np.abs((xx - цл[0]) * -ел[1] + (yy - цл[1]) * ел[0]); у = поп <= 1.5 * np.median(поп) + 2.0; out[yy[у], xx[у]] = True
    return out


def _сотрёт_человека(М, чел, обл, лица):
    """№175 (смена 157; справочник 153, otvet_1): «убрать» пишет заново не только саму вещь, но и область анализатора, которая в ней
    почти вся, и кайму вокруг, — мелкий человек рядом уходил целиком (2 случая из 12 на просвете до 32 px). Здесь то же место
    (убрать.py, `место_предмета`) считается до предложения: задевает человека вне самой вещи — вещь не предлагается."""
    from убрать import место_предмета
    место = место_предмета(М, обл, max(2.0, 0.006 * max(М.shape)), None, лица) & ~М
    мт, n = ndi.label(ndi.binary_dilation(чел, iterations=2) & ~М); тело = np.bincount(мт[чел & ~М], minlength=n + 1) >= ЧЕЛОВЕК_ОТ; мт = np.where(тело[мт], мт, 0)          # смена 158: каёмка и обрывок в десяток точек — не человек (так пропадали пожарный кран и вывеска)
    if not (место & (мт > 0)).any(): return False
    всё = np.bincount(мт.ravel(), minlength=n + 1)
    к = ndi.binary_dilation(М, iterations=2) & ~М; кас = np.bincount(мт[к], minlength=n + 1)[1:]          # №177: кроссовок на ноге — «убрать» оставит человека без ступни
    if ((кас > НА_ЧЕЛОВЕКЕ[0] * к.sum()) & (М.sum() < НА_ЧЕЛОВЕКЕ[1] * всё[1:])).any(): return True
    съест = np.bincount(мт[место], minlength=n + 1); return bool((съест[1:] > СОТРЁТ * всё[1:]).any())


def предложить(rgb, с, данные, карта=None, бюджет=300, порог=ПОРОГ):
    """→ [dict(место=bool h×w (половина картинки карты), слова, слова_en, сила)], сильные первыми; нечего — пусто. данные — вещи.npz."""
    р = разобрать(rgb, с, данные)
    if not р['V'].shape[0]: return []
    m = меры(р); p = судить(иксы(m), данные); M = р['M']; h, w = M.shape; обл, мат, люди = None, {}, None
    if карта is not None:
        обл = карта['области_растр'][::2, ::2][:h, :w]; мат = {int(о['id']): о.get('материал') for о in карта['области']}; ж = np.isin(обл, [i for i, q in мат.items() if q in ЖИВЫЕ])
        for л in карта.get('лица') or []: x0, y0, x1, y1 = [int(v / 2) for v in л['рамка']]; ж[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = True
        люди = np.bincount(M.ravel(), ж.ravel(), len(р['S'])) / р['S']
    out = []
    фиг = похож_на_человека(р, данные); чел = ((р['ч'] > 0.6) | (фиг > ЧЕЛОВЕК) | (люди > 0.3 if люди is not None else False))[M]
    лица = [dict(л, рамка=[float(v) / 2 for v in л['рамка']]) for л in (карта or {}).get('лица') or []]
    for вн, сила in выбрать(р, m, p, бюджет, люди, порог, фигура=фиг):
        М = ndi.binary_fill_holes(np.pad(ndi.binary_closing(np.pad(вн[M], 3), iterations=2)[3:-3, 3:-3] | вн[M], 1))[1:-1, 1:-1]
        С = _с_опорой(М, р['прямые'])
        if math.sqrt(С.sum()) / max(h, w) <= ЗАКРОЕМ and not (С & чел).any(): М = С
        if обл is not None and _сотрёт_человека(М, чел, обл, лица): continue
        out.append(dict(место=М, сила=round(сила, 2), **_слова(М, р['I'], обл, мат)))
    return _разные(out)


# ---------- слова: какая вещь и где ----------
ЦВЕТ = ((('тёмное', 'dark'), lambda L, C, t: L < 32 and C < 18), (('светлое', 'light'), lambda L, C, t: L > 72 and C < 18), (('серое', 'grey'), lambda L, C, t: C < 18), (('красное', 'red'), lambda L, C, t: t < 45 or t >= 340), (('жёлтое', 'yellow'), lambda L, C, t: 75 <= t < 115 and L > 55),
        (('коричневое', 'brown'), lambda L, C, t: 45 <= t < 115 and L < 55), (('рыжее', 'orange'), lambda L, C, t: 45 <= t < 75), (('зелёное', 'green'), lambda L, C, t: 115 <= t < 190), (('синее', 'blue'), lambda L, C, t: 190 <= t < 300), (('лиловое', 'purple'), lambda L, C, t: True))



def _слова(М, I, обл, мат):
    """цвет, вид, на чём и в какой части кадра: что это за вещь, художник не знает и не выдумывает."""
    h, w = М.shape; yy, xx = np.nonzero(М); L, a, b = np.median(I[М], 0); C, t = math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360; цв = next(с for с, п in ЦВЕТ if п(L, C, t)); y, x = yy.mean() / h, xx.mean() / w; где = ('', '')
    if обл is not None:
        о = np.s_[max(0, yy.min() - 8):yy.max() + 9, max(0, xx.min() - 8):xx.max() + 9]; к = ndi.binary_dilation(М[о], iterations=6) & ~М[о]
        if к.any(): где = ГДЕ.get(мат.get(int(np.bincount(обл[о][к].astype(np.int64)).argmax())), ('', ''))
    выс, шир = np.ptp(yy) + 1, np.ptp(xx) + 1; вид = ('стойка', 'upright') if выс > 4 * шир else ('полоса', 'strip') if шир > 4 * выс else ('вещь', 'thing')
    ж = lambda s: s[:-2] + ('яя' if s == 'синее' else 'ая'); стор = ('слева', 'left') if x < 0.36 else ('справа', 'right') if x > 0.64 else ('посередине', 'centre'); вс = ('вверху', 'top') if y < 0.33 else ('внизу', 'bottom') if y > 0.67 else ('', '')
    return dict(слова=' '.join(s for s in (ж(цв[0]), вид[0], где[0], стор[0], вс[0]) if s), слова_en=' '.join(s for s in (цв[1], вид[1], где[1] + ',' if где[1] else '', вс[1], стор[1]) if s), центр=(y * h, x * w))


def _разные(сп):
    """одинаковых имён не давать: двум — кто левее или выше, трём и больше — номера слева направо."""
    for имя in {q['слова'] for q in сп}:
        св = [q for q in сп if q['слова'] == имя]
        if len(св) == 2:
            k = int(abs(св[0]['центр'][1] - св[1]['центр'][1]) >= abs(св[0]['центр'][0] - св[1]['центр'][0])); св.sort(key=lambda q: q['центр'][k])
            for q, (а, э) in zip(св, ((('выше', 'upper'), ('ниже', 'lower')), (('левее', 'further left'), ('правее', 'further right')))[k]): q['слова'] += ', ' + а; q['слова_en'] += ', ' + э
        elif len(св) > 2:
            for n, q in enumerate(sorted(св, key=lambda q: q['центр'][1]), 1): q['слова'] += f' ({n})'; q['слова_en'] += f' ({n})'
    return сп
