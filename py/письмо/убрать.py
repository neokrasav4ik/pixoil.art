# Ф7 «Убрать предмет» (шаг 7б, смена 139): отмеченное место живописец пишет так, будто предмета там не было, — продолжением
# соседних форм. Здесь до плана меняется то, что художник видит: натура и карта областей в месте предмета. Дальше пишет
# обычный план: соседние формы проходят через место своими ходами, своей кистью и своим направлением; отдельного «замазать
# фоном» нет.
#
# Чем место продолжается. Не размывом краёв (он даёт мыльное пятно) и не цветом соседа (он рвёт линию горизонта за столбом), а
# соответствием: каждой точке места находится точка натуры, чья округа (7×7) лучше всего продолжает то, что уже стоит вокруг,
# — от грубого масштаба, где место уже кисти, к мелкому; на каждом масштабе место собирается из всех накрывающих его округ и
# поиск повторяется (Wexler, Shechtman, Irani 2007; поиск — PatchMatch, Barnes 2009, все точки разом). Итог — поле «откуда
# взята точка», и одним полем переносятся и цвет, и области, и пятна масс, и направления: форма, тон и ход мазка продолжаются
# согласованно. Остаток разницы тона на границе места (небо светлеет к горизонту) разливается внутрь гармонически.
import math
import numpy as np
from scipy import ndimage as ndi

РАДИУС = 3            # полуразмер округи, px уровня
МЕСТО = (120.0, 10.0)      # цена дальнего источника (по высоте, по ширине; ΔE² на длинную сторону): небо продолжается небом той же высоты, а не песком снизу
ШАГ = 4               # самый мелкий уровень поиска — клетка 4 px холста; мельче — перенос мелочи натуры тем же полем


def _лаб(rgb8):
    a = np.asarray(rgb8, np.float32) / 255.0; л = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]], np.float32)
    X = (л @ M.T) / np.array([0.95047, 1.0, 1.08883], np.float32); f = np.where(X > 0.008856, np.cbrt(np.maximum(X, 0.0)), 7.787 * X + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1).astype(np.float32)


def _ужать(a, n=2):
    """среднее по клеткам n×n (край повторяется)."""
    h, w = a.shape[:2]; H, W = -(-h // n), -(-w // n); a = np.pad(a, ((0, H * n - h), (0, W * n - w)) + ((0, 0),) * (a.ndim - 2), mode='edge')
    return a.reshape(H, n, W, n, *a.shape[2:]).mean((1, 3))


def _растянуть(a, H, W):
    h, w = a.shape[:2]; y = np.clip((np.arange(H) + 0.5) * h / H - 0.5, 0, h - 1); x = np.clip((np.arange(W) + 0.5) * w / W - 0.5, 0, w - 1)
    y0 = np.floor(y).astype(int); x0 = np.floor(x).astype(int); y1 = np.minimum(y0 + 1, h - 1); x1 = np.minimum(x0 + 1, w - 1)
    fy = (y - y0).astype(np.float32).reshape(-1, 1, *(1,) * (a.ndim - 2)); fx = (x - x0).astype(np.float32).reshape(1, -1, *(1,) * (a.ndim - 2))
    return (a[y0][:, x0] * (1 - fx) + a[y0][:, x1] * fx) * (1 - fy) + (a[y1][:, x0] * (1 - fx) + a[y1][:, x1] * fx) * fy


def гармонично(A, дыра):
    """значения A вокруг дыры → внутрь: решение Лапласа (A — h×w×c, края холста — отражение)."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.linalg import splu
    h, w = дыра.shape; ys, xs = np.nonzero(дыра); n = len(ys); A = A.copy()
    if n == 0: return A
    ном = -np.ones((h, w), np.int64); ном[ys, xs] = np.arange(n); стр, стл, зн = [], [], []; b = np.zeros((n, A.shape[2])); д = np.zeros(n)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        yy, xx = ys + dy, xs + dx; вн = (yy >= 0) & (yy < h) & (xx >= 0) & (xx < w); i = np.nonzero(вн)[0]; д[i] += 1; k = ном[yy[i], xx[i]]; внутри = k >= 0
        стр.append(i[внутри]); стл.append(k[внутри]); зн.append(-np.ones(int(внутри.sum()))); j = i[~внутри]; b[j] += A[yy[j], xx[j]]
    стр.append(np.arange(n)); стл.append(np.arange(n)); зн.append(д + 1e-6)
    м = splu(csr_matrix((np.concatenate(зн), (np.concatenate(стр), np.concatenate(стл))), shape=(n, n)).tocsc())
    A[ys, xs] = м.solve(b); return A


def _уровень(I, дыра, можно, поле, кругов, rng, вес_места, догадка=1.0):
    """один масштаб: I — натура с начальной заливкой дыры; можно — центры округ, которые не трогают дыру; поле — (Y, X) источника
    каждой точки с прошлого масштаба или None. → (I, поле, ошибка округ)."""
    r = РАДИУС; h, w = дыра.shape; dy, dx = [v.ravel() for v in np.mgrid[-r:r + 1, -r:r + 1]]
    зона = ndi.binary_dilation(дыра, np.ones((2 * r + 1, 2 * r + 1), bool)); ty, tx = np.nonzero(зона); n = len(ty); ном = -np.ones((h, w), np.int64); ном[ty, tx] = np.arange(n)
    Ty, Tx = np.clip(ty[:, None] + dy, 0, h - 1), np.clip(tx[:, None] + dx, 0, w - 1)
    вг = 1.3 ** (-ndi.distance_transform_edt(дыра)).astype(np.float32)          # точнее у границы места: там стоит настоящая натура
    своё = ~дыра[Ty, Tx]; вес_ = np.maximum(вг[Ty, Tx], 1e-3)
    иy, иx = np.nonzero(можно); дл = float(max(h, w))
    if поле is None:          # начало: ближайшая точка натуры, с разбросом
        _, (by, bx) = ndi.distance_transform_edt(~можно, return_indices=True); sy, sx = by[ty, tx], bx[ty, tx]
        сл = rng.random(n) < 0.5; k = rng.integers(0, len(иy), n); sy = np.where(сл, иy[k], sy); sx = np.where(сл, иx[k], sx)
    else:
        sy, sx = np.clip(поле[0][ty, tx], 0, h - 1), np.clip(поле[1][ty, tx], 0, w - 1); пл = ~можно[sy, sx]
        if пл.any(): _, (by, bx) = ndi.distance_transform_edt(~можно, return_indices=True); sy, sx = np.where(пл, by[sy, sx], sy), np.where(пл, bx[sy, sx], sx)

    def мера(i, cy, cx, P):
        d = I[np.clip(cy[:, None] + dy, 0, h - 1), np.clip(cx[:, None] + dx, 0, w - 1)] - P[i]
        return ((d * d).sum(2) * вес[i]).sum(1) + (вес_места[0] * (cy - ty[i]) ** 2 + вес_места[1] * (cx - tx[i]) ** 2) / (дл * дл)

    for круг in range(кругов):
        # на самом грубом масштабе заливка — только догадка: первые круги округи сравниваются по настоящей натуре вокруг
        # места, догадка входит в меру постепенно (иначе гладкая заливка находит гладкое: тротуар на месте листвы)
        дг = min(1.0, догадка + (1.0 - догадка) * круг / max(1.0, 0.6 * кругов)); вес = np.where(своё, вес_, дг * вес_); вес = вес / вес.sum(1, keepdims=True)
        P = I[Ty, Tx]; D = мера(np.arange(n), sy, sx, P)

        def попробовать(cy, cx, i):
            ок = (cy >= 0) & (cy < h) & (cx >= 0) & (cx < w); ок[ок] &= можно[cy[ок], cx[ок]]; ок &= (cy != sy[i]) | (cx != sx[i]); i = i[ок]; cy, cx = cy[ок], cx[ок]
            if not len(i): return
            d = мера(i, cy, cx, P); л = d < D[i]; i = i[л]; D[i] = d[л]; sy[i] = cy[л]; sx[i] = cx[л]
        for проход in range(2):
            for ш_ in (4, 1) if проход else (8, 2, 1):
                for ay, ax in ((0, ш_), (0, -ш_), (ш_, 0), (-ш_, 0)):          # сосед нашёл хорошее место — примерить его же со сдвигом
                    yy, xx = ty + ay, tx + ax; вн = (yy >= 0) & (yy < h) & (xx >= 0) & (xx < w); i = np.nonzero(вн)[0]; k = ном[yy[i], xx[i]]; i, k = i[k >= 0], k[k >= 0]
                    попробовать(sy[k] - ay, sx[k] - ax, i)
            R = дл
            while R >= 1.5:          # случайный поиск вокруг найденного, круги всё у́же
                попробовать(np.round(sy + rng.uniform(-R, R, n)).astype(int), np.round(sx + rng.uniform(-R, R, n)).astype(int), np.arange(n)); R *= 0.4
        # место собирается из всех округ, что его накрывают; вес округи — по её ошибке
        σ2 = max(1.0, float(np.percentile(D, 75))); v = np.exp(-D / (2 * σ2)).astype(np.float32)[:, None] * вес * n
        внутри = (ty[:, None] + dy >= 0) & (ty[:, None] + dy < h) & (tx[:, None] + dx >= 0) & (tx[:, None] + dx < w); v = np.where(внутри, v, 0.0)
        ц = I[np.clip(sy[:, None] + dy, 0, h - 1), np.clip(sx[:, None] + dx, 0, w - 1)]; кл = (Ty * w + Tx).ravel(); Σ = np.bincount(кл, v.ravel(), h * w)
        G = np.stack([np.bincount(кл, (v * ц[..., c]).ravel(), h * w) for c in range(I.shape[2])], 1) / np.maximum(Σ, 1e-9)[:, None]; G = G.reshape(h, w, -1).astype(np.float32)
        I = np.where(дыра[..., None], G, I)
    Y, X = np.mgrid[0:h, 0:w]; Y[ty, tx] = sy; X[ty, tx] = sx; ош = np.zeros((h, w), np.float32); ош[ty, tx] = D
    return I, (Y, X), ош, G, зона


def _дотянуть(м, цель, ш=4):
    """предмет, торчащий из отметки: рядом с ней — точки, чей цвет в отметке встречается чаще, чем вокруг, и связанные с нею.
    Цвета сравниваются по гистограммам Lab (внутри отметки и в поясе за нею), порога на сам цвет нет."""
    I = _ужать(_лаб(цель), ш); мм = _ужать(м.astype(np.float32), ш) > 0.5
    if not мм.any(): return м
    R = 0.3 * math.sqrt(float(мм.sum())); d = ndi.distance_transform_edt(~мм); пояс = (d > R) & (d <= 3.0 * R)
    if not пояс.any(): return м
    я_ = (np.clip(I[..., 0] / 6.0, 0, 17).astype(int), np.clip((I[..., 1] + 100.0) / 8.0, 0, 25).astype(int), np.clip((I[..., 2] + 100.0) / 8.0, 0, 25).astype(int))
    def доли(q): A = np.zeros((18, 26, 26)); np.add.at(A, tuple(v[q] for v in я_), 1.0); return ndi.gaussian_filter(A, 0.8) / max(1.0, float(q.sum()))
    чаще = доли(мм)[я_] > 3.0 * доли(пояс)[я_] + 1e-4; мет, n = ndi.label(((d > 0) & (d <= 1.3 * R)) & ndi.binary_opening(чаще, np.ones((2, 2), bool)))
    if not n: return м
    # торчащий кусок предмета начинается у отметки и кончается недалеко от неё; что тянется дальше — форма за предметом (гора за головой)
    бл = ndi.minimum(d, мет, np.arange(1, n + 1)); дал = ndi.maximum(d, мет, np.arange(1, n + 1)); доб = np.isin(мет, 1 + np.nonzero((бл < 2.0) & (дал < R))[0])
    return м | (np.repeat(np.repeat(доб, ш, 0), ш, 1)[:м.shape[0], :м.shape[1]])


def место_предмета(маска, области, запас, цель=None):
    """место, которое пишется заново: отметка человека, дотянутая до предмета — области анализатора, лежащие в отметке больше
    чем наполовину, берутся целиком, если торчат из неё недалеко; плюс `запас` px — край предмета на фото размыт, и его кайма
    осталась бы призраком."""
    м = np.asarray(маска, bool); м = м if цель is None else _дотянуть(м, цель); пл = np.bincount(области[::2, ::2].ravel()); вн = np.bincount(области[::2, ::2][м[::2, ::2]].ravel(), minlength=len(пл))
    свои = np.nonzero((вн > 0.6 * пл) & (пл > 0))[0]; свои = свои[свои > 0]
    if len(свои): м = м | (np.isin(области, свои) & (ndi.distance_transform_edt(~м[::4, ::4])[np.minimum(np.arange(м.shape[0]) // 4, -(-м.shape[0] // 4) - 1)][:, np.minimum(np.arange(м.shape[1]) // 4, -(-м.shape[1] // 4) - 1)] * 4 < 6 * запас))
    return ndi.distance_transform_edt(~м) <= запас


def убрать(карта, цель, маска, сид=139):
    """карта (карта.на_холст) и цель (H×W×3 uint8) → (карта, цель, сведения) без предмета в месте `маска` (bool H×W)."""
    H, W = маска.shape; места = место_предмета(маска, карта['области_растр'], max(4.0, 0.006 * max(H, W)), цель)
    доля = float(места.mean())
    if not места.any(): return карта, цель, dict(доля=0.0)
    if доля > 0.5: raise ValueError('убрать предмет: отмечено больше половины картины — продолжать место не из чего')
    rng = np.random.default_rng(сид); h, w = -(-H // ШАГ), -(-W // ШАГ); мал = _ужать(_лаб(цель), ШАГ); дм = _ужать(места.astype(np.float32), ШАГ) > 0.01
    # лестница масштабов: самый грубый — где самое широкое место не шире округи
    ур = [(мал, дм)]
    while float(ndi.distance_transform_edt(ур[-1][1]).max()) > РАДИУС - 0.5 and min(ур[-1][1].shape) > 10 * РАДИУС:
        I_, д_ = ур[-1]; в = _ужать((~д_).astype(np.float32)); ур.append((_ужать(I_ * (~д_)[..., None]) / np.maximum(в, 1e-6)[..., None], в < 0.999))
    I = None; поле = None
    for k in range(len(ур) - 1, -1, -1):
        Iк, д = ур[k]; hк, wк = д.shape; можно = ~ndi.binary_dilation(д, np.ones((2 * РАДИУС + 1,) * 2, bool)); можно[:РАДИУС] = можно[-РАДИУС:] = False; можно[:, :РАДИУС] = можно[:, -РАДИУС:] = False
        if not можно.any(): continue
        if I is None: I = гармонично(Iк, д).astype(np.float32)
        else:
            I = np.where(д[..., None], _растянуть(I, hк, wк), Iк).astype(np.float32); y, x = np.arange(hк), np.arange(wк); hп, wп = поле[0].shape
            py, px = np.minimum(y // 2, hп - 1), np.minimum(x // 2, wп - 1); поле = (поле[0][py][:, px] * 2 + (y % 2)[:, None], поле[1][py][:, px] * 2 + (x % 2)[None])
        I, поле, ош, G, зона = _уровень(I, д, можно, поле, max(4, min(14, 4 + 3 * k)), rng, МЕСТО, 0.02 if k == len(ур) - 1 else 1.0)
    # тон у границы: чем округи ошиблись на кайме настоящей натуры, то гармонически разливается внутрь; не больше 4 ΔE — если в кайме остался обрезок предмета, он не должен светить внутрь пятном
    кайма = зона & ~дм; e = np.where(кайма[..., None], np.clip(мал - G, -4.0, 4.0), 0.0); e = np.stack([ndi.gaussian_filter(e[..., c], 1.5) for c in range(3)], -1) / np.maximum(ndi.gaussian_filter(кайма.astype(np.float32), 1.5), 1e-3)[..., None]
    I = np.where(дм[..., None], I + гармонично(np.where(дм[..., None], 0.0, e), дм), I).astype(np.float32)
    # полный размер: крупное — из собранного места, мелочь натуры (мельче 4 px) — из тех же источников
    yy, xx = np.nonzero(места); Yп, Xп = поле; cy, cx = np.minimum(yy // ШАГ, h - 1), np.minimum(xx // ШАГ, w - 1)
    иy, иx = np.minimum(Yп[cy, cx] * ШАГ + yy % ШАГ, H - 1), np.minimum(Xп[cy, cx] * ШАГ + xx % ШАГ, W - 1)
    лаб = _лаб(цель); крупно = _растянуть(мал, H, W); зап = _растянуть(I, H, W)[yy, xx] + (лаб[иy, иx] - крупно[иy, иx]); новая = цель.copy(); новая[yy, xx] = _из_лаб(зап)
    к = dict(карта); мет = ('области_растр', 'крупные_растр', 'материал_растр', 'массы')
    for имя, A in карта.items():
        if not isinstance(A, np.ndarray) or A.shape[:2] != (H, W): continue
        B = A.copy()
        if имя in мет:          # метки — по клеткам, большинством 3×3: край формы ровный, без крошек
            m = A[np.minimum(Yп * ШАГ + 2, H - 1), np.minimum(Xп * ШАГ + 2, W - 1)]; B[yy, xx] = _большинство(m, дм)[cy, cx]
        elif имя == 'близость': B[yy, xx] = _растянуть(гармонично(A[::ШАГ, ::ШАГ][..., None].astype(np.float32), дм), H, W)[yy, xx, 0]          # глубина места — продолжение глубины вокруг
        else: B[yy, xx] = A[иy, иx]
        к[имя] = B
    к['лица'] = [л for л in карта.get('лица') or [] if not _лицо_в(л, места)]
    return к, новая, dict(доля=round(доля, 4), ошибка=round(float(np.sqrt(np.median(ош[дм]))), 2), лиц_убрано=len(карта.get('лица') or []) - len(к['лица']))


def _лицо_в(л, места):
    x0, y0, x1, y1 = [int(v) for v in л['рамка']]; м = места[max(0, y0):max(0, y1), max(0, x0):max(0, x1)]
    return bool(м.size and м.mean() > 0.4)


def _большинство(m, где):
    зн = np.unique(m[ndi.binary_dilation(где, iterations=2)]); луч = np.full(m.shape, -1.0, np.float32); out = m.copy()
    for v in зн:
        с = ndi.uniform_filter((m == v).astype(np.float32), 5); л = с > луч; луч = np.where(л, с, луч); out = np.where(л, v, out)
    return out.astype(m.dtype)


def _из_лаб(л):
    fy = (л[..., 0] + 16) / 116; f = np.stack([fy + л[..., 1] / 500, fy, fy - л[..., 2] / 200], -1); X = np.where(f > 0.206893, f ** 3, (f - 16 / 116) / 7.787) * np.array([0.95047, 1.0, 1.08883])
    M = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]]); v = np.clip(X @ M.T, 0.0, 1.0)
    return np.clip(np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055) * 255.0 + 0.5, 0, 255).astype(np.uint8)


# ---- «Предложить»: что живописец мог бы не писать ----
# Только по кнопке и только по форме (правило 1 и исключение Ф7): тонкие линии и мелкие резкие пятна поперёк большой спокойной
# формы. Мера — насколько место выбивается из того, чем его продолжили бы соседи: цвет против устойчивого (без самого пятна)
# местного цвета, в единицах местной пестроты. Людей и их вещей не предлагаем.
ЛЮДИ = ('лицо', 'кожа', 'волосы', 'одежда', 'вещь при человеке', 'человек')
ГДЕ = {'небо': ('в небе', 'in the sky'), 'вода': ('на воде', 'on the water'), 'стена': ('на стене', 'on the wall'), 'постройка': ('на постройке', 'on the building'), 'дорога': ('на дороге', 'on the road'),
       'земля': ('на земле', 'on the ground'), 'трава': ('в траве', 'in the grass'), 'пол': ('на полу', 'on the floor'), 'скала': ('на скале', 'on the rock')}


def предложить(карта, цель, сколько=5):
    """→ [dict(место=bool H×W, вид='линия'|'пятно', слова, слова_en, сила)], сильные первыми."""
    ш = 2; H, W = цель.shape[:2]; I = _ужать(_лаб(цель), ш); h, w = I.shape[:2]; дл = max(h, w); обл = карта['области_растр'][::ш, ::ш][:h, :w]
    мат = {int(о['id']): о.get('материал') for о in карта['области']}; люди = np.isin(обл, [i for i, m in мат.items() if m in ЛЮДИ])
    for л in карта.get('лица') or []:
        x0, y0, x1, y1 = [int(v / ш) for v in л['рамка']]; люди[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = True
    люди = ndi.binary_dilation(люди, iterations=max(2, дл // 120)); канд = []
    гл = lambda a, s: ndi.gaussian_filter(a, s, mode='nearest')
    for s in (дл / 110.0, дл / 45.0, дл / 20.0):
        вес = np.ones((h, w), np.float32)
        for _ in range(4):          # местный цвет без самого пятна: точки, что выбиваются, выходят из среднего
            Σ = np.maximum(гл(вес, s), 0.02); B = np.stack([гл(I[..., c] * вес, s) for c in range(3)], -1) / Σ[..., None]; r = np.sqrt(((I - B) ** 2).sum(-1)); σ = np.sqrt(гл(r * r * вес, s) / Σ); вес = (r < 2.5 * np.maximum(σ, 1.0)).astype(np.float32)
        горит = (r > 4.0 * np.maximum(σ, 1.5)) & (r > 9.0); горит = ndi.binary_closing(горит, np.ones((3, 3), bool), iterations=2); мет, n = ndi.label(горит, np.ones((3, 3), bool))
        if not n: continue
        пл = np.bincount(мет.ravel()); k = int(round(max(4, s))); тихо = ndi.uniform_filter(((вес > 0) & ~горит).astype(np.float32), 2 * int(дл / 12.0) + 1, mode='nearest')          # спокойна ли вся форма вокруг, а не только кайма: переплёт окна — не провод через небо
        for i, sl in enumerate(ndi.find_objects(мет), 1):
            if пл[i] < 12 or пл[i] > 0.02 * h * w: continue
            y0, y1, x0, x1 = max(0, sl[0].start - k), min(h, sl[0].stop + k), max(0, sl[1].start - k), min(w, sl[1].stop + k); м = мет[y0:y1, x0:x1] == i
            d = ndi.distance_transform_edt(~м); кольцо = (d > 2) & (d <= k); окно = np.s_[y0:y1, x0:x1]
            if not кольцо.any() or люди[окно][м].any(): continue
            спок = float(((вес[окно] > 0) & ~горит[окно])[кольцо].mean()); пёстро = float(np.sqrt((I[окно][кольцо].var(0)).sum()))
            yy, xx = np.nonzero(м); C = np.cov(np.stack([yy, xx])) if len(yy) > 2 else np.eye(2); толщ = 2.0 * float(ndi.distance_transform_edt(np.pad(м, 1)).max()); длина = float(np.hypot(np.ptp(yy), np.ptp(xx)) + 1); линия = длина > 8.0 * толщ and толщ < дл / 60.0
            шир = float(тихо[окно][м].mean())
            if шир < 0.85: continue
            if спок < (0.75 if линия else 0.9) or пёстро > (7.0 if линия else 10.0) or (линия and длина < дл / 25.0): continue
            сила = float(r[окно][м].mean()) / (пёстро + 3.0) * спок ** 4 * шир ** 4 * math.log1p(длина if линия else 3.0 * math.sqrt(пл[i]))
            канд.append((сила, окно, м, линия, толщ, кольцо))
    канд.sort(key=lambda c: -c[0]); взято = np.zeros((h, w), bool); out = []
    for сила, окно, м, линия, толщ, кольцо in канд:
        if len(out) >= сколько or (out and сила < 0.25 * out[0]['сила']): break
        if взято[окно][м].mean() > 0.2 or сила < 4.0: continue
        место = np.zeros((h, w), bool); место[окно] = м; место = ndi.binary_dilation(место, iterations=2); взято |= ndi.binary_dilation(место, iterations=4)
        ид = np.bincount(обл[окно][кольцо]).argmax(); где = ГДЕ.get(мат.get(int(ид)), ('', '')); сл = ('тонкая линия', 'thin line') if линия else ('мелкое пятно', 'small spot')
        out.append(dict(место=np.repeat(np.repeat(место, ш, 0), ш, 1)[:H, :W], вид='линия' if линия else 'пятно', слова=(сл[0] + ' ' + где[0]).strip(), слова_en=(сл[1] + ' ' + где[1]).strip(), сила=round(сила, 2)))
    return out
