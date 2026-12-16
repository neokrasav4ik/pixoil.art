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
import math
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


def _нужно(я, л, ч):
    """ходов по уровням: `проходов` раз закрыть место телом хода, × полнота уровня × сила приёма."""
    return [к * л['сила'] * float(ур['проходов']) * л['площадь'] / (_W(я, л, ур) ** 2 * float(ур['длина_в_W']) * 0.9) for ур, к in _уровни(я, л, ч)]


def _предел(я, ч):
    """больше скольких ходов фактуры не берут: доля бюджета по таблице, но не больше `к_площади` долей холста, что занимают их
    места (с силой приёма): остальной картине нужны свои мазки."""
    т = ч['доля_до']; д = float(np.interp(math.log(max(1, я.бюджет)), [math.log(float(b)) for b, _ in т], [float(v) for _, v in т]))
    пл = sum(л['площадь'] * л['сила'] for л in места(я, ч)) / float(я.H * я.W); return я.бюджет * min(д, float(ч['к_площади']) * пл) * float(ч.get('сколько', 1.0))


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
    я, ст = ход.п, ход.стадия; ч = ст['фактура']; ход.вернуть(); я.х.положено = 0; я.х.фраза = None; закрыто = np.zeros((1, 1), bool)
    лл = места(я, ч); нж = [_нужно(я, л, ч) for л in лл]; Σ = sum(sum(v) for v in нж); пр = _предел(я, ч)
    if ход.проба: return ход.итог(int(min(Σ, пр)), закрыто, [], [], 'фактура: проба ёмкости')
    n = min(float(ход.n), пр, Σ); k = n / max(1e-9, Σ)
    if n < 1: return ход.итог(0, закрыто, [], [], 'фактура: нет мест')
    rng = np.random.default_rng([я.сид0, ход.номер]); m = 0; Wы = []; сч = {}
    # от крупного к мелкому по всем местам: бюджета меньше, чем просят, — режется доля каждого места поровну
    for л, нн in zip(лл, нж):
        ост = 0.0
        for (ур, _), v in zip(_уровни(я, л, ч), нн):
            план = v * k + ост; м_, W_ = _уровень(я, ст, ч, л, ур, int(round(план)), rng) if план >= 1 else (0, []); ост = план - м_
            m += м_; Wы += W_; сч[л['мат']] = сч.get(л['мат'], 0) + м_
    я.х.положено = m
    return ход.итог(m, закрыто, [], [(1.0, m)], 'фактура: ' + ', '.join(f'{a} {b}' for a, b in сч.items()), ширины=Wы or [0.0])


def _уровень(я, ст0, ч, л, ур, n, rng):
    y0, x0, y1, x1 = л['окно']; М = л['М']; H, Wd = М.shape; W = _W(я, л, ур); w = W / q; р = л['р']
    if 'T' not in л:
        к_, б_ = ч['свет_на_краску']; A = я.цвет_лин[y0 * q:y1 * q, x0 * q:x1 * q]; A = A[:A.shape[0] // q * q, :A.shape[1] // q * q].reshape(A.shape[0] // q, q, A.shape[1] // q, q, 3).mean((1, 3))
        A = np.pad(A, ((0, H - A.shape[0]), (0, Wd - A.shape[1]), (0, 0)), mode='edge'); л['T'] = оклаб(np.clip((A.reshape(-1, 3) - б_) / к_, 0, 1)).reshape(H, Wd, 3).astype(np.float32)
        yy, xx = np.mgrid[y0:y1, x0:x1] * q; вз = getattr(я, '_взгляд', None)
        if вз is not None: вз = np.asarray(вз); C = оклаб(в_лин(вз[np.minimum(yy, вз.shape[0] - 1), np.minimum(xx, вз.shape[1] - 1)]).reshape(-1, 3)).reshape(H, Wd, 3)
        else: C = оклаб(я._холст_план[np.minimum(yy // 4, я._холст_план.shape[0] - 1), np.minimum(xx // 4, я._холст_план.shape[1] - 1)].reshape(-1, 3)).reshape(H, Wd, 3)
        л['C'] = C.astype(np.float32)
    T, C = л['T'], л['C']; θ = _поток(_гл(T, М, max(0.5, 0.1 * w)), М, w * float(ур.get('поток_W', 1.0)), ч)
    Tσ = _гл(T, М, max(0.6, float(ур['σ_в_W']) * w)); Tσ = np.where(М[..., None], _вдоль(Tσ, θ, М, float(ур['вдоль_в_W']) * w), T).astype(np.float32)
    ст = dict(ст0, кисть=ур['кисть'], имя_кисти=f'фактура~{л["мат"]}~{ур["кисть"]}', **(р.get('письмо') or {}), **(ур.get('письмо') or {})); m = 0; Wы = []
    Hп, Wп = я._холст_план.shape[:2]; доп = float(ур['допуск']); порог = float(ур['порог']); полосы = [int(v) for v in ур.get('полос', [1])]; только = ур.get('только')
    for круг_ in range(int(ур.get('кругов', 3))):
        if m >= n: break
        E = np.sqrt(((C - Tσ) ** 2).sum(-1)) * М
        if только == 'свет': E = np.where((Tσ[..., 0] - C[..., 0] > 0) & (Tσ[..., 0] - ndi.gaussian_filter(Tσ[..., 0], 2.0 * w) > float(ур['светлее_на'])), E, 0.0)          # пряди света отдельным слоем: только гребни, светлее своего места
        S = ndi.uniform_filter(E, max(3, int(w)) | 1); ш = max(1.5, float(ур['шаг_затравок']) * w); gy, gx = np.mgrid[0:H:ш, 0:Wd:ш]
        gy = (gy + rng.uniform(0, ш, gy.shape)).astype(int).clip(0, H - 1).ravel(); gx = (gx + rng.uniform(0, ш, gx.shape)).astype(int).clip(0, Wd - 1).ravel()
        ок = М[gy, gx] & (S[gy, gx] > порог); gy, gx = gy[ок], gx[ок]; о_ = np.argsort(-S[gy, gx], kind='stable'); покрыто = np.zeros((H, Wd), bool); легло = 0
        for y, x in zip(gy[о_].tolist(), gx[о_].tolist()):
            if m >= n: break
            if покрыто[y, x]: continue
            луч = None
            for пов in ур['повороты']:
                P0 = _вести(θ, М, Tσ, x + 0.5, y + 0.5, math.radians(float(пов)), max(1.0, 0.35 * w), float(ур['длины_в_W'][-1]) * w, доп)
                if len(P0) < 2: continue
                L0 = float(np.hypot(*np.diff(P0, axis=0).T).sum())
                for Lк in ур['длины_в_W']:
                    if Lк is not ур['длины_в_W'][0] and L0 <= float(ур['длины_в_W'][0]) * w * 1.15: continue
                    P = _укоротить(P0, float(Lк) * w); кш = [float(v) for v in ур['ширины']]; пл = _полоса(P, 0.5 * max(кш) * w, H, Wd)
                    if пл is None: continue
                    ys0, xs0, d0, t0 = пл
                    for k_ in кш:
                        Wк = float(np.clip(k_ * W, *[float(v) for v in ур['кисть_px']]))
                        if Lк * W < 1.5 * Wк: continue
                        r = 0.5 * _ширина_тела(ч, ст['кисть']) * Wк / q; м = d0 <= r
                        if м.sum() < 4: continue
                        ys, xs, t = ys0[м], xs0[м], t0[м]; нат = Tσ[ys, xs]; под = C[ys, xs]; св = float(нат[:, 0].mean()) > float(ч['свет_от_L'])
                        iy = np.minimum((ys + y0) * q // 4, Hп - 1); ix = np.minimum((xs + x0) * q // 4, Wп - 1); с_т = ст['по_тону']['свет' if св else 'тень']; e = _e_тела(я, ст, с_т, ч, iy, ix, Wк)
                        было = np.sqrt(((под - нат) ** 2).sum(1)); вес = np.where(М[ys, xs], 1.0, float(ч['чужое']))
                        for пс in полосы:
                            if пс > 1 and Wк < float(ур.get('полосы_от_px', 24)): continue
                            кр, н = _замесы(я, под, e, нат, t, r, пс); стало = np.sqrt(((_после(под, e, кр, н) - нат) ** 2).sum(1)); в = float(((было - стало) * вес).sum()) * (1.0 if пс == 1 else float(ур.get('полосам', 0.97)))
                            if луч is None or в > луч[0]: луч = (в, P, Wк, кр, с_т, св, нат.mean(0), len(ys))
            if луч is None or луч[0] < float(ур['выигрыш_от']) * луч[7]: покрыто[y, x] = True; continue
            _, P, Wк, кр, с_т, св, ц, _n = луч; сух = (я._слой_план.copy(), я._сухо.copy(), я._сухость.copy()); я.х.фраза = None
            c = я.мазок(dict(ст, путь_как_есть=True), 'массы', 0, (P + [x0, y0]) * q, Wк, rng, я.растр['области'], 0, цель=из_оклаб(ц[None])[0], тон=dict(t=1.0 if св else 0.0, с=с_т), краска=кр[0] if len(кр) == 1 else кр)
            if c is None: покрыто[y, x] = True; continue
            я.n(ст['имя']); m += 1; легло += 1; Wы.append(Wк)
            ys, xs, t, r = _легло(я, ст, с_т, ч, C, (y0, x0), c, сух, кр); ж = np.abs(t) <= 0.8 * r; покрыто[ys[ж], xs[ж]] = True; покрыто[y, x] = True
        if not легло: break
    return m, Wы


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
