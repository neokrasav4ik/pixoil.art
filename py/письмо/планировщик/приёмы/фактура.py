# Приём «фактура» (шаг 8 «Люди», смена 155): волосы, ткань и кожа тела пишутся своей кистью и своим ходом — поверх масс и
# «форм», до краёв и лица. Материал не наклеивается: стадия, как живописец, смотрит на холст (взгляд) и кладёт ход только там,
# где он приближает холст к натуре, а материал говорит, КАКИМ ходом: волосы — длинным вдоль пряди, ткань — вдоль складки, тремя
# тонами поперёк, кожа — по форме, ровной намешанной краской.
#
# Места — связные куски материала по карте анализа. Сила приёма — от уверенности анализатора плавно (`сила_от`, `сила_до`):
# доля места, которую общие стадии («формы») отдают фактуре (план.отдано_фактурам), и доля её ходов. Уверенность 0 — стадии нет,
# картина та же бит в бит; посередине — место пишут обе, вперемешку по кускам величиной с кисть.
#
# Поток — куда идёт прядь или складка: вдоль изофот натуры (тензор структуры на масштабе кисти), где рисунка нет — заполнение от
# соседей, у которых он есть, и вдоль контура самого места. Натура уровня сглажена вдоль потока сильнее, чем поперёк: прядь
# остаётся прядью, крошка уходит (так щурится живописец).
# Ход — лучший по мере из вариантов: три ширины (кисть — от формы: над мелкой складкой широкая проигрывает, на ровном узкая), две
# длины, повороты к потоку; одним тоном или полосами поперёк хода. Тело хода и замес — по модели смешения, как у «лица».
import heapq, math
import numpy as np
from scipy import ndimage as ndi
from ..оценка import оклаб, из_оклаб
from ..помощники import в_лин
from .лицо import _замес, _ширина_тела, _e_тела, _обрезать, _кисть_общая

q = 2          # рабочая сетка стадии: клетка 2 px холста (прядь 8 px — 4 клетки; вчетверо меньше счёта и памяти, чем в полном)


def _сила(ч, у):
    a, b = float(ч['сила_от']), float(ч['сила_до']); return float(np.clip((float(у) - a) / max(1e-6, b - a), 0.0, 1.0)) * float(ч.get('сила', 1.0))


def места(я, ч):
    """куски материалов (кэш на план): [dict(мат, р — рецепт материала, окно в клетках (y0, x0, y1, x1), М, сила, площадь px², толщина px)]."""
    кэш = я.__dict__.get('_фактур_кэш')
    if кэш is not None: return кэш
    ответ = []; обл = я.растр['области'][::q, ::q]; лм = я.маска_лиц(); лм = None if лм is None else лм[::q, ::q]
    for мат, р in ч['материалы'].items():
        сл = {i: _сила(ч, о.get('уверенность') or 0.0) * float(р.get('сила', 1.0)) for i, о in я.единицы['области'].items() if о.get('материал') == мат}; сл = {i: v for i, v in сл.items() if v > 0}
        if not сл: continue
        т = np.zeros(int(max(int(обл.max()), max(сл))) + 1, np.float32); т[list(сл)] = list(сл.values()); S = т[обл]
        if лм is not None: S = np.where(лм, 0.0, S)
        if я.ф6 is not None: S = np.where(я.ф6[::q, ::q], 0.0, S)
        мт, чис = ndi.label(S > 0)
        for k, (sy, sx) in enumerate(ndi.find_objects(мт), 1):
            М = мт[sy, sx] == k; пл = float(М.sum()) * q * q
            if пл < float(ч['место_от']) * я.H * я.W: continue
            D = ndi.distance_transform_edt(np.pad(М, 1)); толщина = 2.0 * q * float(D.max())
            if толщина < float(ч['толщина_от_px']): continue
            п = int(math.ceil(float(ч['поле_px']) / q)); y0, x0, y1, x1 = max(0, sy.start - п), max(0, sx.start - п), min(обл.shape[0], sy.stop + п), min(обл.shape[1], sx.stop + п)
            Мп = np.zeros((y1 - y0, x1 - x0), bool); Мп[sy.start - y0:sy.stop - y0, sx.start - x0:sx.stop - x0] = М
            ответ.append(dict(мат=мат, р=р, окно=(y0, x0, y1, x1), М=Мп, сила=float(S[sy, sx][М].mean()), площадь=пл, толщина=толщина))
    я._фактур_кэш = ответ; return ответ


def отдано(я, ст):
    """места, которые общие стадии отдают фактуре: там, где сила приёма больше шума величиной с кисть (сила 1 — всё, 0 — ничего)."""
    ч = ст['фактура']; м = np.zeros((я.H, я.W), bool); общ = _кисть_общая(я); ш = max(4, int(round(общ / q)))
    h, w = -(-я.H // q), -(-я.W // q); rng = np.random.default_rng([я.сид0, 8155]); шум = np.kron(rng.random((-(-h // ш), -(-w // ш))), np.ones((ш, ш)))[:h, :w]
    for л in места(я, ч):
        if not _уровни(я, л, ч): continue
        y0, x0, y1, x1 = л['окно']; к = л['М'] & (шум[y0:y1, x0:x1] < л['сила'] * float(л['р'].get('отдать', 1.0)))
        м[y0 * q:y1 * q, x0 * q:x1 * q] |= np.kron(к, np.ones((q, q), bool))[:min(я.H, y1 * q) - y0 * q, :min(я.W, x1 * q) - x0 * q]
    return м


def _W(я, л, ур):
    """кисть уровня: доля общей кисти картины (форма мельче её на картине обобщается), но не шире доли толщины места."""
    return float(np.clip(min(float(ур['W_в_общей']) * _кисть_общая(я), float(ур['W_в_толщине']) * л['толщина']), float(ур['кисть_px'][0]), float(ур['кисть_px'][1])))


def _уровни(я, л, ч):
    """уровни места под бюджет: уровень пишется, когда его доля бюджета началась (`бюджет` [нет, весь], по логарифму)."""
    ответ = []
    for ур in л['р']['уровни']:
        b0, b1 = [float(v) for v in ур['бюджет']]; к = float(np.clip(math.log(max(1.0, я.бюджет) / b0) / math.log(b1 / b0), 0.0, 1.0))
        if к > 0: ответ.append((ур, к))
    return ответ


def _гл(A, М, σ):
    w = ndi.gaussian_filter(М.astype(np.float32), σ, mode='nearest'); B = np.stack([ndi.gaussian_filter(A[..., c] * М, σ, mode='nearest') for c in range(A.shape[2])], -1)
    return np.where(М[..., None], B / np.maximum(w, 1e-4)[..., None], A).astype(np.float32)


def _поток(T, М, W, ч):
    """куда идёт прядь (складка): угол вдоль потока θ на клетках окна. W — кисть в клетках."""
    σ = max(0.8, 0.12 * W); gy = ndi.gaussian_filter(T[..., 0], σ, order=(1, 0), mode='nearest'); gx = ndi.gaussian_filter(T[..., 0], σ, order=(0, 1), mode='nearest')
    вн = ndi.binary_erosion(М, iterations=max(1, int(2 * σ)))          # перепад на границе с фоном — край силуэта, а не рисунок материала
    J = [ndi.gaussian_filter(v * вн, max(1.0, 0.5 * W)) for v in (gx * gx, gy * gy, gx * gy)]
    с2 = -(J[0] - J[1]); с2s = -2.0 * J[2]; эн = J[0] + J[1]; mod = np.sqrt(с2 ** 2 + с2s ** 2); св = mod / np.maximum(эн, 1e-9)
    эн0 = float(np.median(эн[М])) + 1e-9; вес = св * np.minimum(1.0, эн / эн0) / np.maximum(mod, 1e-9); Vc, Vs = с2 * вес * М, с2s * вес * М
    σд = float(ч['поток_вдаль']) * W; Fc, Fs = ndi.gaussian_filter(Vc, σд), ndi.gaussian_filter(Vs, σд)
    D = ndi.gaussian_filter(ndi.distance_transform_edt(np.pad(М, 1))[1:-1, 1:-1], max(1.5, 0.5 * W)); dy, dx = np.gradient(D); g2 = dx * dx + dy * dy          # контур места: вдоль него
    к = float(ч['поток_контур']); Vc = Vc + float(ч['поток_сосед']) * Fc - к * (dx * dx - dy * dy) / np.maximum(g2, 1e-6) * np.minimum(1.0, g2 * 4); Vs = Vs + float(ч['поток_сосед']) * Fs - к * 2 * dx * dy / np.maximum(g2, 1e-6) * np.minimum(1.0, g2 * 4)
    s = max(1.0, 0.35 * W); return (0.5 * np.arctan2(ndi.gaussian_filter(Vs, s), ndi.gaussian_filter(Vc, s))).astype(np.float32)


def _вдоль(T, θ, М, полу, шагов=5):
    """среднее натуры вдоль потока на ±`полу` клеток (внутри места)."""
    H, W = М.shape; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); S = T.copy(); n = М.astype(np.float32) + (~М); ш = полу / шагов
    for зн in (1.0, -1.0):
        py, px, a = yy.copy(), xx.copy(), θ + (0.0 if зн > 0 else math.pi)
        for _ in range(шагов):
            py = py + np.sin(a) * ш; px = px + np.cos(a) * ш; iy = np.clip(np.rint(py), 0, H - 1).astype(np.int32); ix = np.clip(np.rint(px), 0, W - 1).astype(np.int32)
            м = М[iy, ix] & М; S += T[iy, ix] * м[..., None]; n += м; b = θ[iy, ix]; a = np.where(np.cos(b - a) < 0, b + math.pi, b)
    return S / n[..., None]


def _вести(θ, М, T, x, y, сдв, шаг, Lмакс, доп):
    """путь вдоль потока от (x, y) в обе стороны: пока внутри места и цвет натуры держится в `доп` от цвета у затравки."""
    H, W = М.shape; c0 = T[int(y), int(x)]; концы = []
    for зн in (0.0, math.pi):
        px, py = x, y; a = float(θ[int(y), int(x)]) + сдв + зн; путь = []; l = 0.0
        while l < 0.5 * Lмакс:
            nx, ny = px + math.cos(a) * шаг, py + math.sin(a) * шаг
            if not (0 <= nx < W and 0 <= ny < H) or not М[int(ny), int(nx)]: break
            d = T[int(ny), int(nx)] - c0
            if float(d @ d) > доп * доп: break
            путь.append((nx, ny)); px, py = nx, ny; l += шаг; b = float(θ[int(ny), int(nx)]) + сдв; a = b if math.cos(b - a) >= 0 else b + math.pi
        концы.append(путь)
    return np.asarray(концы[1][::-1] + [(x, y)] + концы[0], float)


def _полоса(P, r, H, W):
    """клетки в r от ломаной P: (ys, xs, d — расстояние, t — сторона поперёк хода −r…r: минус — слева по ходу на экране)."""
    x0 = max(0, int(P[:, 0].min() - r - 1)); x1 = min(W, int(P[:, 0].max() + r + 2)); y0 = max(0, int(P[:, 1].min() - r - 1)); y1 = min(H, int(P[:, 1].max() + r + 2))
    if x1 <= x0 or y1 <= y0: return None
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); yy += 0.5; xx += 0.5; д = np.full(yy.shape, 1e9, np.float32); t = np.zeros(yy.shape, np.float32)
    for a, b in zip(P[:-1], P[1:]):
        ab = b - a; l2 = float(ab @ ab)
        if l2 < 1e-9: continue
        u = np.clip(((xx - a[0]) * ab[0] + (yy - a[1]) * ab[1]) / l2, 0.0, 1.0); ex, ey = xx - a[0] - u * ab[0], yy - a[1] - u * ab[1]; d2 = ex * ex + ey * ey
        м = d2 < д; д = np.where(м, d2, д); t = np.where(м, (ab[0] * ey - ab[1] * ex) / math.sqrt(l2), t)
    м = д <= r * r; ys, xs = np.nonzero(м); return ys + y0, xs + x0, np.sqrt(д[м]), t[м]


def _укоротить(P, L):
    d = np.hypot(*np.diff(P, axis=0).T); лиш = 0.5 * (float(d.sum()) - L); return P if лиш <= 0 else _обрезать(P, лиш, лиш)


def _замесы(я, под, e, T, t, r, полос):
    """замес хода: один на всё тело или по полосе поперёк — каждой свой, к своей натуре. Ответ: (краски лин., номер полосы клетки)."""
    if полос <= 1: return [я.в_палитру(np.clip(_замес(под, e, T), 0.0, 1.0))], np.zeros(len(t), np.int8)
    н = np.clip(((t / max(r, 1e-6) + 1.0) * 0.5 * полос).astype(np.int8), 0, полос - 1); кр = []
    for j in range(полос):
        м = н == j; кр.append(я.в_палитру(np.clip(_замес(под[м], e[м], T[м]), 0.0, 1.0)) if м.any() else None)
    целое = next((к for к in кр if к is not None), None); return [целое if к is None else к for к in кр], н


def _после(под, e, кр, н):
    return под + e[:, None] * (оклаб(np.asarray(кр, np.float32))[н] - под)


def спланировать(ход):
    """Следующим всегда кладётся ход, который приближает холст к натуре больше всех остальных, — по всем местам и уровням сразу
    (смена 156). Сколько мазков волосам, рубашке, рукам и какой кистью, решает это, а не доля площади: широкая кисть берёт своё
    первой, на ровном она и остаётся последней, а узкая приходит туда, где широкая рисунок не держит. Кандидаты лежат кучей:
    сперва с грубой оценкой (сколько ошибки под кистью), точно примеряется только тот, кто вышел в первые; холст под ним с тех
    пор изменился — примеряется заново."""
    я, ст = ход.п, ход.стадия; ч = ст['фактура']; ход.вернуть(); я.х.положено = 0; я.х.фраза = None; закрыто = np.zeros((1, 1), bool); лл = места(я, ч)
    if ход.проба: return ход.итог(0, закрыто, [], [], 'фактура: проба')
    n = int(round(float(ход.n) * float(ч.get('сколько', 1.0)))); rng = np.random.default_rng([я.сид0, ход.номер]); m = 0; Wы = []; сч = {}; куча = []; счёт = 0; примерок = 0
    for л in лл:
        _натура(я, ч, л); л['правка'] = np.zeros(л['М'].shape, np.int32); л['ур'] = [_уровень(я, ст, ч, л, ур) for ур, _ in _уровни(я, л, ч)]
        for у in л['ур']:
            for key, y, x in _затравки(я, ч, л, у, rng): куча.append((-key, счёт, None, 0, л, у, y, x)); счёт += 1
    heapq.heapify(куча)
    while куча and m < n:
        к, _, луч, когда, л, у, y, x = heapq.heappop(куча)
        if луч is None or int(л['правка'][луч[7], луч[8]].max()) > когда:          # ещё не примерен или холст под ним с тех пор другой
            луч = _примерить(я, ч, л, у, y, x); примерок += 1
            if луч is None or луч[0] <= float(у['ур']['выигрыш_от']) * len(луч[7]): continue
            if куча and луч[0] < -куча[0][0]: heapq.heappush(куча, (-луч[0], счёт, луч, m, л, у, y, x)); счёт += 1; continue
        c = _положить(я, ч, л, у, луч, rng)
        if c is None: continue
        m += 1; я.n(ст['имя']); Wы.append(луч[2]); сч[л['мат']] = сч.get(л['мат'], 0) + 1; л['правка'][c] = m
    я.х.положено = m
    return ход.итог(m, закрыто, [], [(1.0, m)], 'фактура: ' + ', '.join(f'{a} {b}' for a, b in сч.items()) + f'; примерок {примерок}', ширины=Wы or [0.0])


def _натура(я, ч, л):
    """натура и холст места (OKLab, клетки `q`): натура — под свет рельефа, холст — каким его видит взгляд стадии."""
    y0, x0, y1, x1 = л['окно']; H, Wd = л['М'].shape; к_, б_ = ч['свет_на_краску']
    A = я.цвет_лин[y0 * q:y1 * q, x0 * q:x1 * q]; A = A[:A.shape[0] // q * q, :A.shape[1] // q * q].reshape(A.shape[0] // q, q, A.shape[1] // q, q, 3).mean((1, 3))
    A = np.pad(A, ((0, H - A.shape[0]), (0, Wd - A.shape[1]), (0, 0)), mode='edge'); л['T'] = T = оклаб(np.clip((A.reshape(-1, 3) - б_) / к_, 0, 1)).reshape(H, Wd, 3).astype(np.float32)
    yy, xx = np.mgrid[y0:y1, x0:x1] * q; вз = getattr(я, '_взгляд', None)
    if вз is not None: вз = np.asarray(вз); C = оклаб(в_лин(вз[np.minimum(yy, вз.shape[0] - 1), np.minimum(xx, вз.shape[1] - 1)]).reshape(-1, 3)).reshape(H, Wd, 3)
    else: C = оклаб(я._холст_план[np.minimum(yy // 4, я._холст_план.shape[0] - 1), np.minimum(xx // 4, я._холст_план.shape[1] - 1)].reshape(-1, 3)).reshape(H, Wd, 3)
    л['C'] = C.astype(np.float32); л['Tм'] = np.where(л['М'][..., None], _гл(T, л['М'], float(ч['мера_px']) / q), T).astype(np.float32)          # мера у всех уровней одна — иначе кисти не сравнить
    о = я.отдано_фактурам(); л['отдано'] = л['М'] if о is None else л['М'] & np.pad(о[y0 * q:y1 * q:q, x0 * q:x1 * q:q], ((0, max(0, H - о[y0 * q:y1 * q:q].shape[0])), (0, max(0, Wd - о[:, x0 * q:x1 * q:q].shape[1]))))[:H, :Wd]


def _уровень(я, ст0, ч, л, ур):
    """уровень места: кисть, поток и натура, какой её видит эта кисть."""
    М, T = л['М'], л['T']; W = _W(я, л, ур); w = W / q
    θ = _поток(_гл(T, М, max(0.5, 0.1 * w)), М, w * float(ур.get('поток_W', 1.0)), ч); Tσ = _гл(T, М, max(0.6, float(ур['σ_в_W']) * w))
    Tσ = np.where(М[..., None], _вдоль(Tσ, θ, М, float(ур['вдоль_в_W']) * w), T).astype(np.float32)
    ст = dict(ст0, кисть=ур['кисть'], имя_кисти=f'фактура~{л["мат"]}~{ур["кисть"]}', **(л['р'].get('письмо') or {}), **(ур.get('письмо') or {}))
    return dict(ур=ур, W=W, w=w, θ=θ, T=Tσ, ст=ст)


def _затравки(я, ч, л, у, rng):
    """где уровню есть что писать: точки сеткой с дрожью и грубая оценка — ошибка холста под кистью на площадь её хода."""
    ур, w, М = у['ур'], у['w'], л['М']; H, Wd = М.shape; E = np.sqrt(((л['C'] - л['Tм']) ** 2).sum(-1)) * М
    if ур.get('только') == 'свет': Tσ, C = у['T'], л['C']; E = np.where((Tσ[..., 0] - C[..., 0] > 0) & (Tσ[..., 0] - ndi.gaussian_filter(Tσ[..., 0], 2.0 * w) > float(ур['светлее_на'])), E, 0.0)          # пряди света отдельным слоем: только гребни, светлее своего места
    S = ndi.uniform_filter(E, max(3, int(w)) | 1); ш = max(1.5, float(ур['шаг_затравок']) * w); gy, gx = np.mgrid[0:H:ш, 0:Wd:ш]
    gy = (gy + rng.uniform(0, ш, gy.shape)).astype(int).clip(0, H - 1).ravel(); gx = (gx + rng.uniform(0, ш, gx.shape)).astype(int).clip(0, Wd - 1).ravel()
    ок = л['отдано'][gy, gx] & (S[gy, gx] > float(ур['порог'])); пл = w * w * float(ур['длины_в_W'][-1]) * float(ч['грубо']); return [(float(S[y, x]) * пл, int(y), int(x)) for y, x in zip(gy[ок], gx[ок])]


def _примерить(я, ч, л, у, y, x):
    """лучший ход из этой точки: по очереди поворот к потоку, ширина, длина, тон — (выигрыш, путь, кисть, краски, числа тона,
    свет ли, цвет, клетки ys, xs)."""
    ур, ст, w, W, θ, Tσ = у['ур'], у['ст'], у['w'], у['W'], у['θ'], у['T']; М, C, Tм = л['М'], л['C'], л['Tм']; H, Wd = М.shape; y0, x0 = л['окно'][:2]; Hп, Wп = я._холст_план.shape[:2]; доп = float(ур['допуск'])
    дл = [float(v) for v in ур['длины_в_W']]; кш = sorted([float(v) for v in ур['ширины']], key=lambda v: abs(v - 1.0)); полосы = [int(v) for v in ур.get('полос', [1])]; пути = {}

    def путь(пов, Lк):
        if пов not in пути: P = _вести(θ, М, Tσ, x + 0.5, y + 0.5, math.radians(float(пов)), max(1.0, 0.35 * w), дл[-1] * w, доп); пути[пов] = (P, float(np.hypot(*np.diff(P, axis=0).T).sum()) if len(P) > 1 else 0.0)
        P, L = пути[пов]; return None if len(P) < 2 or (Lк != дл[0] and L <= дл[0] * w * 1.15) else _укоротить(P, Lк * w)

    def мера(пов, Lк, k_, пс):
        P = путь(пов, Lк); Wк = float(np.clip(k_ * W, *[float(v) for v in ур['кисть_px']]))
        if P is None or (пс > 1 and Wк < float(ур.get('полосы_от_px', 24))) or float(np.hypot(*np.diff(P, axis=0).T).sum()) * q < 1.2 * Wк: return None
        r = 0.5 * _ширина_тела(ч, ст['кисть']) * Wк / q; пл = _полоса(P, r, H, Wd)
        if пл is None or len(пл[0]) < 4: return None
        ys, xs, _, t = пл; нат = Tσ[ys, xs]; под = C[ys, xs]; св = float(нат[:, 0].mean()) > float(ч['свет_от_L'])
        iy = np.minimum((ys + y0) * q // 4, Hп - 1); ix = np.minimum((xs + x0) * q // 4, Wп - 1); с_т = ст['по_тону']['свет' if св else 'тень']; e = _e_тела(я, ст, с_т, ч, iy, ix, Wк); м = Tм[ys, xs]
        кр, н = _замесы(я, под, e, нат, t, r, пс); вес = np.where(М[ys, xs], 1.0, float(ч['чужое']))
        в = float(((np.sqrt(((под - м) ** 2).sum(1)) - np.sqrt(((_после(под, e, кр, н) - м) ** 2).sum(1))) * вес).sum()) * (1.0 if пс == 1 else float(ур.get('полосам', 0.97)))
        return в, P, Wк, кр, с_т, св, нат.mean(0), ys, xs

    выбор = [0, дл[-1], кш[0], полосы[0]]; луч = None
    for j, вар in ((0, ур['повороты']), (1, дл[:-1][::-1]), (2, кш[1:]), (3, полосы[1:])):
        for v in вар:
            с = list(выбор); с[j] = v; р = мера(*с)
            if р is not None and (луч is None or р[0] > луч[0]): луч = р; выбор_ = с
        if луч is not None: выбор = list(выбор_)
    return луч


def _положить(я, ч, л, у, луч, rng):
    """ход лёг: команда маляру и модель холста места. Ответ — клетки, которые он изменил."""
    _, P, Wк, кр, с_т, св, ц, _, _ = луч; y0, x0 = л['окно'][:2]; сух = (я._слой_план.copy(), я._сухо.copy(), я._сухость.copy()); я.х.фраза = None
    c = я.мазок(dict(у['ст'], путь_как_есть=True), 'массы', 0, (P + [x0, y0]) * q, Wк, rng, я.растр['области'], 0, цель=из_оклаб(ц[None])[0], тон=dict(t=1.0 if св else 0.0, с=с_т), краска=кр[0] if len(кр) == 1 else кр)
    if c is None: я.__dict__.pop('_не_лёг', None); return None
    ys, xs, _, _ = _легло(я, у['ст'], с_т, ч, л['C'], (y0, x0), c, сух, кр); return ys, xs


def _легло(я, ст, с_т, ч, C, нач, c, сух, кр):
    """модель холста места после команды c: тело хода по её пути, доля краски — по слою и сухости до хода (сух)."""
    y0, x0 = нач; H, Wd = C.shape[:2]; Hп, Wп = я._холст_план.shape[:2]; Wк = float(я.кисти_т[c['к']]['ширина']); P = np.asarray(c['ctrl'], float)
    т = (ч.get('тело') or {}).get(ст['кисть'])
    if т: a, b = т.get(c.get('конец')) or т['остановка']; P = _обрезать(P, float(a) * Wк, float(b) * Wк)
    r = 0.5 * _ширина_тела(ч, ст['кисть']) * Wк / q; пл = _полоса(P / q - [x0, y0], r, H, Wd)
    if пл is None: п = np.zeros(0, int); return п, п, np.zeros(0), r
    ys, xs, _, t = пл; iy = np.minimum((ys + y0) * q // 4, Hп - 1); ix = np.minimum((xs + x0) * q // 4, Wп - 1)
    тек = (я._слой_план, я._сухо, я._сухость); я._слой_план, я._сухо, я._сухость = сух; e = _e_тела(я, ст, с_т, ч, iy, ix, Wк); я._слой_план, я._сухо, я._сухость = тек
    н = np.zeros(len(t), np.int8) if len(кр) == 1 else np.clip(((t / max(r, 1e-6) + 1.0) * 0.5 * len(кр)).astype(np.int8), 0, len(кр) - 1)
    C[ys, xs] = _после(C[ys, xs], e, кр, н); return ys, xs, t, r
