# pixoil.art, смена 3 «Раскладыватель»: произвольная картинка → сетка клеток с палитрой + план для письма.
# Только numpy + scipy + pillow (работает в Pyodide). Запуск: python3 раскладка.py <картинка> [N] [K] [каталог]
#
# Ход: вход (любой размер и пропорции; N — клеток по длинной стороне) → поиск зеркальной оси → рабочий растр → сглаживание с сохранением краёв →
# веса деталей → палитра (взвешенный k-средних в OKLab) → фаза сетки → разметка клеток (голоса + связность +
# зеркальные пары) → чистка по правилам пиксель-арта → свет по форме для плоских областей → фигура/фон,
# острова, направления, важность, края → файлы.
import numpy as np, json, sys, os
from PIL import Image
from scipy import ndimage as ndi

S = 8                                    # рабочих пикселей на клетку (смена 6: 8 или 4 — выбрать_S)
def выбрать_S(N, h, w):
    """8 рабочих пикселей на клетку до N 128, дальше 4 (растр 4·N: при N 400 — 1600 px, как вход сайта).
    Замер (улица, N 256): S 4 против 8 — ошибка схем та же или меньше (0,1107 против 0,1126), процессор 3,7 с против 14,1 с."""
    return 8 if N <= 128 else 4      # замер: N 192 с S 4 — 2,2–2,5 с процессора против 9–11 с при S 8

def ближайшая(lab, C, кус=1 << 18):
    """argmin расстояний пиксель → краска кусками (память O(кус·K), а не O(пикселей·K))."""
    X = lab.reshape(-1, 3); вых = np.empty(len(X), np.int32)
    for i in range(0, len(X), кус): вых[i:i + кус] = расстояния(X[i:i + кус], C).argmin(1)
    return вых
КРЕСТ = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
ВСЕ8 = np.ones((3, 3), bool)

# ---------- цвет ----------
def в_oklab(rgb):
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    l = 0.4122214708 * c[..., 0] + 0.5363325363 * c[..., 1] + 0.0514459929 * c[..., 2]
    m = 0.2119034982 * c[..., 0] + 0.6806995451 * c[..., 1] + 0.1073969566 * c[..., 2]
    s = 0.0883024619 * c[..., 0] + 0.2817188376 * c[..., 1] + 0.6299787005 * c[..., 2]
    l, m, s = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    return np.stack([0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
                     1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
                     0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s], -1)

def из_oklab(lab):
    lab = np.asarray(lab, float)
    l = lab[..., 0] + 0.3963377774 * lab[..., 1] + 0.2158037573 * lab[..., 2]
    m = lab[..., 0] - 0.1055613458 * lab[..., 1] - 0.0638541728 * lab[..., 2]
    s = lab[..., 0] - 0.0894841775 * lab[..., 1] - 1.2914855480 * lab[..., 2]
    l, m, s = l ** 3, m ** 3, s ** 3
    c = np.stack([4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
                  -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
                  -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s], -1)
    c = np.clip(c, 0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    return np.clip(np.round(c * 255), 0, 255).astype(np.uint8)

# ---------- вход ----------
def загрузить(путь, подложка=None):
    """RGB-массив и маска прозрачности (True — непрозрачно). Прозрачное кладётся на подложку."""
    im = Image.open(путь)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA'); a = np.asarray(im, float)
        альфа = a[..., 3] / 255.0
        if подложка is None:
            # подложка — средний цвет непрозрачного края, приглушённый: фон не должен спорить с фигурой
            подложка = (128, 128, 128)
        rgb = a[..., :3] * альфа[..., None] + np.array(подложка, float) * (1 - альфа[..., None])
        return rgb, альфа
    return np.asarray(im.convert('RGB'), float), None

def по_фигуре(rgb, альфа, N, поле=2.0):
    """Если у картинки ровный фон (или прозрачность), кадр подрезается по фигуре с полем в полторы клетки:
    клетки тратятся на предмет, а не на пустой фон. Возвращает rgb, альфу и сдвиг (x0, y0)."""
    h, w = rgb.shape[:2]
    if альфа is not None and (альфа < 0.5).any(): м = альфа > 0.5
    else:
        рам = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]); ф = np.median(рам, 0)
        if np.abs(рам - ф).max(1).mean() > 6: return rgb, альфа, (0, 0)          # фон не ровный
        м = np.abs(rgb - ф).max(-1) > 24
    if not м.any(): return rgb, альфа, (0, 0)
    ys, xs = np.nonzero(м.any(1))[0], np.nonzero(м.any(0))[0]
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    п = int(np.ceil(поле * max(y1 - y0, x1 - x0) / max(4, N - 2 * поле)))
    y0, y1, x0, x1 = max(0, y0 - п), min(h, y1 + п), max(0, x0 - п), min(w, x1 + п)
    if (y1 - y0) * (x1 - x0) > 0.92 * h * w: return rgb, альфа, (0, 0)
    return rgb[y0:y1, x0:x1], (None if альфа is None else альфа[y0:y1, x0:x1]), (x0, y0)

def размер_сетки(h, w, N):
    """Клеток по высоте и ширине: N по длинной стороне, по короткой — по пропорции (не меньше 4)."""
    if w >= h: return max(4, int(round(N * h / w))), N
    return N, max(4, int(round(N * w / h)))

def кадр(rgb, альфа, N, ось_x=None):
    """Подрезает картинку до точной пропорции сетки (теряется меньше полклетки с краёв).
    ось_x (пиксели) — зеркальная ось: кадр берётся симметрично вокруг неё. Возвращает кадр, альфу, (x0, y0), (H, W)."""
    h, w = rgb.shape[:2]; x0 = 0
    if ось_x is not None:
        пол = int(min(ось_x, w - ось_x)); x0 = int(round(ось_x - пол)); w2 = 2 * пол
        rgb = rgb[:, x0:x0 + w2]; альфа = None if альфа is None else альфа[:, x0:x0 + w2]; w = w2
    H, W = размер_сетки(h, w, N)
    кл = min(h / H, w / W); h2, w2 = int(round(кл * H)), int(round(кл * W))
    y1, x1 = (h - h2) // 2, (w - w2) // 2
    return (rgb[y1:y1 + h2, x1:x1 + w2], None if альфа is None else альфа[y1:y1 + h2, x1:x1 + w2], (x0 + x1, y1), (H, W))

# ---------- утолщение тонких деталей перед разбиением на клетки ----------
# Идея взята из PixelOE (KohakuBlueleaf, Apache-2.0, «contrast-aware outline expansion»): на светлом поле расширяется
# тёмная деталь, на тёмном — светлая, чтобы линия тоньше клетки не растворилась в среднем цвете. Переписано на scipy.
def утолстить(rgb, t=1):
    y = в_oklab(rgb)[..., 0]
    h_, w_ = y.shape; q = 4                                      # медиана округи — на растре вчетверо мельче (в 16 раз быстрее, итог тот же на глаз)
    if h_ % q == 0 and w_ % q == 0:
        ср = ndi.median_filter(y.reshape(h_ // q, q, w_ // q, q).mean((1, 3)), 2 * S // q, mode='nearest'); ср = np.repeat(np.repeat(ср, q, 0), q, 1); ср = ndi.uniform_filter(ср, q, mode='nearest')
    else: ср = ndi.median_filter(y, 2 * S, mode='nearest')
    мx = ndi.maximum_filter(y, S, mode='nearest'); мн = ndi.minimum_filter(y, S, mode='nearest')
    w = 1 / (1 + np.exp(-((ср - 0.5) * 9 - ((мx - ср) - (ср - мн)) * 4)))
    w = ndi.gaussian_filter(w, S / 4); w = ((w - w.min()) / max(w.max(), 1e-6))[..., None]
    своё = 0.25 / (1 + np.exp(-(w - 0.5) * 5))
    кв = np.ones((3, 3, 1), bool); кр = КРЕСТ[..., None]; e, d = rgb, rgb
    for _ in range(t): e = ndi.grey_erosion(e, footprint=кв, mode='nearest'); d = ndi.grey_dilation(d, footprint=кв, mode='nearest')
    o = e * w + d * (1 - w); o = o * (1 - своё) + rgb * своё
    for _ in range(t): o = ndi.grey_erosion(o, footprint=кр, mode='nearest')
    for _ in range(2 * t): o = ndi.grey_dilation(o, footprint=кр, mode='nearest')
    for _ in range(t): o = ndi.grey_erosion(o, footprint=кр, mode='nearest')
    return o

def растр(rgb, Rh, Rw):
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    return np.asarray(im.resize((Rw, Rh), Image.LANCZOS if im.size[0] < Rw else Image.BOX), float)

# ---------- сглаживание с сохранением краёв (Перона — Малик в OKLab) ----------
def сгладить(lab, шагов, к=0.035):
    u = np.asarray(lab, np.float32).copy(); ик = np.float32(-1 / к ** 2); q = np.empty_like(u)
    def поток(d, g):                                             # g·d, где g = exp(−|d|²/к²)
        np.einsum('ijk,ijk->ij', d, d, out=g); g *= ик; np.exp(g, out=g); d *= g[..., None]; return d
    g = np.empty(u.shape[:2], np.float32); gв = np.empty((u.shape[0] - 1, u.shape[1]), np.float32); gг = np.empty((u.shape[0], u.shape[1] - 1), np.float32)
    for _ in range(шагов):
        dв = поток(u[1:] - u[:-1], gв); dг = поток(u[:, 1:] - u[:, :-1], gг)      # потоки через швы: вниз и вправо
        q[:] = 0; q[:-1] += dв; q[1:] -= dв; q[:, :-1] += dг; q[:, 1:] -= dг
        q *= np.float32(0.2); u += q
    return u.astype(float)

# ---------- зеркальная ось ----------
def ось_симметрии(lab):
    """Ищет вертикальную ось зеркала. Возвращает (x оси в долях ширины, сходство −1..1)."""
    h, w = lab.shape[:2]; m = 96
    мал = ndi.zoom(lab, (m / h, m / w, 1), order=1)
    мал = ndi.gaussian_filter(мал, (1, 1, 0))
    v = мал - мал.mean((0, 1))
    лучший = (0.5, -1.0)
    for c2 in range(int(m * 0.7), int(m * 1.3) + 1):      # c2 = 2·x оси (шаг полпикселя)
        ш = min(c2, 2 * m - c2) // 2
        if ш < m * 0.3: continue
        лев = v[:, (c2 // 2 - ш):(c2 // 2)][:, ::-1] if c2 % 2 == 0 else v[:, (c2 // 2 - ш + 1):(c2 // 2 + 1)][:, ::-1]
        прав = v[:, (c2 // 2):(c2 // 2 + ш)] if c2 % 2 == 0 else v[:, (c2 // 2 + 1):(c2 // 2 + ш + 1)]
        n = min(лев.shape[1], прав.shape[1]); лев, прав = лев[:, :n], прав[:, :n]
        зн = np.sqrt((лев ** 2).sum() * (прав ** 2).sum()) + 1e-9
        сх = float((лев * прав).sum() / зн)
        if сх > лучший[1]: лучший = (c2 / 2 / m, сх)
    return лучший

# ---------- палитра ----------
ВЕС_ЦВЕТА = np.array([1.0, 1.6, 1.6])       # цветность важнее: палитра держит разные краски, а не десять серых

def палитра_из(lab, вес, K, сид=0):
    """Взвешенный k-средних по гистограмме OKLab. Редкие, но заметные цвета не тонут: вес ячейки ~ масса^0.6."""
    X = lab.reshape(-1, 3) * ВЕС_ЦВЕТА; W = вес.ravel()
    q = np.round(X / 0.02).astype(np.int64); q -= q.min(0)
    ключ = (q[:, 0] * 4096 + q[:, 1]) * 4096 + q[:, 2]
    у, обр = np.unique(ключ, return_inverse=True)
    масса = np.bincount(обр, W); Ц = np.stack([np.bincount(обр, W * X[:, i]) for i in range(3)], 1) / масса[:, None]
    м = масса ** 0.6
    # затравка: самый тяжёлый, затем каждый раз самый «далёкий × тяжёлый»
    C = [Ц[м.argmax()]]
    d = ((Ц - C[0]) ** 2).sum(1)
    for _ in range(K - 1):
        i = int((d * м ** 0.5).argmax()); C.append(Ц[i]); d = np.minimum(d, ((Ц - Ц[i]) ** 2).sum(1))
    C = np.array(C)
    for _ in range(40):
        D = ((Ц[:, None] - C[None]) ** 2).sum(-1); л = D.argmin(1)
        C2 = C.copy()
        for k in range(len(C)):
            s = л == k
            if s.any(): C2[k] = (Ц[s] * м[s, None]).sum(0) / м[s].sum()
        if np.abs(C2 - C).max() < 1e-5: break
        C = C2
    return C / ВЕС_ЦВЕТА

def слить_близкие(C, порог=0.028):
    C = list(C); изменилось = True
    while изменилось and len(C) > 2:
        изменилось = False
        A = np.array(C) * ВЕС_ЦВЕТА; D = np.sqrt(((A[:, None] - A[None]) ** 2).sum(-1)); np.fill_diagonal(D, 9)
        i, j = np.unravel_index(D.argmin(), D.shape)
        if D[i, j] < порог:
            C[i] = (C[i] + C[j]) / 2; del C[j]; изменилось = True
    return np.array(C)

def без_смесей(C, lab, плоск):
    """Убирает краски, которые живут только на краях и лежат между двумя другими: это размытая граница, а не цвет."""
    while len(C) > 3:
        A = C * ВЕС_ЦВЕТА; л = ближайшая(lab, C)
        n = np.bincount(л, minlength=len(C)) + 1e-9
        пл = np.bincount(л, плоск.ravel(), minlength=len(C)) / n
        худший = None
        if np.median(пл) < 0.5: break                          # фото или живопись: там неплоские цвета — норма
        for k in np.argsort(пл):
            if пл[k] > 0.15: break
            for i in range(len(C)):
                for j in range(i + 1, len(C)):
                    if k in (i, j): continue
                    d = A[j] - A[i]; t = float(((A[k] - A[i]) @ d) / (d @ d + 1e-12))
                    if 0.15 < t < 0.85 and np.linalg.norm(A[i] + t * d - A[k]) < 0.035: худший = k; break
                if худший is not None: break
            if худший is not None: break
        if худший is None: break
        C = np.delete(C, худший, 0)
    return C

# ---------- акценты ----------
def акценты(л, лп, отлич, C, важн, пары=None, порог=0.14):
    """Малое контрастное пятно исходника (блик, зрачок, заклёпка), которому не досталось ни одной клетки, получает одну."""
    H, W = л.shape; добавлено = 0; защита = np.zeros((H, W), bool)
    for k in range(len(C)):
        лб, n = ndi.label(лп == k)
        if not n: continue
        пл = np.bincount(лб.ravel()); сила = np.bincount(лб.ravel(), отлич.ravel()) / np.maximum(пл, 1)
        об = ndi.find_objects(лб)                                 # смена 6: пятно ищется в своей рамке, а не по всему растру
        for i in np.nonzero((пл >= 0.2 * S * S) & (пл <= 2.5 * S * S) & (сила >= порог))[0]:
            if i == 0: continue
            sy, sx = об[i - 1]; ys, xs = np.nonzero(лб[sy, sx] == i); ys = ys + sy.start; xs = xs + sx.start
            яч = (ys // S) * W + xs // S; сч = np.bincount(яч, minlength=H * W).reshape(H, W)
            y, x = np.unravel_index(сч.argmax(), сч.shape)
            if (л[сч > 0] == k).any():
                защита |= (сч > 0) & (л == k); continue
            л[y, x] = k; важн[y, x] = 1.0; добавлено += 1; защита[y, x] = True
            if пары is not None and пары[y, x]: л[y, W - 1 - x] = k; важн[y, W - 1 - x] = 1.0; защита[y, W - 1 - x] = True
    return л, добавлено, защита

# ---------- глаза ----------
def глаза(л, лп, C, лица_, важн, защита):
    """Каждому глазу найденного лица — тёмная клетка (при широком лице две): без глаз лицо в сетке не читается.
    Тёмная краска берётся из самого глаза в исходнике; если глаз уже вышел тёмным, ничего не меняется."""
    H, W = л.shape; yy, xx = np.mgrid[0:H * S, 0:W * S] + 0.5; сделано = []
    for a in лица_:
        w = a['ширина_р'] / S                                   # ширина лица в клетках
        if w < 3: continue
        кожа = None
        for i in (0, 1):
            px, py = a['точки_р'][i]
            if not (0 <= px < W * S and 0 <= py < H * S): continue
            круг = (xx - px) ** 2 + (yy - py) ** 2 <= (0.13 * a['ширина_р']) ** 2
            сч = np.bincount(лп[круг], minlength=len(C))
            есть = np.nonzero(сч >= max(2, 0.04 * круг.sum()))[0]
            if not len(есть): continue
            тёмн = есть[np.argmin(C[есть, 0])]
            ey, ex = int(py // S), int(px // S)
            шир = 1 if w < 9 else 2
            if шир == 2:   # вторая клетка — с той стороны, где в исходнике темнее
                лев = сч_кл(лп, тёмн, ey, ex - 1); прав = сч_кл(лп, тёмн, ey, ex + 1)
                xs = [ex - 1, ex] if лев > прав else [ex, ex + 1]
            else: xs = [ex]
            xs = [x for x in xs if 0 <= x < W]
            окр = л[max(0, ey - 1):ey + 2, max(0, ex - 2):ex + 3]
            L_окр = np.median(C[окр, 0])
            уже = all(C[л[ey, x], 0] <= C[тёмн, 0] + 0.06 for x in xs)
            if C[тёмн, 0] > L_окр - 0.08: continue                # глаз в исходнике не темнее лица (закрыт, засвечен)
            for x in xs: л[ey, x] = тёмн; защита[ey, x] = True; важн[ey, x] = 1.0
            сделано.append((ey, xs, bool(уже)))
    return л, сделано

def сч_кл(лп, k, y, x):
    if not (0 <= y < лп.shape[0] // S and 0 <= x < лп.shape[1] // S): return -1
    return int((лп[y * S:(y + 1) * S, x * S:(x + 1) * S] == k).sum())

# ---------- швы: жёсткость границы между соседними клетками ----------
def швы(lab):
    """край_г[i, j] — перепад между клеткой (i, j) и (i, j+1); край_в[i, j] — между (i, j) и (i+1, j). В единицах OKLab."""
    d = lambda a, b: np.sqrt((((a - b) * ВЕС_ЦВЕТА) ** 2).sum(-1))
    H, W = lab.shape[0] // S, lab.shape[1] // S
    xs = np.arange(1, W) * S; ys = np.arange(1, H) * S
    г = d(lab[:, xs + 1], lab[:, xs - 2]).reshape(H, S, W - 1).mean(1)
    в = d(lab[ys + 1], lab[ys - 2]).reshape(H - 1, W, S).mean(2)
    return г, в

# ---------- поверхности и свет по форме ----------
def поверхности(л, C, край_г, край_в, близко=0.08, мягко=0.03):
    """Объединяет клетки в поверхности: та же краска или близкая краска через мягкий шов (плавный переход тона)."""
    # смена 6: те же рёбра, связность — scipy.sparse.csgraph (без цикла Python по клеткам)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    H, W = л.shape; A = C * ВЕС_ЦВЕТА; Dc = np.sqrt(((A[:, None] - A[None]) ** 2).sum(-1)); ном = np.arange(H * W).reshape(H, W)
    г = (л[:, :-1] == л[:, 1:]) | ((Dc[л[:, :-1], л[:, 1:]] < близко) & (край_г < мягко))
    в = (л[:-1] == л[1:]) | ((Dc[л[:-1], л[1:]] < близко) & (край_в < мягко))
    a = np.concatenate([ном[:, :-1][г], ном[:-1][в]]); b = np.concatenate([ном[:, 1:][г], ном[1:][в]])
    _, к = connected_components(coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(H * W, H * W)), directed=False)
    _, к = np.unique(к, return_inverse=True)
    return к.reshape(H, W)

def слить_метки(л, C, порог=0.02):
    """Одинаковые краски (после света по форме) сводит в одну."""
    C = np.asarray(C); A = C * ВЕС_ЦВЕТА; куда = np.arange(len(C))
    for i in range(len(C)):
        for j in range(i):
            if куда[j] == j and np.linalg.norm(A[i] - A[j]) < порог: куда[i] = j; break
    return куда[л], C

СВЕТ = np.array([-1.0, -1.2]) / np.hypot(1, 1.2)            # свет слева сверху, как в опыте_1

def тон(c, шаг):
    """Соседний тон краски: шаг > 0 — светлее (теплее и бледнее), шаг < 0 — темнее (холоднее и гуще)."""
    L, a, b = c; C_ = np.hypot(a, b); h = np.arctan2(b, a)
    L2 = np.clip(L + шаг, 0.10, 0.97)
    к = (0.85 if шаг > 0 else max(0.6, L2 / max(L, 1e-6)) * 1.08) if C_ > 0.02 else 1.0     # тень: насыщенность та же, цветность падает со светлотой
    h2 = h + (0.08 if шаг > 0 else -0.05) * np.sign(np.sin(np.radians(100) - h)) if C_ > 0.02 else h   # свет к жёлтому, тень от жёлтого
    return np.array([L2, C_ * к * np.cos(h2), C_ * к * np.sin(h2)])

def свет_по_форме(л, C, клет, сырой, лп, чисто, фигура, край_г, край_в, объём=1.0, журнал=None, контур=False):
    """Плоским поверхностям фигуры даёт объём: «надутая» форма, свет слева сверху, 2–3 тона краски.
    Узкая форма (луч, штрих буквы) делится вдоль своей оси на светлую и теневую половины; большое тело получает
    светлый серп и теневой серп."""
    H, W = л.shape; N = max(H, W); пл_листа = H * W; пов = поверхности(л, C, край_г, край_в)
    C = list(C); л0 = л; л = л.copy(); сделано = []; кольца = []; освещ = np.zeros((H, W), bool)
    пл_пов = np.bincount(пов.ravel()); вне = np.bincount(пов.ravel(), (~фигура).ravel())       # смена 6: отсев без полной маски
    for p in np.nonzero((пл_пов >= max(6, 0.004 * пл_листа)) & (вне <= 0.3 * пл_пов))[0]:
        м = пов == p; n = int(м.sum())
        на_рамке = м[0].sum() + м[-1].sum() + м[:, 0].sum() + м[:, -1].sum()
        if на_рамке > 0.25 * 2 * (H + W): continue              # поле во весь лист — не предмет, объём ему не нужен
        # своя светотень или фактура (фото) — не трогаем: светлота сырого растра внутри поверхности должна быть
        # ровной или плавным линейным спадом (рисованная графика)
        вн = np.kron(м, np.ones((S, S), bool)) & (лп == np.kron(л0, np.ones((S, S), int))) & чисто
        if вн.sum() < 20: continue
        ys, xs = np.nonzero(вн); Lс = сырой[вн][:, 0]
        A = np.stack([xs, ys, np.ones(len(xs))], 1); коэф = np.linalg.lstsq(A, Lс, rcond=None)[0]
        ост = Lс - A @ коэф
        if np.percentile(np.abs(ост), 90) > 0.012 or np.ptp(A @ коэф) > 0.15:
            if журнал is not None: журнал.setdefault('не плоско', []).append((n, round(float(np.percentile(np.abs(ост), 90)), 3)))
            continue
        зап = ndi.binary_fill_holes(м)
        if (зап & ~м).sum() > 0.25 * n: зап = м                 # большая дыра (буква «О») — это форма, а не деталь на теле
        кр = np.kron(зап, np.ones((4, 4), bool)); d = ndi.distance_transform_edt(np.pad(кр, 1))[1:-1, 1:-1] / 4.0   # в клетках
        ρ = d.max()
        if ρ < 1.0: continue
        dс = ndi.gaussian_filter(d, 3.0); gy, gx = np.gradient(dс)
        норма = np.hypot(gx, gy) + 1e-9
        бок = -(gx * СВЕТ[0] + gy * СВЕТ[1]) / норма             # +1 — склон к свету, −1 — от света
        sк_бок = (бок * кр).reshape(H, 4, W, 4).sum((1, 3)) / np.maximum(кр.reshape(H, 4, W, 4).sum((1, 3)), 1)
        s = бок * np.clip(1 - d / ρ, 0, 1) ** 0.7
        sк = (s * кр).reshape(H, 4, W, 4).sum((1, 3)) / np.maximum(кр.reshape(H, 4, W, 4).sum((1, 3)), 1)
        база = клет[м].mean(0) if len(np.unique(л0[м])) > 1 else C[int(л0[м][0])]
        большое = bool(ρ / np.sqrt(n) >= 0.40 and n >= 0.02 * пл_листа)
        L0 = база[0]
        if L0 < 0.30:   тёмный, светлый, шт, шс = None, тон(база, 0.11 * объём), 9, 0.12     # чёрному тень некуда: светлый бок
        elif L0 > 0.93: тёмный, светлый, шт, шс = тон(база, -0.12 * объём), None, 0.15, 9
        else:
            тёмный = тон(база, -0.14 * объём); светлый = тон(база, 0.05 * объём) if большое else None
            шт, шс = (0.30, 0.38) if большое else (0.12, 9)
        k0 = len(C); C.append(база); л[м] = k0; освещ |= м
        if большое:
            # большое тело: теневой серп ~16 % площади со стороны от света, световой ~8 % со стороны света
            if тёмный is not None:
                т = м & (sк <= min(-0.15, np.quantile(sк[м], 0.16)))
                if т.sum() >= 2: C.append(тёмный); л[т] = len(C) - 1
            if светлый is not None:
                т = м & (sк >= max(0.15, np.quantile(sк[м], 0.92)))
                if т.sum() >= 2: C.append(светлый); л[т] = len(C) - 1
        else:
            # узкая форма (луч, штрих): делится по оси — половина к свету, половина от света.
            # У прямой вытянутой формы ось — главная ось пятна; у изогнутой (кольцо, дуга) — средняя линия
            ys, xs = np.nonzero(м); cy, cx = ys.mean(), xs.mean()
            w_, v_ = np.linalg.eigh(np.cov(np.stack([xs - cx, ys - cy])) + np.eye(2) * 0.05)
            if np.sqrt(w_[1] / w_[0]) >= 1.3 and (зап & ~м).sum() < 0.1 * n:
                u = v_[:, 1]; nn = np.array([-u[1], u[0]])
                if nn @ СВЕТ < 0: nn = -nn
                if abs(nn @ СВЕТ) < 0.15: nn = nn if nn[1] < 0 else -nn      # ось вдоль света: светлой считаем верхнюю сторону
                yy, xx = np.mgrid[0:H, 0:W]
                sк_бок = np.where(м, np.sign((xx - cx) * nn[0] + (yy - cy) * nn[1] + 1e-6) * 0.5, 0.0)
                # ось должна идти посередине формы в каждом её сечении, а не через общий центр тяжести
                вдоль = np.round((xx - cx) * u[0] + (yy - cy) * u[1]).astype(int); попер = (xx - cx) * nn[0] + (yy - cy) * nn[1]
                for t in np.unique(вдоль[м]):
                    сеч = м & (вдоль == t); sк_бок[сеч] = np.where(попер[сеч] >= np.median(попер[сеч]) if сеч.sum() > 1 else попер[сеч] >= 0, 0.5, -0.5)
            if тёмный is not None:
                т = м & (sк_бок < -0.08)
                if 2 <= т.sum() <= 0.7 * n: C.append(тёмный); л[т] = len(C) - 1
            elif светлый is not None:
                т = м & (sк_бок > 0.08)
                if 2 <= т.sum() <= 0.7 * n: C.append(светлый); л[т] = len(C) - 1
        if большое: кольца.append((n, ndi.binary_dilation(зап, ВСЕ8) & ~зап, база))
        сделано.append((p, n, round(float(ρ), 1), большое))
    if контур and кольца:
        # тёмный контур в клетку вокруг самого большого тела: отделяет тело от лучей и фона (как Den делал руками)
        _, кольцо, база = max(кольца, key=lambda a: a[0])
        C.append(np.array([0.30, база[1] * 0.9 + 0.012, база[2] * 0.9 + 0.012])); л[кольцо] = len(C) - 1
    if журнал is not None: журнал['свет'] = сделано; журнал['освещено'] = освещ; журнал['пов'] = пов
    return л, np.array(C)

# ---------- голоса клеток ----------
def голоса(lab, вес, C, dy=0, dx=0):
    """V[i, j, k] — взвешенная доля пикселей клетки, голосующих за краску k; D — средний квадрат расстояния."""
    H, W = lab.shape[0] // S, lab.shape[1] // S; P = lab.shape[0] * lab.shape[1]
    if dy or dx:
        lab = np.roll(lab, (-dy, -dx), (0, 1)); вес = np.roll(вес, (-dy, -dx), (0, 1))
    K = len(C); л = ближайшая(lab, C)                               # смена 6: без массива пиксели×краски
    кл = ((np.arange(lab.shape[0]) // S)[:, None] * W + (np.arange(lab.shape[1]) // S)[None]).ravel()
    w = вес.ravel(); Wк = np.bincount(кл, w, H * W)
    V = (np.bincount(кл * K + л, w, H * W * K).reshape(H * W, K) / Wк[:, None]).reshape(H, W, K)
    # D = средний взвешенный квадрат расстояния = E|x|² − 2c·E[x] + |c|² (точно то же, что прежде, по моментам клетки)
    X = lab.reshape(-1, 3) * ВЕС_ЦВЕТА; Cв = C * ВЕС_ЦВЕТА
    μ = np.stack([np.bincount(кл, w * X[:, i], H * W) for i in range(3)], 1) / Wк[:, None]
    m2 = np.bincount(кл, w * (X * X).sum(1), H * W) / Wк
    D = np.maximum(m2[:, None] - 2 * μ @ Cв.T + (Cв * Cв).sum(1)[None], 0).reshape(H, W, K)
    return V, D

def расстояния(lab, C):
    """Квадраты расстояний каждого пикселя до каждой краски (взвешенный OKLab), float32, (пикселей, красок)."""
    X = (lab.reshape(-1, 3) * ВЕС_ЦВЕТА).astype(np.float32); Cв = (C * ВЕС_ЦВЕТА).astype(np.float32)
    D = X @ (-2 * Cв.T); D += (X * X).sum(1)[:, None]; D += (Cв * Cв).sum(1)[None]; return np.maximum(D, 0, out=D)

def цена(V, D):
    return -V + 6.0 * D          # D ~ 0..0.1: расстояние решает, когда голоса почти равны

def разметить(U, связь=0.12, пары=None, проходов=6):
    """Жадная разметка: цена клетки + штраф за несовпадение с 4 соседями (Поттс). пары — маска зеркальной привязки."""
    H, W, K = U.shape
    if пары is not None:
        Uз = U[:, ::-1]; U = np.where(пары[..., None], (U + Uз) / 2, U)
    л = U.argmin(-1)
    for _ in range(проходов):
        было = л.copy()
        for чёт in (0, 1):
            п = np.pad(л, 1, mode='edge')
            сос = np.stack([п[:-2, 1:-1], п[2:, 1:-1], п[1:-1, :-2], п[1:-1, 2:]], -1)   # (N, N, 4)
            согл = (сос[..., None] == np.arange(K)).sum(-2)                                # сколько соседей за k
            E = U - (связь[..., None] if np.ndim(связь) else связь) * согл
            нов = E.argmin(-1)
            yy, xx = np.mgrid[0:H, 0:W]; м = (yy + xx) % 2 == чёт
            л = np.where(м, нов, л)
            if пары is not None:      # зеркальные пары держим равными: решает левая половина
                лз = л[:, ::-1]; лев = xx < W // 2
                л = np.where(пары & ~лев, лз, л)
        if (л == было).all(): break
    return л

# ---------- чистка ----------
def чистка(л, U, важн, мин=2, порог_важн=0.55, пары=None, защита=None):
    """Убирает одиночные клетки и обрывки до `мин` клеток, если они не важная деталь: отдаёт лучшему соседу."""
    H, W = л.shape; K = U.shape[2]
    for _ in range(3):
        менял = False
        for k in range(K):
            лб, n = ndi.label(л == k, structure=КРЕСТ)
            if not n: continue
            пл = np.bincount(лб.ravel()); об = ndi.find_objects(лб)
            for i in np.nonzero(пл <= мин)[0]:
                if i == 0 or об[i - 1] is None: continue
                sy, sx = об[i - 1]; sy = slice(max(0, sy.start - 1), sy.stop + 1); sx = slice(max(0, sx.start - 1), sx.stop + 1)   # рамка с каймой
                м = лб[sy, sx] == i; лр = л[sy, sx]
                if защита is not None and защита[sy, sx][м].any(): continue
                if пл[i] > 1 and важн[sy, sx][м].max() >= порог_важн: continue
                кайма = ndi.binary_dilation(м, КРЕСТ) & ~м
                канд = np.unique(лр[кайма])
                канд = канд[канд != k]
                if not len(канд): continue
                Uр = U[sy, sx][м]
                ц = [Uр[:, c].sum() - 0.05 * (лр[кайма] == c).sum() for c in канд]
                лр[м] = канд[int(np.argmin(ц))]; менял = True
        if пары is not None:
            xx = np.mgrid[0:H, 0:W][1]; л = np.where(пары & (xx >= W // 2), л[:, ::-1], л)
        if not менял: break
    return л

# ---------- фон и фигура ----------
def фон_и_фигура(л, клет_lab, альфа_кл):
    """Фигура/фон. С прозрачностью — по ней. Иначе: области, касающиеся рамки и занимающие заметную её долю, — фон."""
    H, W = л.shape
    if альфа_кл is not None and (альфа_кл < 0.5).any():
        kф = np.bincount(л[альфа_кл < 0.5]).argmax()             # краска прозрачного: фон — все её клетки вне предмета
        return ~((л == kф) & (альфа_кл < 0.9))
    # низ кадра часто занят самим предметом (плечи портрета, стол) — фон судим по верху и бокам
    рамка = np.zeros((H, W), bool); рамка[0] = рамка[:, 0] = рамка[:, -1] = True; рамка[int(H * 0.75):] = False; рамка[0] = True
    фон = np.zeros((H, W), bool)
    K = int(л.max()) + 1
    доля = np.array([(л[рамка] == k).mean() for k in range(K)])
    for k in np.argsort(-доля):
        if доля[k] < 0.12: break
        лб, n = ndi.label(л == k, structure=КРЕСТ)
        св = np.zeros_like(фон)
        for i in np.unique(лб[рамка & (лб > 0)]): св |= лб == i
        if св.sum() >= 0.6 * (л == k).sum(): св = л == k       # дыры того же цвета (просвет буквы «О») — тоже фон
        фон |= св
    if фон.mean() < 0.08 or фон.mean() > 0.92: return np.ones((H, W), bool)   # фона нет: весь лист — предмет
    return ~фон

# ---------- направления ----------
def направления(lab):
    """Угол формы в клетке (вдоль края, поперёк градиента) и сила 0..1 — структурный тензор светлоты и цвета."""
    gx = sum(ndi.sobel(ndi.gaussian_filter(lab[..., c], S * 0.25), 1) for c in range(3) for _ in [0]) if False else None
    Jxx = Jyy = Jxy = 0
    for c, вс in ((0, 1.0), (1, 1.6), (2, 1.6)):
        f = ndi.gaussian_filter(lab[..., c] * вс, S * 0.25)
        gx, gy = ndi.sobel(f, 1), ndi.sobel(f, 0)
        Jxx = Jxx + gx * gx; Jyy = Jyy + gy * gy; Jxy = Jxy + gx * gy
    сг = S * 0.75
    Jxx, Jyy, Jxy = (ndi.gaussian_filter(a, сг) for a in (Jxx, Jyy, Jxy))
    H, W = lab.shape[0] // S, lab.shape[1] // S
    кл = lambda a: a.reshape(H, S, W, S).mean((1, 3))
    Jxx, Jyy, Jxy = кл(Jxx), кл(Jyy), кл(Jxy)
    угол_град = 0.5 * np.arctan2(2 * Jxy, Jxx - Jyy)                 # ось наибольшего перепада
    l1 = (Jxx + Jyy) / 2 + np.sqrt(((Jxx - Jyy) / 2) ** 2 + Jxy ** 2)
    l2 = (Jxx + Jyy) / 2 - np.sqrt(((Jxx - Jyy) / 2) ** 2 + Jxy ** 2)
    когер = (l1 - l2) / (l1 + l2 + 1e-12)
    энерг = np.sqrt(l1); сила = когер * np.clip(энерг / (np.percentile(энерг, 90) + 1e-9), 0, 1)
    угол = np.degrees(угол_град) + 90.0                              # вдоль края
    # где силы нет — растечь направление от сильных соседей (по удвоенному углу)
    a2 = np.radians(угол) * 2; cx, sy = np.cos(a2) * сила, np.sin(a2) * сила
    # смена 6: вместо max(H, W) проходов 3×3 (растёт как N³) — нормированная свёртка от сильных клеток на растущих масштабах
    м = сила > 0.25
    if м.any():
        мf = м.astype(float); нет = ~м; cx0, sy0 = cx * мf, sy * мf
        σ = 1.0
        while нет.any() and σ < 2 * max(H, W):
            зн = ndi.gaussian_filter(мf, σ, mode='nearest'); ок = нет & (зн > 0.02)
            if ок.any():
                cx[ок] = (ndi.gaussian_filter(cx0, σ, mode='nearest') / np.maximum(зн, 1e-9))[ок]
                sy[ок] = (ndi.gaussian_filter(sy0, σ, mode='nearest') / np.maximum(зн, 1e-9))[ок]
                нет &= ~ок
            σ *= 2
    else:
        cx = ndi.uniform_filter(cx, 9, mode='nearest'); sy = ndi.uniform_filter(sy, 9, mode='nearest')
    угол_полн = np.degrees(np.arctan2(sy, cx) / 2)
    return ((угол_полн + 90) % 180) - 90, сила

def линии(л):
    """Клетки тонких линий: область в одну клетку толщиной и длиной от трёх клеток (цепочка, 8-связность)."""
    м = np.zeros(л.shape, bool)
    for k in range(int(л.max()) + 1):
        a = л == k
        тонк = a & ~ndi.binary_opening(a, np.ones((2, 2), bool))
        лб, n = ndi.label(тонк, structure=ВСЕ8)
        if n:
            пл = np.bincount(лб.ravel()); м |= (пл[лб] >= 3) & (лб > 0)
    return м

def семьи(C):
    """Группы красок одного цвета по тону: близкий оттенок (или обе серые), по светлоте от тёмной к светлой."""
    K = len(C); хр = np.hypot(C[:, 1], C[:, 2]); h = np.arctan2(C[:, 2], C[:, 1])
    род = list(range(K))
    def найти(a):
        while род[a] != a: a = род[a]
        return a
    for i in range(K):
        for j in range(i):
            серые = хр[i] < 0.03 and хр[j] < 0.03
            dh = abs((h[i] - h[j] + np.pi) % (2 * np.pi) - np.pi)
            цветные = min(хр[i], хр[j]) >= 0.03 and dh < 0.35 and abs(хр[i] - хр[j]) < 0.09
            if (серые or цветные) and abs(C[i, 0] - C[j, 0]) < 0.30: род[найти(i)] = найти(j)
    гр = {}
    for i in range(K): гр.setdefault(найти(i), []).append(i)
    return [sorted(v, key=lambda i: C[i, 0]) for v in гр.values()]

# ---------- загрузка кисти: клетка — не один цвет ----------
# Кисть движка берёт набор красок на один мазок (`цвет=[(rgb, доля), …]`, `раскладка`): 'ряд' — краски полосами поперёк кисти
# в заданном порядке (шов идёт ВДОЛЬ хода), 'смесь' — пряди, 'намешано' — один замес. Клетка разбирается по своим пикселям:
# на 1–3 СВОИХ тона (не обязательно краски палитры), у каждого доля, сторона и буква ближайшей краски палитры.
# Вид пары тонов: край (ступень), переход тона (плавный спад), вперемешку (фактура: тона не разделены в пространстве).
# Пороги по справке консультанта по движку: два тона в одной загрузке ближе ΔL ~15 (из 255) после мазка сливаются,
# 'смесь' оставляет лишь 0,2–0,4 разницы — отсюда мин_dE 0,05 и мин_dE_смеси 0,07 (OKLab, цветность с весом 1,6).
ПОЛЕ_МЯГКО = 0.03                       # средние цвета соседних клеток ближе этого (OKLab, цветность ×1,6) — плавный переход, а не край формы
РАСКЛАДКИ = ('одна', 'ряд', 'кончик', 'смесь')
ВИДЫ = ('одна', 'край', 'переход', 'вперемешку', 'внутри')

def сочно(C, сочность):
    """Палитра звонче (цветность и размах света чуть шире) и в пределах кисти движка (L 0,11…0,96). Точечное правило:
    им же правятся свои тона клеток."""
    C = np.array(C, float)
    if сочность: C[..., 1:] *= 1 + 0.25 * сочность; C[..., 0] = 0.5 + (C[..., 0] - 0.5) * (1 + 0.12 * сочность)
    C[..., 0] = np.clip(C[..., 0], 0.11, 0.96); return C

def по_клеткам(a):
    """(H·S, W·S, c) → (H·W, S·S, c): пиксели каждой клетки."""
    Rh, Rw = a.shape[:2]; H, W = Rh // S, Rw // S
    return a.reshape(H, S, W, S, -1).transpose(0, 2, 1, 3, 4).reshape(H * W, S * S, -1)

def тона_клеток(X, три=True):
    """X — (M, P, 3) пиксели клеток во взвешенном OKLab. Делит каждую клетку на 2 тона (вдоль главной оси её цвета)
    и на 3 (k-средних от двух тонов и самого непохожего пикселя). Возвращает метки, тона и среднюю ошибку при 1, 2, 3 тонах."""
    M, P, _ = X.shape; ар = np.arange(M)
    μ = X.mean(1, keepdims=True); d = X - μ
    _, v = np.linalg.eigh(np.einsum('mpi,mpj->mij', d, d) / P); p = np.einsum('mpi,mi->mp', d, v[..., -1])
    пор = np.zeros((M, 1), X.dtype)
    for _ in range(6):
        в = p > пор; nв = в.sum(1); nн = P - nв
        пор = np.where((nв > 0) & (nн > 0), ((p * в).sum(1) / np.maximum(nв, 1) + (p * ~в).sum(1) / np.maximum(nн, 1)) / 2, пор[:, 0])[:, None]
    м2 = (p > пор).astype(np.int8)
    def центры(м, k, было=None):
        од = м[..., None] == np.arange(k); n = од.sum(1)
        c = np.einsum('mpk,mpi->mki', од.astype(X.dtype), X) / np.maximum(n, 1)[..., None]
        return np.where(n[..., None] > 0, c, μ if было is None else было)
    c2 = центры(м2, 2)
    r2 = ((X - c2[ар[:, None], м2]) ** 2).sum(-1)
    if not три: return м2, c2, None, None, np.sqrt((d ** 2).sum(-1).sum(1) / P), np.sqrt(r2.sum(1) / P), None
    c3 = np.concatenate([c2, X[ар, r2.argmax(1)][:, None]], 1)
    for _ in range(5):
        D = ((X[:, :, None] - c3[:, None]) ** 2).sum(-1); м3 = D.argmin(-1).astype(np.int8); c3 = центры(м3, 3, c3)
    D = ((X[:, :, None] - c3[:, None]) ** 2).sum(-1); м3 = D.argmin(-1).astype(np.int8)
    E = lambda q: np.sqrt(q.sum(1) / P)
    return м2, c2, м3, c3, E((d ** 2).sum(-1)), E(r2), E(D.min(-1))

def тона_кусками(X, три=True, кус=8192):
    """смена 6: тона_клеток по 8192 клетки — пик памяти не растёт с числом клеток."""
    if len(X) <= кус: return тона_клеток(X, три)
    ч = [тона_клеток(X[i:i + кус], три) for i in range(0, len(X), кус)]
    return tuple(None if ч[0][j] is None else np.concatenate([q[j] for q in ч]) for j in range(len(ч[0])))

def загрузки(lab, lab0, л, C, мин_доля=0.12, мин_dE=0.05, мин_dE_смеси=0.07, выигрыш=0.012, жёстко=0.09, тонов_макс=3):
    """Разбор клеток на тона. lab — сглаженный растр (края и переходы), lab0 — несглаженный (фактура), л — метки клеток,
    C — палитра (OKLab, без «сочности»). Возвращает словарь:
      тон (H×W×3×3, OKLab) — свои тона клетки: [0] главный, остальные по убыванию доли (нет — повтор главного);
      тон_доля (H×W×3), тон_буква (H×W×3, номер ближайшей краски палитры, −1 — тона нет),
      тон_сторона (H×W×3, градусы от центра клетки к центру тяжести тона; x вправо, y вниз; nan — нет),
      вид (H×W: 0 одна, 1 край, 2 переход тона, 3 вперемешку, 4 один тон внутри другого), число тонов k,
      внутри_тон (какой из тонов внутренний, −1 — нет), полоса_угол (градусы 0…180 оси полосы; nan — пятно),
      и прежние ключи по краскам палитры: краски, доли, раскладка, угол_шва, сторона, вид2."""
    H, W = л.shape; M = H * W; P = S * S; ар = np.arange(M); гл = л.ravel(); Cв = C * ВЕС_ЦВЕТА
    X = по_клеткам(lab * ВЕС_ЦВЕТА).astype(np.float32)
    yx = (np.mgrid[0:S, 0:S].reshape(2, -1) + 0.5 - S / 2).astype(np.float32); yy, xx = yx
    м2, c2, м3, c3, E1, E2, E3 = тона_кусками(X, три=тонов_макс >= 3)      # смена 6: три тона не нужны — не считать
    if м3 is None: м3, c3, E3 = м2, np.concatenate([c2, c2[:, :1]], 1), E2
    def доли_(м, k): return (м[..., None] == np.arange(k)).mean(1)
    def мин_пара(c): return np.min([np.linalg.norm(c[:, a] - c[:, b], axis=-1) for a in range(c.shape[1]) for b in range(a)], 0)
    d2, d3 = доли_(м2, 2), доли_(м3, 3)
    ok2 = (d2.min(1) >= мин_доля) & (мин_пара(c2) >= мин_dE) & (E1 - E2 >= выигрыш)
    ok3 = ok2 & (d3.min(1) >= мин_доля) & (мин_пара(c3) >= мин_dE) & (E2 - E3 >= выигрыш)
    if тонов_макс < 3: ok3 = np.zeros_like(ok3)
    if тонов_макс < 2: ok2 = np.zeros_like(ok2)
    k = 1 + ok2.astype(int) + ok3.astype(int)
    среднее = X.mean(1)                                          # средний цвет клетки как есть (смена 15: поле цвета)
    тон = np.repeat(среднее[:, None], 3, 1); доля = np.zeros((M, 3), np.float32); доля[:, 0] = 1; м = np.zeros((M, P), np.int8)
    a = k == 2; тон[a, :2] = c2[a]; доля[a, :2] = d2[a]; м[a] = м2[a]
    a = k == 3; тон[a] = c3[a]; доля[a] = d3[a]; м[a] = м3[a]
    вид = np.zeros(M, np.uint8)
    # фактура: сглаженная клетка ровная, а несглаженная делится на тёмное и светлое вперемешку
    X0 = по_клеткам(lab0 * ВЕС_ЦВЕТА).astype(np.float32); f2, cf, _, _, F1, F2, _ = тона_кусками(X0, три=False); df = доли_(f2, 2)
    факт = (тонов_макс >= 2) & (k == 1) & (df.min(1) >= 0.25) & (мин_пара(cf) >= мин_dE_смеси) & (F1 - F2 >= выигрыш)
    тон[факт, :2] = cf[факт]; доля[факт, :2] = df[факт]; м[факт] = f2[факт]; k = np.where(факт, 2, k)
    есть = np.arange(3)[None] < k[:, None]
    # буква каждого тона — ближайшая краска палитры
    бук = np.stack([((тон[:, t] ** 2).sum(1)[:, None] - 2 * тон[:, t] @ Cв.T + (Cв ** 2).sum(1)[None]).argmin(1) for t in range(3)], 1)   # смена 6: без (M, 3, K, 3)
    бук = np.where(есть, бук, -1)
    # главный тон: тот, чья буква — краска клетки (самый большой из таких); иначе ближайший к краске клетки
    свой = (бук == гл[:, None]) & есть
    рас = np.linalg.norm(тон - Cв[гл][:, None], axis=-1); рас = np.where(есть, рас, 9)
    i0 = np.where(свой.any(1), np.where(свой, доля, -1).argmax(1), рас.argmin(1))
    чужая = ~свой.any(1) & (рас[ар, i0] > (0.10 if True else 0))    # краску клетки поставила правка (акцент, линия без своих пикселей)
    # порядок: главный, потом по убыванию доли
    ключ = np.where(есть, -доля, 9); ключ[ар, i0] = -9; пор = np.argsort(ключ, 1, kind='stable')
    тон = np.take_along_axis(тон, пор[..., None], 1); доля = np.take_along_axis(доля, пор, 1); бук = np.take_along_axis(бук, пор, 1)
    обр = np.argsort(пор, 1); м = np.take_along_axis(обр, м.astype(np.int64), 1).astype(np.int8)
    бук[:, 0] = гл
    # одноцветной клетке свой тон — не дальше 0,07 от краски палитры (смесь двух красок на краю формы не станет третьей краской)
    од1 = (k == 1) & ~чужая; сд = тон[:, 0] - Cв[гл]; дл = np.linalg.norm(сд, axis=-1, keepdims=True)
    тон[од1] = (Cв[гл] + сд * np.minimum(1, 0.07 / np.maximum(дл, 1e-9)))[од1][:, None]
    тон[чужая] = Cв[гл][чужая][:, None]; доля[чужая] = (1, 0, 0); бук[чужая, 1:] = -1; k = np.where(чужая, 1, k); м[чужая] = 0
    есть = np.arange(3)[None] < k[:, None]
    тон = np.where(есть[..., None], тон, тон[:, :1])
    # центры тяжести тонов и сторона
    од = (м[..., None] == np.arange(3)).astype(np.float32); n = np.maximum(од.sum(1), 1)
    цx = (од * xx[None, :, None]).sum(1) / n; цy = (од * yy[None, :, None]).sum(1) / n
    сторона = np.where(есть & (k[:, None] > 1), np.degrees(np.arctan2(цy, цx)) % 360, np.nan).astype(np.float32)
    # вид пары «главный — второй»: вперемешку, край или переход
    vx, vy = цx[:, 1] - цx[:, 0], цy[:, 1] - цy[:, 0]; разнос = np.hypot(vx, vy) / S
    # жёсткость смотрим по НЕсглаженным пикселям (сглаживание с сохранением краёв превращает плавный спад в ступеньки):
    # ступень объясняет их лучше, чем ровный спад вдоль той же оси, и тона далеки — край; иначе переход тона
    ось = тон[:, 1] - тон[:, 0]; dE12 = np.linalg.norm(ось, axis=-1); p = np.einsum('mpi,mi->mp', X0, ось); p = p - p.mean(1, keepdims=True)
    q = xx[None] * vx[:, None] + yy[None] * vy[:, None]; q = q - q.mean(1, keepdims=True)
    вар = (p ** 2).sum(1) + 1e-12
    R_спад = (p * q).sum(1) ** 2 / (вар * ((q ** 2).sum(1) + 1e-12))
    ср = np.einsum('mpk,mp->mk', од, p) / n; R_ступень = 1 - ((p - np.take_along_axis(ср, м.astype(np.int64), 1)) ** 2).sum(1) / вар
    много = k > 1
    вид[много] = np.where(факт | (разнос < 0.22), 3, np.where((R_ступень > R_спад + 0.03) & (dE12 >= жёстко), 1, 2))[много]
    # тона не разнесены, но это не фактура: один тон лежит ВНУТРИ другого — полосой через клетку (линия, штрих буквы)
    # или пятном (зрачок, блик). Внутренний тон — тот, чьи пиксели собраны теснее поперёк своей главной оси
    внутри = много & ~факт & (вид == 3)
    def разброс(t):
        w = од[:, :, t]; nn = np.maximum(w.sum(1), 1); dx = (xx[None] - цx[:, t:t + 1]) * w; dy = (yy[None] - цy[:, t:t + 1]) * w
        sxx, syy, sxy = (dx * dx).sum(1) / nn, (dy * dy).sum(1) / nn, (dx * dy).sum(1) / nn
        ср_, рз = (sxx + syy) / 2, np.sqrt(((sxx - syy) / 2) ** 2 + sxy ** 2)
        return ср_ - рз, ср_ + рз, np.degrees(0.5 * np.arctan2(2 * sxy, sxx - syy)) % 180
    (мал0, бол0, уг0), (мал1, бол1, уг1) = разброс(0), разброс(1)
    вн = np.where(мал1 < мал0, 1, 0); бол = np.where(вн == 1, бол1, бол0); уг = np.where(вн == 1, уг1, уг0)
    вид[внутри] = 4; внутр_тон = np.where(внутри, вн, -1).astype(np.int8)
    полоса = np.where(внутри & (бол > 0.5 * S * S / 12), уг, np.nan).astype(np.float32)        # nan — пятно, а не полоса
    сторона[вид == 3] = np.nan; сторона[вид == 4, :2] = np.nan
    # ----- прежние ключи: только краски палитры, отличные от главной -----
    dEп = np.linalg.norm(Cв[np.maximum(бук, 0)] - Cв[гл][:, None], axis=-1)
    годен = есть & (бук != гл[:, None]) & (dEп >= 0.04); годен[:, 0] = False
    годен[:, 2] &= ~(годен[:, 1] & (бук[:, 2] == бук[:, 1]))
    слито = доля.copy(); дубль = есть[:, 2] & есть[:, 1] & (бук[:, 2] == бук[:, 1]); слито[дубль, 1] += слито[дубль, 2]
    краски = np.full((M, 3), -1, np.int16); доли = np.zeros((M, 3), np.float32); стор = np.full((M, 3), np.nan, np.float32); краски[:, 0] = гл
    сам = 1 - (слито * годен).sum(1); доли[:, 0] = np.maximum(сам, 0.34); номер = np.zeros(M, int); втор = np.zeros(M, int)
    for q_ in (1, 2):
        a = годен[:, q_]; номер[a] += 1; краски[a, номер[a]] = бук[a, q_]; доли[a, номер[a]] = слито[a, q_]; стор[a, номер[a]] = сторона[a, q_]
        втор = np.where(a & (номер == 1), q_, втор)
    доли = доли / доли.sum(1, keepdims=True); раскл = np.zeros(M, np.uint8); угол = np.full(M, np.nan, np.float32); есть2 = краски[:, 1] >= 0
    wx, wy = цx[ар, втор] - цx[:, 0], цy[ар, втор] - цy[:, 0]
    раскл[есть2] = np.where(вид >= 3, 3, np.where(доли[:, 1] < 0.3, 2, 1))[есть2]
    шов = есть2 & (раскл != 3); угол[шов] = (np.degrees(np.arctan2(wx, -wy)) % 360)[шов]      # вторая краска слева по ходу
    вид2 = np.where(есть2, np.where(вид >= 3, 2, np.where(вид == 2, 1, 0)), 0).astype(np.uint8)
    ф = lambda a, *s: a.reshape(H, W, *s)
    Eк = np.where(k == 1, np.where(чужая, np.sqrt(((X - Cв[гл][:, None]) ** 2).sum(-1).mean(1)), E1), np.where(факт, F2, np.where(k == 2, E2, E3)))
    return dict(среднее=ф(среднее / ВЕС_ЦВЕТА, 3).astype(np.float32), тон=ф(тон / ВЕС_ЦВЕТА, 3, 3).astype(np.float32), тон_доля=ф(доля, 3), тон_буква=ф(бук, 3).astype(np.int16), тон_сторона=ф(сторона, 3), вид=ф(вид), тонов=ф(k).astype(np.uint8), внутри_тон=ф(внутр_тон), полоса_угол=ф(полоса),
                краски=ф(краски, 3), доли=ф(доли, 3), раскладка=ф(раскл), угол_шва=ф(угол), сторона=ф(стор, 3), вид2=ф(вид2),
                ошибка_одной=float(np.sqrt(((X - Cв[гл][:, None]) ** 2).sum(-1).mean())), ошибка_тонов=float(np.sqrt((Eк ** 2).mean())), пикс=ф(м, S, S))

def картинка_загрузок(р, кл=8, палитрой=False):
    """Схема сетки, где клетка показана своими тонами: край — прямой шов, переход — плавный спад, вперемешку — тонкие полосы
    вдоль формы. палитрой=True — те же клетки красками палитры (как в прежних ключах)."""
    H, W = р['метки'].shape; k = р['тонов']; вид = р['вид']
    if палитрой:
        П = р['палитра']; б = np.where(р['тон_буква'] >= 0, р['тон_буква'], р['метки'][..., None]); цв = П[б].astype(float)
    else: цв = р['тон_rgb'].astype(float)
    вых = np.repeat(np.repeat(цв[:, :, 0], кл, 0), кл, 1); yy, xx = np.mgrid[0:кл, 0:кл] + 0.5 - кл / 2; д = р['тон_доля']; ст = р['тон_сторона']
    for i, j in zip(*np.nonzero(k > 1)):
        c = цв[i, j]
        if вид[i, j] == 3:
            a = np.radians(р['угол'][i, j]); поперёк = -xx * np.sin(a) + yy * np.cos(a)
            ф_ = (поперёк / кл * 3 + 0.5 + 0.37 * ((i * 7 + j * 13) % 5)) % 1; idx = np.searchsorted(np.cumsum(д[i, j, :k[i, j]]), ф_ * 0.9999); бл = c[np.clip(idx, 0, k[i, j] - 1)]
        elif вид[i, j] == 4:
            t_ = int(р['внутри_тон'][i, j]); уг = р['полоса_угол'][i, j]
            if np.isnan(уг): бл = c[np.where(np.hypot(xx, yy) <= кл * np.sqrt(д[i, j, t_] / np.pi), t_, 1 - t_)]
            else: бл = c[np.where(np.abs(-xx * np.sin(np.radians(уг)) + yy * np.cos(np.radians(уг))) <= кл * д[i, j, t_] / 2, t_, 1 - t_)]
        else:
            a = np.radians(ст[i, j, 1]); вдоль = xx * np.cos(a) + yy * np.sin(a)                 # > 0 — в сторону второго тона
            if k[i, j] == 3:
                a3 = np.radians(ст[i, j, 2]); оч = np.stack([-(вдоль) * 0.5, вдоль, xx * np.cos(a3) + yy * np.sin(a3)], -1) / кл + np.log(np.maximum(д[i, j], 1e-3)) * 0.35
                бл = c[оч.argmax(-1)]
            elif вид[i, j] == 2:
                t = np.clip(вдоль / кл + 0.5 + (д[i, j, 1] - 0.5), 0, 1)[..., None]; бл = c[0] * (1 - t) + c[1] * t
            else:
                пор = np.quantile(вдоль, 1 - д[i, j, 1]); бл = c[(вдоль > пор).astype(int)]
        вых[i * кл:(i + 1) * кл, j * кл:(j + 1) * кл] = бл
    return np.clip(np.round(вых), 0, 255).astype(np.uint8)

def сохранить(р, каталог):
    """Пишет совместимую тройку (сетка.npy, пал.json, острова.npy) и расширение (план.npz, план.json), плюс картинку сетки."""
    os.makedirs(каталог, exist_ok=True)
    л = р['метки']; H, W = л.shape; N = max(H, W); C = р['палитра_lab']; rgb = р['палитра']
    g = np.array(list(БУКВЫ))[л].astype('<U1')
    фигура = р['фигура']; фон = ~фигура
    фон_буквы = []
    if фон.any():
        кк, сч = np.unique(л[фон], return_counts=True); фон_буквы = [БУКВЫ[k] for k in кк[np.argsort(-сч)]]
    рамка = np.concatenate([g[0], g[-1], g[:, 0], g[:, -1]]); ФОН = max(set(рамка), key=list(рамка).count)   # как решит Разбор
    kф = БУКВЫ.index(ФОН)
    пал = {БУКВЫ[k]: [int(v) for v in rgb[k]] for k in range(len(rgb))}
    пал['фон'] = пал[ФОН]
    пал['фон тёплый'] = [int(v) for v in из_oklab(C[kф] + np.array([0.03, 0.008, 0.012]))]
    пал['фон холодный'] = [int(v) for v in из_oklab(C[kф] + np.array([-0.02, -0.004, -0.010]))]
    # острова: не фон-буква и не главная фигура (малые отдельные куски + прочие краски фона)
    лб, n = ndi.label(фигура & (g != ФОН), structure=КРЕСТ)
    острова = (g != ФОН) & ~фигура
    if n:
        пл = np.bincount(лб.ravel())[1:]; малые = np.isin(лб, [i + 1 for i in range(n) if пл[i] < 0.25 * пл.max()])
        if фон.any(): острова |= малые & ~ndi.binary_dilation(np.isin(лб, [i + 1 for i in range(n) if пл[i] >= 0.25 * пл.max()]), ВСЕ8)
    np.save(os.path.join(каталог, 'сетка.npy'), g); np.save(os.path.join(каталог, 'острова.npy'), острова)
    json.dump(пал, open(os.path.join(каталог, 'пал.json'), 'w'), ensure_ascii=False)
    # глубина: фон дальше всего (верх дальше низа), фигура ближе, вложенные в фигуру детали и акценты — поверх
    yy = np.mgrid[0:H, 0:W][0] / max(1, H - 1)
    глуб = np.where(фон, 0.3 * yy, 0.6)
    for k in range(len(rgb)):
        лб2, n2 = ndi.label((л == k) & фигура, structure=КРЕСТ)
        for i, (sy, sx) in enumerate(ndi.find_objects(лб2), 1):        # смена 6: в рамке куска, а не по всему листу
            if sy.start == 0 or sx.start == 0 or sy.stop == H or sx.stop == W: continue
            sy = slice(sy.start - 1, sy.stop + 1); sx = slice(sx.start - 1, sx.stop + 1)
            м = лб2[sy, sx] == i
            if м.sum() >= 0.03 * H * W: continue
            кайма = ndi.binary_dilation(м, КРЕСТ) & ~м
            if кайма.any() and фигура[sy, sx][кайма].all(): глуб[sy, sx][м] = 0.8
    глуб[р['акцент']] = 1.0
    # те же загрузки в ключах, о которых договорились с письмом: буквы, доли, сторона, вид
    бк = np.array(list(БУКВЫ) + ['']); кр_ = р['краски']; ц = lambda q: бк[np.where(кр_[..., q] >= 0, кр_[..., q], len(БУКВЫ))].astype('<U1')
    вид2 = р['вид2']
    # подсетка: раскладка тонов внутри клеток, как она видна по пикселям (s×s на клетку, большинство из 2×2 рабочих пикселей)
    sп = 4; пк = р['пикс'].reshape(H, W, sп, S // sп, sп, S // sп).transpose(0, 1, 2, 4, 3, 5).reshape(H, W, sп, sп, -1)
    пк = np.sort(пк, -1)[..., min(1, пк.shape[-1] - 1)]          # из четырёх (при S = 4 — один пиксель на точку): при большинстве — оно, при споре 2:2 — меньший номер (главнее)
    пк = np.where((р['вид'] == 3)[..., None, None], 0, пк)       # фактура: в подсетке только главный тон; второй — тон_буква[..., 1] и тон_доля[..., 1], его класть прядями
    подтон = пк.transpose(0, 2, 1, 3).reshape(H * sп, W * sп).astype(np.uint8)
    бкв = np.take_along_axis(р['тон_буква'].reshape(H, W, 1, 3).repeat(sп * sп, 2), пк.reshape(H, W, sп * sп, 1).astype(np.int64), -1)[..., 0]
    бкв = np.where(бкв >= 0, бкв, л[..., None]); подсетка = бкв.reshape(H, W, sп, sп).transpose(0, 2, 1, 3).reshape(H * sп, W * sп).astype(np.int16)
    # важность наружу: «переписать точно» (выше 0,55) — не больше ~12 % клеток (внутри раскладки шкала прежняя)
    важн = р['важность'].astype(np.float32); p88 = float(np.quantile(важн, 0.88))
    if p88 > 0.55: важн = np.clip(важн * 0.55 / p88, 0, 1); важн[р['акцент']] = 1.0
    # тонкое обязано быть важным при любой сетке: линии, полоса или пятно внутри клетки, глаза и рот найденных лиц
    dEт = np.sqrt((((р['тон'][..., 1, :] - р['тон'][..., 0, :]) * ВЕС_ЦВЕТА) ** 2).sum(-1))
    тонкое = (р['линия'] & (р['важность'] >= 0.4)) | ((р['вид'] == 4) & (dEт >= 0.15))
    for a_ in р['лица']:
        for (px, py) in [a_['точки_р'][i] for i in (0, 1, 3, 4)]:
            y_, x_ = int(py // S), int(px // S)
            if 0 <= y_ < H and 0 <= x_ < W: тонкое[y_, x_] = True
    важн = np.where(тонкое, np.maximum(важн, 0.7), важн).astype(np.float32)
    # вид акцента: 0 точка (рядом нет клеток той же краски), 1 штрих
    п_ = np.pad(л, 1, constant_values=-1); рядом = sum((п_[1 + a:1 + a + H, 1 + b:1 + b + W] == л) for a in (-1, 0, 1) for b in (-1, 0, 1)) - 1
    акц_вид = np.where(р['акцент'] & (рядом > 0), 1, 0).astype(np.uint8)
    np.savez_compressed(os.path.join(каталог, 'план.npz'), цвет2=ц(1), цвет3=ц(2), доля2=р['доли'][..., 1], доля3=р['доли'][..., 2],
                        сторона2=р['сторона'][..., 1], сторона3=р['сторона'][..., 2], вид2=вид2, подсетка=подсетка, подсетка_тон=подтон, акцент_вид=акц_вид, поле_rgb=р['поле_rgb'], поле_гладко=р['поле_гладко'], тон_rgb=р['тон_rgb'], тон_доля=р['тон_доля'], тон_буква=р['тон_буква'], тон_сторона=р['тон_сторона'], тон_вид=р['вид'], тонов=р['тонов'], внутри_тон=р['внутри_тон'], полоса_угол=р['полоса_угол'], краски=р['краски'], доли=р['доли'], раскладка=р['раскладка'], угол_шва=р['угол_шва'], фигура=фигура, угол=р['угол'].astype(np.float32),
                        сила_угла=р['сила_угла'].astype(np.float32), важность=важн, важность_сырая=р['важность'].astype(np.float32),
                        край_г=р['край_г'].astype(np.float32), край_в=р['край_в'].astype(np.float32),
                        акцент=р['акцент'], линия=р['линия'], глубина=глуб.astype(np.float32))
    доля_кр = np.bincount(л.ravel(), minlength=len(C)) / л.size; ср = (C * доля_кр[:, None]).sum(0)
    грунт = [int(v) for v in из_oklab(np.array([np.clip(ср[0] * 0.55, 0.22, 0.40), ср[1] * 0.6, ср[2] * 0.6]))]
    роды = р.get('палитра_род'); роды = [[int(v) for v in из_oklab(c)] for c in роды] if роды is not None else None
    план = dict(версия=3 if len(rgb) > 52 else 2, буквы=БУКВЫ[:len(rgb)], род=[int(v) for v in р['род']] if 'род' in р else None, роды=роды, S_раб=int(р.get('S', S)),
                пояснение_палитры='ПАЛИТРА (смена 6): буквы — строка, i-й знак = краска номер i (сетка.npy, пал.json, цвет2/3, номера в npz); '
                    'до 52 красок это A…Z a…z, как раньше; дальше 0…9 и латиница с диакритикой (Ā ā Ă …), всегда ОДИН знак Юникода. '
                    'Читать: буквы = план.json["буквы"] (нет ключа — прежние 52). род[i] — номер рода краски i: роды — краски разметки (RGB), '
                    'по ним размечены клетки, линии и акценты; тона одного рода — оттенки одной краски (свет, тень, переход), '
                    'клетка берёт тон своего рода, ближайший к её цвету. Можно класть тона рода одной кистью, подмешивая; '
                    'семьи — по-прежнему близкие краски вообще. S_раб — рабочих пикселей на клетку (8, при N > 128 — 4).',
                многоцвет=True, тона=True, s=sп, грунт=грунт, H=H, W=W, N=N, N_совет=int(р.get('N_совет', N)), красок=len(rgb), фон_буква=ФОН, фон_буквы=фон_буквы, есть_фон=bool(фон.any()),
                семьи=[[БУКВЫ[i] for i in с] for с in семьи(C)], зеркало=р['зеркало'], сходство_зеркала=round(float(р['сходство']), 3),
                лица=[dict(глаза=[[round(float(v) / S, 2) for v in a['точки_р'][i]] for i in (0, 1)],
                           рот=[[round(float(v) / S, 2) for v in a['точки_р'][i]] for i in (3, 4)],
                           ширина=round(float(a['ширина_р']) / S, 2)) for a in р['лица']],
                пояснение_поля='ПОЛЕ ЦВЕТА (смена 15, ключи только добавлены): поле_rgb[i,j] — свой цвет клетки для письма «масло» (RGB): в плавном месте (поле_гладко: средний цвет клетки ближе 0,03 к каждому из четырёх соседей, не акцент, один тон) — средний цвет клетки как есть, иначе главный тон тон_rgb[i,j,0]. Письмо берёт цвет хода с поля, а краски палитры (сетка.npy) остаются рисунком.',
                пояснение_тонов='СВОИ ТОНА КЛЕТКИ (смена 4, ключи только добавлены): тон_rgb[i,j,t] — RGB тона t (0 главный; 1, 2 — по убыванию доли; нет тона — повтор главного), тонов[i,j] — сколько их (1…3), тон_доля — доли площади, тон_буква — номер ближайшей краски палитры (буква = БУКВЫ[номер], −1 нет; у главного — краска клетки), тон_сторона — градусы от центра клетки к центру тяжести тона (x вправо, y вниз; nan — нет или тона не разнесены), тон_вид: 0 одна, 1 край (ступень, тона далеки), 2 переход тона (плавный спад или близкие тона: писать мягко), 3 вперемешку (фактура), 4 один тон внутри другого: внутри_тон — какой из двух первых тонов внутренний, полоса_угол — ось полосы 0…180° (линия, штрих через клетку) или nan — пятно (зрачок, блик, заклёпка). Тона взяты из пикселей клетки вместе со светом по форме; подсетка (H·s × W·s, s в этом файле) — номера красок палитры внутри клеток, подсетка_тон — номера тонов клетки там же (цвет = тон_rgb[i, j, номер]); акцент_вид: 0 точка, 1 штрих; в клетках вида 3 подсетка держит только главный тон (второй класть прядями по тон_буква и тон_доля); важность — выше 0,55 не больше ~12 % клеток плюс всё тонкое (линии, тон внутри тона, глаза и рот) не ниже 0,7 (важность_сырая — прежняя шкала); грунт — тёмный средний тон картинки (RGB). прежние ключи (цвет2/3 и др.) считаются из тех же тонов по буквам палитры, вид2 теперь по жёсткости края, а не по близости красок.',
                пояснение='цвет2/цвет3: буквы второй и третьей краски клетки (пусто — нет), доля2/доля3 — доли площади, сторона2/3 — угол от центра клетки к центру тяжести этой краски (градусы, x вправо, y вниз, nan — нет), вид2: 0 чёткая граница, 1 переход тона (краски близки), 2 вперемешку. То же числами: краски[i,j]: до 3 номеров палитры на мазок клетки (буква = БУКВЫ[номер], -1 — нет, первая — главная = сетка.npy), доли — их доли; раскладка: 0 одна краска, 1 ряд (краски по разные стороны шва, ход вдоль шва), 2 кончик (второй мало, с одного края), 3 смесь (вперемешку); угол_шва: градусы хода вдоль шва, вторая краска слева по ходу, nan — шва нет. угол: градусы, x вправо, y вниз, вдоль формы; край_г[i,j]: шов между (i,j) и (i,j+1); край_в[i,j]: между (i,j) и (i+1,j), '
                          'в единицах OKLab (мягкий < 0.03, жёсткий > 0.08); глубина: 0 дальнее … 1 поверх всего; точки лиц в клетках (x, y)')
    json.dump(план, open(os.path.join(каталог, 'план.json'), 'w'), ensure_ascii=False, indent=1)
    Image.fromarray(картинка(р, max(4, 480 // N))).save(os.path.join(каталог, 'сетка.png'))
    return g, пал, острова

# ---------- главный ход ----------
БУКВЫ = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
# смена 6: дальше — цифры и Latin Extended-A/B (по одному знаку Юникода: '<U1' и прежние проверки len(б) == 1 целы): 52 + 10 + 336 = 398
БУКВЫ = БУКВЫ + '0123456789' + ''.join(chr(c) for c in range(0x100, 0x250))

# ---------- смена 6: сколько красок на холсте ----------
БЮДЖЕТ = ((24, 24), (48, 40), (96, 64), (160, 80), (256, 96))     # N клеток → красок палитры (роды + тона); дальше 96
def красок_по_N(N):
    """Бюджет палитры по сетке (замер смены 6: ошибка клетки падает на 15–45 %, лишнее сливается само — тона ближе ΔE 0,02)."""
    xs, ys = zip(*БЮДЖЕТ); return int(round(np.interp(int(N), xs, ys)))

def разложить(путь, N=40, K=12, детали=1.25, связь=0.12, симметрия='авто', фаза=True, лица=True, контраст=0.6, объём=1.0, контур=False, по_предмету=True, сид=0, утолщение=1, сочность=0.7, метод='голоса', красок='авто', тонов_макс=3, N_совет=None):
    """Картинка любого размера и пропорций → сетка H×W клеток (N — по длинной стороне) с палитрой и планом для письма.
    Смена 6. K — краски РАЗМЕТКИ («роды»: по ним разметка, чистка, линии, акценты — как раньше). красок — сколько всего красок
    палитры: каждый род делится на тона по клеткам, клетка берёт тон своего рода, ближайший к её цвету. 'авто' — по сетке
    (красок_по_N: 24 → 24, 48 → 40, 96 → 64, 160 → 80, 256+ → 96); число — столько (не меньше родов); 0 или None — без тонов
    (прежняя палитра). Тона ближе ΔE 0,02 сливаются: у плоской графики красок остаётся меньше бюджета.
    тонов_макс — потолок своих тонов клетки (1 — мелкая клетка одним тоном: при клетке холста < 9 px; 2 — при 9–12 px; 3 — от 13 px).
    N_совет — если уже известен (не считать заново)."""
    global S
    if N in ('авто', None, 0) or N_совет is None: N_совет = подобрать_N(путь, лица) if N_совет is None else N_совет
    if N in ('авто', None, 0): N = N_совет
    rgb, альфа = загрузить(путь) if isinstance(путь, str) else (np.asarray(путь, float), None)
    if по_предмету: rgb, альфа, _ = по_фигуре(rgb, альфа, N)
    S = выбрать_S(N, *rgb.shape[:2])
    # 0) лица: маленькая сеть даёт рамку и 5 точек
    лица_ = []
    if лица:
        import лица as Л
        лица_ = Л.найти_лица(rgb)
    # 1) зеркальная ось ищется на всей картинке; если найдена — кадр берётся симметрично вокруг неё
    h0, w0 = rgb.shape[:2]; к = 192 / max(h0, w0)
    ось_x, сходство = ось_симметрии(в_oklab(растр(rgb, max(8, round(h0 * к)), max(8, round(w0 * к)))))
    зерк = (сходство >= 0.86) if симметрия == 'авто' else bool(симметрия)
    кд, акд, (x0к, y0к), (H, W) = кадр(rgb, альфа, N, ось_x * w0 if зерк else None)
    Rh, Rw = H * S, W * S
    раст = растр(кд, Rh, Rw); lab0 = в_oklab(раст)
    гладко = None
    if утолщение:                                               # только для фото и живописи: у плоской графики и текста
        гладко = сгладить(lab0, шагов=2 * S); ф0 = np.sqrt((((lab0 - гладко) * ВЕС_ЦВЕТА) ** 2).sum(-1)).mean()   # линии уже нужной толщины
        if ф0 >= 0.004: lab0 = в_oklab(утолстить(раст, утолщение)); гладко = None
    альфа_р = None if акд is None else np.asarray(Image.fromarray((акд * 255).astype(np.uint8)).resize((Rw, Rh), Image.BOX), float) / 255
    lab = гладко if гладко is not None else сгладить(lab0, шагов=2 * S)
    # значимость по лицам: овал лица 0.6, глаза и рот 1.0 (в рабочих пикселях)
    знач = np.zeros((Rh, Rw)); мx, мy = Rw / кд.shape[1], Rh / кд.shape[0]; yy, xx = np.mgrid[0:Rh, 0:Rw] + 0.5
    for a in лица_:
        x, y, w_, h_ = a['рамка']; cx, cy = (x + w_ / 2 - x0к) * мx, (y + h_ / 2 - y0к) * мy
        овал = ((xx - cx) / (0.55 * w_ * мx)) ** 2 + ((yy - cy) / (0.6 * h_ * мy)) ** 2
        знач = np.maximum(знач, 0.6 * np.clip(1.6 - овал, 0, 1))
        т = (a['точки'] - np.array([x0к, y0к])) * np.array([мx, мy]); a['точки_р'] = т; a['ширина_р'] = w_ * мx
        for i, (px, py) in enumerate(т):
            if i == 2: continue
            r = (0.17 if i < 2 else 0.12) * w_ * мx
            знач = np.maximum(знач, np.exp(-((xx - px) ** 2 + (yy - py) ** 2) / (2 * r * r)))
        (ax, ay), (bx, by) = т[3], т[4]                       # рот — отрезок между углами
        tt = np.clip(((xx - ax) * (bx - ax) + (yy - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2 + 1e-9), 0, 1)
        dd = (xx - ax - tt * (bx - ax)) ** 2 + (yy - ay - tt * (by - ay)) ** 2
        знач = np.maximum(знач, np.exp(-dd / (2 * (0.10 * w_ * мx) ** 2)))
    # местный контраст в значимых местах: пиксель-арт преувеличивает черты
    if контраст and знач.any():
        дальн = ndi.gaussian_filter(lab[..., 0], S * 1.5)
        lab = lab.copy(); lab[..., 0] = np.clip(lab[..., 0] + контраст * знач * (lab[..., 0] - дальн), 0, 1)
    # 2) веса деталей: чем сильнее пиксель отличается от своей округи в масштабе клетки, тем весомее его голос
    #    (тонкая контрастная линия шириной в треть клетки перевешивает свою округу и получает клетку целиком)
    округа = ndi.gaussian_filter(lab, (S * 1.0, S * 1.0, 0))
    отлич = np.sqrt((((lab - округа) * ВЕС_ЦВЕТА) ** 2).sum(-1))
    #    в фактуре (мех, листва, мазки) «деталей» слишком много, чтобы каждая была важной: сила детали делится
    #    на уровень фактуры вокруг — одинокая линия на гладком остаётся сильной, шерстинка в шерсти слабеет
    #    уровень фактуры — то, что убрало сглаживание (у рисованной графики и текста оно не убирает ничего)
    фактура = ndi.gaussian_filter(np.sqrt((((lab0 - lab) * ВЕС_ЦВЕТА) ** 2).sum(-1)), S * 2.0)
    отлич = отлич / (1 + (фактура / 0.02) ** 2)
    вес = (0.04 + отлич) ** (детали * (1 + 0.3 * знач))
    # 3) палитра: голосуют плоские места (на краях цвет — смесь двух соседей, такой краски в картине нет),
    #    значимые места (лица) весят больше
    gy, gx = np.gradient(lab, axis=(0, 1))
    перепад = np.sqrt(((gy * ВЕС_ЦВЕТА) ** 2 + (gx * ВЕС_ЦВЕТА) ** 2).sum(-1))
    плоск = np.exp(-(перепад / 0.02) ** 2)
    вес_пал = (0.4 + плоск) * (1 + 1.2 * np.clip(отлич / 0.22, 0, 1)) * (1 + 5 * знач)
    Cл = None
    if (знач >= 0.5).sum() > 30:                                  # лицу — свои 3 краски (ряд кожи не тонет в фоне)
        м_л = знач >= 0.5
        Cл = палитра_из(lab[м_л][None], (0.05 + плоск[м_л])[None], 3, сид)
    C = палитра_из(lab, вес_пал, K, сид)
    if Cл is not None: C = np.concatenate([Cл, C])
    n0 = len(C); C = слить_близкие(C); n1 = len(C); C = без_смесей(C, lab, плоск); счёт_пал = (n0, n1, len(C))
    # 4) фаза сетки: сдвиг растра на полклетки, при котором клетки чище всего (края ложатся на швы)
    if метод == 'смесь':                                         # палитра своя, границы клеток — суперпикселями
        import суперпиксели as СП
        _, _, _, V, D, _ = СП.разложить_сп(lab, H, W, len(C), важн=знач, вес_цвета=tuple(ВЕС_ЦВЕТА), сид=сид, палитра=C)
        лучш = (float(V.max(-1).mean()), 0, 0, V, D)
    elif метод == 'суперпиксели':                                  # метод Gerstner 2012: клетка = суперпиксель, палитра отжигом
        import суперпиксели as СП
        _, C, _, V, D, _ = СП.разложить_сп(lab, H, W, K + (2 if Cл is not None else 0), важн=знач, вес_цвета=tuple(ВЕС_ЦВЕТА), сид=сид)
        счёт_пал = (len(C),) * 3; лучш = (float(V.max(-1).mean()), 0, 0, V, D)
    else:
        лучш = None
        сдвиги = [0, S // 2] if фаза else [0]
        for dy in сдвиги:
            for dx in ([0] if зерк else сдвиги):
                V, D = голоса(lab, вес, C, dy, dx)
                чист = float(V.max(-1).mean())
                if лучш is None or чист > лучш[0] + 0.004: лучш = (чист, dy, dx, V, D)
    чист, dy, dx, V, D = лучш
    if dy or dx:
        def сдв(a):                                              # сдвиг без заворота: край повторяется
            if dy: a = np.concatenate([a[dy:], np.repeat(a[-1:], dy, 0)], 0)
            if dx: a = np.concatenate([a[:, dx:], np.repeat(a[:, -1:], dx, 1)], 1)
            return a
        lab, lab0, отлич, знач, плоск = сдв(lab), сдв(lab0), сдв(отлич), сдв(знач), сдв(плоск)
        if альфа_р is not None: альфа_р = сдв(альфа_р)
        for a in лица_: a['точки_р'] = a['точки_р'] - np.array([dx, dy])
    U = цена(V, D)
    кл = lambda a: a.reshape(H, S, W, S, *a.shape[2:]).mean((1, 3))
    клет = кл(lab)
    # 5) зеркальные пары: клетки, чьи зеркальные цвета близки, размечаются одинаково
    пары = None
    if зерк:
        разн = np.sqrt((((клет - клет[:, ::-1]) * ВЕС_ЦВЕТА) ** 2).sum(-1))
        пары = ndi.binary_opening(разн < 0.10, КРЕСТ) | (разн < 0.05)
        пары = пары & пары[:, ::-1]
    # 6) важность клетки: сила детали в ней
    знач_кл = знач.reshape(H, S, W, S).max((1, 3))
    важн = np.clip(отлич.reshape(H, S, W, S).max((1, 3)) / 0.30 + 0.6 * знач_кл, 0, 1)
    if зерк: важн = np.where(пары, np.maximum(важн, важн[:, ::-1]), важн)
    л = разметить(U, связь * (1 - 0.6 * знач_кл), пары)
    лп = ближайшая(lab, C).reshape(Rh, Rw)
    графика = float(фактура.mean()) < 0.004                     # рисованная графика: каждое пятнышко — замысел автора
    л, n_акц, защита = акценты(л, лп, отлич, C, важн, пары, порог=0.14)
    жур = {}
    if лица_: л, жур['глаза'] = глаза(л, лп, C, лица_, важн, защита)
    л = чистка(л, U, важн, пары=пары, защита=защита)
    альфа_кл = None if альфа_р is None else кл(альфа_р)
    фигура = фон_и_фигура(л, клет, альфа_кл)
    край_г, край_в = швы(lab)
    л_до, C_до = л.copy(), np.asarray(C).copy(); сдвиг_света = None
    if объём:
        л, C = свет_по_форме(л, C, клет, lab0, лп, плоск > 0.5, фигура, край_г, край_в, объём, жур, контур)
        л, C = слить_метки(л, C)
        C = np.asarray(C)
        # свет по форме выдуман: в пикселях его нет. Чтобы клетки разбирались на тона вместе со светом, тот же сдвиг тона
        # добавляется пикселям; внутри каждой освещённой поверхности он размыт на полклетки — граница света и тени
        # получает переход тона внутри клетки
        Δ = C[л] - C_до[л_до]
        if np.abs(Δ).max() > 1e-6:
            сдвиг_света = np.repeat(np.repeat(Δ, S, 0), S, 1); осв = жур.get('освещено'); пов = жур.get('пов')
            for p in (np.unique(пов[осв]) if осв is not None and осв.any() else ()):
                м = (пов == p) & осв; ys, xs = np.nonzero(м); y0, y1, x0, x1 = max(0, ys.min() - 1), min(H, ys.max() + 2), max(0, xs.min() - 1), min(W, xs.max() + 2)
                мп = np.repeat(np.repeat(м[y0:y1, x0:x1], S, 0), S, 1).astype(float); кус = сдвиг_света[y0 * S:y1 * S, x0 * S:x1 * S]
                раз = ndi.gaussian_filter(кус * мп[..., None], (S * 0.5, S * 0.5, 0)) / np.maximum(ndi.gaussian_filter(мп, S * 0.5), 1e-6)[..., None]
                сдвиг_света[y0 * S:y1 * S, x0 * S:x1 * S] = np.where(мп[..., None] > 0, раз, кус)
    if сдвиг_света is not None:                                  # сдвиг — только пикселям самой поверхности, не чужой краске в той же клетке
        своя = np.sqrt((((lab - np.repeat(np.repeat(C_до[л_до], S, 0), S, 1)) * ВЕС_ЦВЕТА) ** 2).sum(-1)) < 0.10
        сдвиг_света = сдвиг_света * своя[..., None]
    # перенумеровать: убрать неиспользованные краски, палитра — по убыванию площади
    исп, счёт = np.unique(л, return_counts=True)
    порядок = исп[np.argsort(-счёт)]
    карта = -np.ones(len(C), int); карта[порядок] = np.arange(len(порядок))
    л = карта[л]; C_пикс = C[порядок]                            # палитра, как она есть в пикселях (для разбора клеток на тона)
    л_род, C_род = л, C_пикс; род = np.arange(len(C_пикс))
    K_всего = красок_по_N(N) if красок == 'авто' else int(красок or 0)
    if K_всего > len(C_пикс):                                    # смена 6: роды делятся на тона (разметка, линии, чистка — по родам)
        л, C_пикс, род = тона_родов(lab if сдвиг_света is None else lab + сдвиг_света, л_род, C_род, K_всего, сид, графика=графика)
        # тона одного рода, которые после «сочно» дают одну краску (чёрный у предела кисти), — одна краска
        rgb_ = из_oklab(сочно(C_пикс, сочность)); карта = np.arange(len(C_пикс)); видел = {}
        for k in range(len(C_пикс)):
            ключ = (int(род[k]), *map(int, rgb_[k])); карта[k] = видел.setdefault(ключ, k)
        if (карта != np.arange(len(C_пикс))).any():
            ост = np.unique(карта); нов = -np.ones(len(C_пикс), int); нов[ост] = np.arange(len(ост))
            л = нов[карта[л]]; C_пикс = C_пикс[ост]; род = род[ост]
    C = сочно(C_пикс, сочность)                                   # пиксель-арт любит звонкую краску; предел кисти движка: L 28…245
    угол, сила = направления(lab)
    п = np.pad(л_род, 1, constant_values=-1)
    таких = sum((п[1 + a:1 + a + H, 1 + b:1 + b + W] == л_род) for a in (-1, 0, 1) for b in (-1, 0, 1))
    акц = защита & (таких <= 2)
    # акцент — редкая густая точка (зрачок, блик): на лице только у глаз и рта, всего не больше 1 % клеток (самые важные)
    акц &= ~((знач_кл > 0.25) & (знач_кл < 0.9))
    мера_акц = max(4, H * W // 100) if N > 32 else max(2, H * W // 200)      # на малой сетке акцент крупнее детали: их ещё меньше
    if акц.sum() > мера_акц:
        пор = np.sort(важн[акц])[-мера_акц]; акц &= важн >= пор
    з = загрузки(lab if сдвиг_света is None else lab + сдвиг_света, lab0 if сдвиг_света is None else lab0 + сдвиг_света, л, C_пикс, тонов_макс=тонов_макс)
    з['тон'] = сочно(з['тон'], сочность).astype(np.float32); з['тон_rgb'] = из_oklab(з['тон'])
    # смена 15, поле цвета: свой цвет клетки для письма «масло». В плавном месте (все швы клетки мягкие: небо, вода, свет
    # по стене) это средний цвет клетки как есть — палитра там режет переход на полосы, и прижимать цвет к краске палитры
    # (как у тон_rgb, не дальше 0,07) значит оставить ступень на границе красок. В остальных местах — главный тон клетки.
    # мягкость шва здесь меряется по средним цветам соседних клеток, а не по пикселям у границы (край_г/край_в): шум
    # матрицы на плавном небе даёт пиксельным швам 0,07 и больше, а средние клеток его гасят
    ср_ = з['среднее'] * ВЕС_ЦВЕТА; dг = np.linalg.norm(ср_[:, 1:] - ср_[:, :-1], axis=-1); dв = np.linalg.norm(ср_[1:] - ср_[:-1], axis=-1)
    шов = np.zeros((H, W), np.float32)
    шов[:, :-1] = np.maximum(шов[:, :-1], dг); шов[:, 1:] = np.maximum(шов[:, 1:], dг)
    шов[:-1] = np.maximum(шов[:-1], dв); шов[1:] = np.maximum(шов[1:], dв)
    гладко = (шов < ПОЛЕ_МЯГКО) & ~акц & (з['тонов'] == 1)
    з['поле_гладко'] = гладко
    з['поле_rgb'] = np.where(гладко[..., None], из_oklab(сочно(з.pop('среднее'), сочность)), з['тон_rgb'][..., 0, :]).astype(np.uint8)
    р = dict(N_совет=N_совет, метки=л, палитра_lab=C, палитра=из_oklab(C), акцент=акц, линия=линии(л_род), метки_род=л_род, род=род, палитра_род=сочно(C_род, сочность), S=S, N=N, H=H, W=W, фигура=фигура,
             угол=угол, сила_угла=сила, важность=важн, зеркало=bool(зерк), сходство=сходство, ось_x=ось_x, фаза=(dy, dx),
             чистота=чист, клетки_lab=клет, исходник=из_oklab(lab0), пары=пары, край_г=край_г, край_в=край_в, журнал=жур,
             акцентов=n_акц, счёт_пал=счёт_пал, фактура=float(фактура.mean()), графика=графика, лица=лица_, значимость_пикс=знач)
    р.update(з); return р

# ---------- смена 6: тона внутри родов (большая палитра без каши) ----------
def тона_родов(lab, л, C, K_всего, сид=0, слить=0.02, графика=False, мин_клеток=3):
    """Каждая краска разметки (род) делится на тона по клеткам: тон клетки — средний цвет её пикселей своего рода
    (не смесь с соседней краской). Число тонов рода ∝ разбросу клеток рода вокруг краски (доля бюджета K_всего).
    Тона ближе `слить` (ΔE OKLab, цветность ×1,6) сливаются; тон меньше `мин_клеток` клеток уходит в ближайший тон рода.
    графика (логотип, текст): сливать до 0,06 и тон не меньше 3 % клеток рода — сглаженный край буквы не даёт «грязного»
    тона. Возвращает метки тонов, палитру тонов (OKLab) и род каждого тона."""
    if графика: слить = max(слить, 0.06)
    H, W = л.shape; K0 = len(C); Wв = ВЕС_ЦВЕТА
    лп = ближайшая(lab, C).reshape(lab.shape[:2])
    кл = ((np.arange(lab.shape[0]) // S)[:, None] * W + (np.arange(lab.shape[1]) // S)[None])
    свой = (лп == л.ravel()[кл]).ravel(); кл = кл.ravel(); X = lab.reshape(-1, 3)
    n = np.bincount(кл, свой, H * W); μ = np.stack([np.bincount(кл, свой * X[:, i], H * W) for i in range(3)], 1) / np.maximum(n, 1)[:, None]
    гл = л.ravel(); μ = np.where(n[:, None] > 0, μ, C[гл]); Xw = μ * Wв
    sse = np.bincount(гл, ((Xw - (C * Wв)[гл]) ** 2).sum(1), K0)
    доп = K_всего - K0; доля = sse / max(sse.sum(), 1e-12) * доп
    m = np.floor(доля).astype(int); ост = доп - m.sum()
    if ост > 0: m[np.argsort(-(доля - m))[:ост]] += 1
    m = np.minimum(m + 1, np.bincount(гл, minlength=K0))       # не больше тонов, чем клеток
    rng = np.random.default_rng(сид); центры = []; род = []; метки = np.zeros(H * W, int)
    for k in range(K0):
        idx = np.nonzero(гл == k)[0]
        if not len(idx): центры.append(C[k] * Wв); род.append(k); continue
        P = Xw[idx]; c = [C[k] * Wв]
        d = ((P - c[0]) ** 2).sum(1)
        for _ in range(m[k] - 1):                                 # затравка «самый далёкий» (как палитра_из)
            i = int(d.argmax()); c.append(P[i]); d = np.minimum(d, ((P - P[i]) ** 2).sum(1))
        c = np.array(c)
        for _ in range(12):
            л_ = ((P[:, None] - c[None]) ** 2).sum(-1).argmin(1)
            сч = np.bincount(л_, minlength=len(c)); с2 = np.stack([np.bincount(л_, P[:, i], len(c)) for i in range(3)], 1)
            c = np.where(сч[:, None] > 0, с2 / np.maximum(сч, 1)[:, None], c)
        # слить почти одинаковые тона, потом убрать тона из горстки клеток
        ост_ = [0]
        for j in range(1, len(c)):
            if min(np.linalg.norm(c[j] - c[q]) for q in ост_) >= слить: ост_.append(j)
        c = c[ост_]; л_ = ((P[:, None] - c[None]) ** 2).sum(-1).argmin(1)
        мин_ = max(мин_клеток, int(np.ceil(0.03 * len(idx))) if графика else 0)
        сч = np.bincount(л_, minlength=len(c))
        if len(c) > 1 and (сч < мин_).any():
            держать = сч >= мин_; держать[0] |= not держать.any()
            c = c[держать]; л_ = ((P[:, None] - c[None]) ** 2).sum(-1).argmin(1)
        метки[idx] = len(центры) + л_; центры.extend(list(c)); род.extend([k] * len(c))
    C2 = np.array(центры) / Wв; род = np.array(род)
    исп, счёт = np.unique(метки, return_counts=True); пор = исп[np.argsort(-счёт)]
    карта = -np.ones(len(C2), int); карта[пор] = np.arange(len(пор))
    return карта[метки].reshape(H, W), C2[пор], род[пор]

# ---------- число клеток по умолчанию — от содержимого картинки ----------
РЯД_N = (24, 32, 40, 48, 56, 64, 80)    # Den: много клеток — «раскраска по пикселям»; эталон — логотип на 24–42 клетках. Больше 80 — только ползунком
def подобрать_N(путь, лица=True, доля=0.87, подробно=False, веса=True, польза=0.5, на_лицо=14):
    """Наименьшее N (клеток по длинной стороне), при котором рисунок ещё держится.
    С лицом: на ширину самого крупного лица нужно около 16 клеток (глаз 2×2 с бликом, рот, тень носа).
    Без лица: картинку без фактуры (после сглаживания) усредняем по клеткам и смотрим, какая доля её формы уцелела;
    берётся наименьшее N, где уцелело не меньше «доли» от того, что уцелело бы при 96."""
    rgb, альфа = загрузить(путь) if isinstance(путь, str) else (np.asarray(путь, float), None)
    h, w = rgb.shape[:2]; жур = {}
    if лица:
        import лица as Л
        лл = Л.найти_лица(rgb)
        if лл:
            шир = max(a['рамка'][2] for a in лл); n = на_лицо * max(h, w) / шир; жур['лицо'] = round(float(n), 1)
            if n <= 1.2 * РЯД_N[-1]:                              # лицо мельче — оно не главный предмет кадра (толпа, фигура в рост)
                N = next((v for v in РЯД_N if v >= min(n, РЯД_N[-1])), РЯД_N[-1]); return (N, жур) if подробно else N
    к = 384 / max(h, w); R0 = в_oklab(растр(rgb, max(8, round(h * к)), max(8, round(w * к)))); R = сгладить(R0, 12) * ВЕС_ЦВЕТА
    Rh, Rw = R.shape[:2]; им = Image.fromarray
    # вес места: фактура (мех, толпа, мазки) клеток не требует; заметное пятно (отличается от дальней округи) и середина
    # кадра весят больше — главный предмет решает, а не большие ровные массы
    ф = ndi.gaussian_filter(np.sqrt(((R0 * ВЕС_ЦВЕТА - R) ** 2).sum(-1)), 6.0)
    зам = np.sqrt(((R - ndi.gaussian_filter(R, (Rh / 5, Rw / 5, 0), mode='nearest')) ** 2).sum(-1)); зам = ndi.gaussian_filter(зам, 4.0); зам = np.clip(зам / max(np.percentile(зам, 95), 1e-6), 0, 1)
    yy, xx = np.mgrid[0:Rh, 0:Rw]; центр = np.exp(-(((xx - Rw / 2) / (0.45 * Rw)) ** 2 + ((yy - Rh / 2) / (0.45 * Rh)) ** 2) / 2)
    вес = (0.25 + зам) * (0.5 + 0.5 * центр) / (1 + (ф / 0.02) ** 2) if веса else np.ones((Rh, Rw))
    R = R - (R * вес[..., None]).sum((0, 1)) / вес.sum()
    полн = max((вес[..., None] * R ** 2).sum(), 1e-9)
    def уцелело(N):
        """Доля формы, уцелевшая в сетке N: при одной краске на клетку или при двух тонах на клетку (загрузка кисти)."""
        H, W = размер_сетки(Rh, Rw, N); s = 4
        мал = np.stack([np.asarray(им(R[..., c].astype(np.float32)).resize((W * s, H * s), Image.BOX if W * s <= Rw else Image.BILINEAR), float) for c in range(3)], -1)
        вк = np.asarray(им(вес.astype(np.float32)).resize((W, H), Image.BOX), float).ravel()
        X = мал.reshape(H, s, W, s, 3).transpose(0, 2, 1, 3, 4).reshape(H * W, s * s, 3)
        _, _, _, _, E1, E2, _ = тона_клеток(X.astype(np.float32), три=False)
        # ошибка внутри клеток при одном тоне и при двух; плюс то, что потеряно уже при сжатии до 4 пикселей на клетку
        d1 = (вк * E1 ** 2).sum() / вк.sum(); d2 = (вк * E2 ** 2).sum() / вк.sum()
        бол = np.stack([np.asarray(им(мал[..., c].astype(np.float32)).resize((Rw, Rh), Image.BILINEAR), float) for c in range(3)], -1)
        ост = (вес[..., None] * (R - бол) ** 2).sum() / вес.sum(); вся = полн / вес.sum()
        return 1 - np.sqrt((d1 + ост) / вся), 1 - np.sqrt((d2 + ост) / вся)
    у = {N: уцелело(N) for N in РЯД_N + (160,)}
    жур['уцелело'] = {k: round(float(v[0]), 3) for k, v in у.items()}; жур['с загрузками'] = {k: round(float(v[1]), 3) for k, v in у.items()}
    # загрузка в два тона доносит до холста около половины того, что обещает схема (справка по движку: 0,6–0,9 разницы
    # тонов при клетке от 13 px и неточные доли) — поэтому в зачёт идёт половина её прибавки
    зачёт = {k: v[0] + польза * (v[1] - v[0]) for k, v in у.items()}; жур['зачёт'] = {k: round(float(v), 3) for k, v in зачёт.items()}
    N = next((N for N in РЯД_N if зачёт[N] >= доля * у[160][0]), РЯД_N[-1])
    return (N, жур) if подробно else N

def наивно(путь, N=40, K=12):
    """Точка отсчёта: как в опыте_1 — среднее клетки и обычный k-средних."""
    rgb, альфа = загрузить(путь); кд, _, _, (H, W) = кадр(rgb, альфа, N)
    lab = в_oklab(растр(кд, H, W))
    X = lab.reshape(-1, 3); rng = np.random.default_rng(0); C = X[rng.choice(len(X), K, replace=False)]
    for _ in range(40):
        л = ((X[:, None] - C[None]) ** 2).sum(-1).argmin(1)
        C = np.array([X[л == k].mean(0) if (л == k).any() else C[k] for k in range(K)])
    return из_oklab(C)[л.reshape(H, W)]

def картинка(р, кл=12):
    return np.kron(р['палитра'][р['метки']], np.ones((кл, кл, 1), np.uint8))

if __name__ == '__main__':
    путь = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 40; K = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    р = разложить(путь, N, K)
    print({k: р[k] for k in ('зеркало', 'сходство', 'ось_x', 'фаза', 'чистота')}, len(р['палитра']))
    сохранить(р, sys.argv[4] if len(sys.argv) > 4 else f'./{os.path.splitext(os.path.basename(путь))[0]}_N{N}')
