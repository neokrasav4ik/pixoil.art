# Ф7 «Что не писать?» (шаг 7б; переписано сменой 144 по приёмке 143): что живописец мог бы оставить за картиной. Только по кнопке,
# только показать: включает находку человек. Людей и того, что при них, не предлагаем.
#
# Прежняя мера (выбивается ли пятнышко из местного цвета) находила блики в листве, клочки облаков и камешки: они и правда
# выбиваются, но таких рядом сотня, это и есть лист и облако. Лишняя вещь — другая: она ОДНА такая, у неё резкий край, и без неё
# место легко продолжить соседями. Поэтому сперва собираются кандидаты — пятна, целые области анализа и прямые тонкие вещи (столб,
# провод), — а потом у каждого меряется:
#   видно      — чем место стало бы без вещи (гармоническое продолжение каймы) и насколько вещь от этого отличается, ΔE;
#   спокойно   — насколько пёстро вокруг: в пёстром убирать нечего, глаз и так не цепляется;
#   край       — на скольких пикселях происходит переход: у облака он мягкий, у вещи резкий;
#   одна ли    — сколько на картине таких же (цвет и размер): ряд капель, окна, листья, штакетник — не лишнее, а рисунок места;
#   своё ли    — сколько этого цвета рядом и без неё: кусок той же скалы или того же облака — не вещь.
#   ближе ли   — стоит ли вещь впереди того, что за ней (карта глубины), и один ли фон со всех сторон.
# Порога на «что это» нет: слов о предмете художник не знает и не выдумывает, говорит, где он и какой.
import math
import numpy as np
from scipy import ndimage as ndi
from убрать import _лаб, _ужать, гармонично

ЛЮДИ = ('лицо', 'кожа', 'волосы', 'одежда', 'вещь при человеке', 'человек')
ЖИВЫЕ = ЛЮДИ + ('животное',)
# «на стене» и «на полу» не говорим: скатерть и стол анализ зовёт то стеной, то полом
ГДЕ = {'небо': ('в небе', 'in the sky'), 'вода': ('на воде', 'on the water'), 'постройка': ('на постройке', 'on the building'), 'дорога': ('на дороге', 'on the road'),
       'земля': ('на земле', 'on the ground'), 'трава': ('в траве', 'in the grass'), 'дерево': ('в листве', 'in the foliage'), 'скала': ('на скале', 'on the rock'), 'цветы': ('в цветах', 'among flowers')}
МЕЛКО = 0.012          # доля длинной стороны: мельче этого вещь на картине и не видна — кисть её не возьмёт
ПОРОГ = 0.4          # вероятность, с которой находку ещё стоит показать: предлагаем выключенной, решает человек
# Что из мер важнее, не подобрано на глаз, а выучено (смена 145): логистическая регрессия на 531 кандидате с 60 фото, размеченных
# «лишнюю вещь человек мог бы убрать» — да, можно, нет. На чужих фото (каждое по очереди вне обучения) при пороге 0,35 две
# находки из трёх годятся, при 0,4 — три из четырёх (22 да, 15 можно, 12 нет; при 0,3 — 29, 23 и 26); прежнее произведение мер теряло столб и вилку. Учить заново — kod/учить_лишнее.py смены.
ВЕС = {'видно': 1.374, 'пёстро': -0.995, 'край': 0.553, 'таких': 0.002, 'своё': -13.982, 'редко': -1.173, 'часть': -0.432, 'облако': -2.05, 'площадь': 0.157, 'прямая': -3.934, 'сочность': -0.281, 'вытянут': -2.196, 'глуб': 1.448, 'фон': -1.58, 'светлее': -0.355, 'у_рамки': -0.912, 'на_небе': -1.452, 'на_листве': -1.212, 'на_скале': -1.084, 'не_знаю': -0.396, 'стойка': 2.235, 'св': -0.983}


def годится(q):
    """меры кандидата → вероятность, что это вещь, которую мог бы не писать живописец."""
    L, a, b = q['ц']; пл = max(q['площадь'], 1e-5); п = q['прямая']; з = q['сзади']
    x = dict(видно=math.log(q['видно'] + 1), пёстро=(1 - 0.5 * п) * math.log(q['пёстро'] + 2), край=min(q['край'], 2), таких=math.log1p(q['таких']), своё=q['своё'], редко=max(0, q['редко']) ** 0.5, часть=min(q['часть'], 3) ** 0.5, облако=q['облако'],
             площадь=math.log(пл) / 2, прямая=п, сочность=math.hypot(a, b) / 30, вытянут=(1 - п) * q['длина'] / пл ** 0.5 / 5, глуб=min(max(q['глуб'], -3), 5) / 3, фон=(1 - п) * min(q['фон'], 1.5), светлее=q['светлее'], у_рамки=q['у_рамки'],
             на_небе=з == 'небо', на_листве=з in ('дерево', 'трава'), на_скале=з == 'скала', не_знаю=з == 'не знаю', стойка=п * q['стоя'])
    return 1.0 / (1.0 + math.exp(-ВЕС['св'] - sum(ВЕС[k] * float(v) for k, v in x.items())))


def _ряд(q, все, h, w):
    """такие же вещи, что и q (цвет и размер), — одной находкой: капли соуса убирают все разом или не трогают вовсе."""
    ц, в = np.array(q['м']['ц']), q['м']['видно']; свои = [q]
    for r in все:
        дц = np.sqrt(((np.array(r['м']['ц']) - ц) ** 2).sum()) / в; тот_же = r['м']['сзади'] == q['м']['сзади']          # анализ порой зовёт соседние куски одной скатерти разным: совсем тот же цвет важнее
        if r is q or r['прямая'] != q['прямая'] or abs(r['м']['глуб'] - q['м']['глуб']) > 3.0 or дц > (0.5 if тот_же else 0.25) or abs(math.log(r['м']['площадь'] / q['м']['площадь'])) > (2.2 if дц < 0.25 else 1.4): continue
        if all(abs(r['о'][0].start - s['о'][0].start) + abs(r['о'][1].start - s['о'][1].start) > 6 for s in свои): свои.append(r)
    if len(свои) < 3: return q
    М = np.zeros((h, w), bool); К = np.zeros((h, w), bool)
    for s in свои: М[s['о']] |= s['М']; К[s['о']] |= s['кольцо']
    return dict(q, о=np.s_[0:h, 0:w], М=М, кольцо=К & ~М, много=int(ndi.label(М, np.ones((3, 3), bool))[1]))


def _пятна(I, дл):
    """пятна, что выбиваются из местного цвета, на трёх масштабах → [(окно, маска)]."""
    h, w = I.shape[:2]; гл = lambda a, s: ndi.gaussian_filter(a, s, mode='nearest'); out = []
    for s in (дл / 110.0, дл / 45.0, дл / 20.0):
        вес = np.ones((h, w), np.float32)
        for _ in range(4):          # местный цвет без самого пятна: точки, что выбиваются, выходят из среднего
            Σ = np.maximum(гл(вес, s), 0.02); B = np.stack([гл(I[..., c] * вес, s) for c in range(3)], -1) / Σ[..., None]; r = np.sqrt(((I - B) ** 2).sum(-1)); σ = np.sqrt(гл(r * r * вес, s) / Σ); вес = (r < 2.5 * np.maximum(σ, 1.0)).astype(np.float32)
        мет, n = ndi.label(ndi.binary_closing((r > 3.0 * np.maximum(σ, 1.5)) & (r > 9.0), np.ones((3, 3), bool), iterations=2), np.ones((3, 3), bool))
        for i, sl in enumerate(ndi.find_objects(мет), 1): out.append((sl, мет[sl] == i))
    return out


def _выпукло(М):
    """площадь выпуклой оболочки маски."""
    from scipy.spatial import ConvexHull
    yy, xx = np.nonzero(М & ~ndi.binary_erosion(np.pad(М, 1))[1:-1, 1:-1])
    P = np.concatenate([np.stack([xx + a, yy + b], 1) for a in (0, 1) for b in (0, 1)]).astype(float); return max(1.0, float(ConvexHull(P).volume))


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


def предложить(карта, цель, сколько=5, все_подряд=False):
    """→ [dict(место=bool H×W, вид, слова, слова_en, сила)], сильные первыми; нечего — пусто."""
    ш = 2; H, W = цель.shape[:2]; I = _ужать(_лаб(цель), ш); h, w = I.shape[:2]; дл = max(h, w); обл = карта['области_растр'][::ш, ::ш][:h, :w]
    мат = {int(о['id']): о.get('материал') for о in карта['области']}; люди = np.isin(обл, [i for i, m in мат.items() if m in ЖИВЫЕ])
    for л in карта.get('лица') or []: x0, y0, x1, y1 = [int(v / ш) for v in л['рамка']]; люди[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = True
    люди = ndi.binary_dilation(люди, iterations=max(2, дл // 120))
    БЛ = np.asarray(карта['близость'], np.float32)[::ш, ::ш][:h, :w]; бр = max(1e-3, float(np.quantile(БЛ, 0.95) - np.quantile(БЛ, 0.05))) / 10.0; МТ = карта['материал_растр'][::ш, ::ш][:h, :w]
    # кандидаты
    пятна = _пятна(I, дл); канд = [(sl, м, False) for sl, м in пятна]
    for i, sl in enumerate(ndi.find_objects(обл.astype(np.int32)), 1):
        if sl is not None: канд.append((sl, обл[sl] == i, False))
    for л in _прямые(I, дл):
        q = _вещь_по_оси(I, л)
        if q is not None: канд.append((*q, True))
    мелко = (МЕЛКО * дл) ** 2; все = []          # все пятна картины (и мелкие тоже): цвет и размер — чтобы узнать, одна ли вещь
    for sl, м in пятна:
        if м.sum() >= 6: все.append((*I[sl][м].mean(0), math.log(м.sum()), sl[0].start + м.shape[0] / 2, sl[1].start + м.shape[1] / 2))
    все = np.array(все) if все else np.zeros((0, 6)); мал = I[::4, ::4].reshape(-1, 3); out = []
    for sl, м, прямая in канд:
        пл = float(м.sum()); выс, шир = м.shape; длина = math.hypot(выс, шир)
        if пл < (0.35 * мелко if прямая else мелко) or пл > 0.035 * h * w: continue
        if sl[0].start == 0 and sl[0].stop == h or sl[1].start == 0 and sl[1].stop == w and not прямая: continue
        k = int(max(5, min(0.6 * math.sqrt(пл), дл / 25.0))); y0, y1, x0, x1 = max(0, sl[0].start - k - 2), min(h, sl[0].stop + k + 2), max(0, sl[1].start - k - 2), min(w, sl[1].stop + k + 2); о = np.s_[y0:y1, x0:x1]
        М = np.zeros((y1 - y0, x1 - x0), bool); М[sl[0].start - y0:sl[0].stop - y0, sl[1].start - x0:sl[1].stop - x0] = м; М = ndi.binary_fill_holes(М); пл = float(М.sum())
        if люди[о][М].mean() > 0.05: continue
        Мш = ndi.binary_dilation(М, iterations=2); d = ndi.distance_transform_edt(~Мш); кольцо = (d > 0) & (d <= k); J = I[о]; п_ = 1 if J.shape[0] * J.shape[1] < 60000 else 2 if J.shape[0] * J.shape[1] < 240000 else 4
        Jг = np.stack([ndi.gaussian_filter(J[..., c] * ~Мш, 2.0) for c in range(3)], -1) / np.maximum(ndi.gaussian_filter((~Мш).astype(np.float32), 2.0), 1e-3)[..., None]
        зап = np.repeat(np.repeat(гармонично(Jг[::п_, ::п_].astype(np.float64), Мш[::п_, ::п_]), п_, 0), п_, 1)[:J.shape[0], :J.shape[1]]
        рз = np.sqrt(((J - зап) ** 2).sum(-1)); видно = float(np.median(рз[М])); пёстро = float(np.sqrt(((J - np.stack([ndi.gaussian_filter(J[..., c], k / 2.0) for c in range(3)], -1))[кольцо] ** 2).sum(-1).mean())) if кольцо.any() else 99.0
        внутри = М & ~ndi.binary_erosion(М, iterations=2); край = ndi.gaussian_gradient_magnitude(J[..., 0], 0.8) + ndi.gaussian_gradient_magnitude(J[..., 1], 0.8) + ndi.gaussian_gradient_magnitude(J[..., 2], 0.8); кр = float(np.median(ndi.maximum_filter(край, 5)[внутри])) / max(4.0, видно)
        ц = np.median(J[М], 0); таких = 0
        if len(все): р = np.hypot((все[:, 4] - sl[0].start - м.shape[0] / 2), (все[:, 5] - sl[1].start - м.shape[1] / 2)); таких = int(((np.sqrt(((все[:, :3] - ц) ** 2).sum(1)) < 0.5 * видно) & (np.abs(все[:, 3] - math.log(пл)) < 1.4) & (р > 0.5 * длина)).sum())
        рядом = np.sqrt(((J[кольцо] - ц) ** 2).sum(-1)) if кольцо.any() else np.zeros(1); своё = float((рядом < 0.4 * видно).mean())
        редко = float((np.sqrt(((мал - ц) ** 2).sum(1)) < 0.35 * видно).mean()) - пл / (h * w)          # цвет, которого на картине много, — не вещь, а кусок большого: просвет неба в кроне, ветка той же сосны
        r_ = int(0.5 * k + 0.35 * длина); Y0, Y1, X0, X1 = max(0, y0 - r_), min(h, y1 + r_), max(0, x0 - r_), min(w, x1 + r_); лб, _ = ndi.label(np.sqrt(((I[Y0:Y1:2, X0:X1:2] - ц) ** 2).sum(-1)) < 0.4 * видно); Мб = np.zeros((Y1 - Y0, X1 - X0), bool); Мб[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = М; Мб = Мб[::2, ::2]; св = np.unique(лб[Мб]); св = св[св > 0]
        часть = float((np.isin(лб, св) & ~Мб).sum()) / max(1.0, float(Мб.sum()))          # тот же цвет тянется дальше: это часть чего-то, а не вся вещь
        облако = мат.get(int(np.bincount(обл[о][кольцо]).argmax())) == 'небо' and ц[0] > float(np.median(J[кольцо][:, 0])) and math.hypot(ц[1], ц[2]) < 20 if кольцо.any() else False
        бл = БЛ[о]; глуб = float(np.median(бл[М]) - np.median(бл[кольцо])) / бр if кольцо.any() else 0.0          # стоит ли вещь ближе того, что за ней
        yк, xк = np.nonzero(кольцо); сектор = ((np.arctan2(yк - np.nonzero(М)[0].mean(), xк - np.nonzero(М)[1].mean()) + math.pi) / (2 * math.pi) * 7.999).astype(int); ЦК = J[кольцо]; сс = [np.median(ЦК[сектор == q], 0) for q in range(8) if (сектор == q).sum() >= 4]
        фон = float(np.sqrt(((np.array(сс) - np.median(ЦК, 0)) ** 2).sum(1)).mean()) / max(4.0, видно) if len(сс) > 2 else 1.0          # один ли фон со всех сторон
        перим = float((М & ~ndi.binary_erosion(np.pad(М, 1))[1:-1, 1:-1]).sum()); гладко = 4 * math.pi * пл / max(1.0, перим) ** 2; полно = пл / _выпукло(М)
        светлее = float(ц[0] - np.median(ЦК[:, 0])) / 30.0 if len(ЦК) else 0.0; мк = np.bincount(МТ[о][кольцо].astype(np.int64)).argmax() if len(ЦК) else 0; свой_мат = float((МТ[о][М] == мк).mean()); у_рамки = int(sl[0].start <= 1 or sl[1].start <= 1 or sl[0].stop >= h - 1 or sl[1].stop >= w - 1)
        сзади = (мат.get(int(np.bincount(обл[о][кольцо]).argmax())) or '') if len(ЦК) else ''
        м_ = dict(видно=round(видно, 1), пёстро=round(пёстро, 1), край=round(кр, 2), таких=таких, своё=round(своё, 2), редко=round(редко, 3), часть=round(часть, 2), облако=int(облако), глуб=round(глуб, 2), фон=round(фон, 2), гладко=round(гладко, 2), полно=round(полно, 2), светлее=round(светлее, 2), свой_мат=round(свой_мат, 2), у_рамки=у_рамки, стоя=round(выс / длина, 2), сзади=сзади, длина=round(длина / дл, 3), площадь=round(пл / (h * w), 5), прямая=int(прямая), ц=[round(float(v), 1) for v in ц]); м_['годится'] = round(годится(м_), 2)
        if м_['годится'] >= 0.5 * ПОРОГ or все_подряд: out.append(dict(сила=м_['годится'], о=о, М=М, прямая=прямая, кольцо=кольцо, м=м_))
    if все_подряд: return I, out
    out.sort(key=lambda q: -q['сила']); взято = np.zeros((h, w), bool); итог = []
    for q in out:
        if len(итог) >= сколько or q['сила'] < ПОРОГ: break
        if взято[q['о']][q['М']].mean() > 0.2: continue
        q = _ряд(q, out, h, w)
        место = np.zeros((h, w), bool); место[q['о']] = q['М']; место = ndi.binary_dilation(место, iterations=2); взято |= ndi.binary_dilation(место, iterations=4)
        итог.append(dict(место=np.repeat(np.repeat(место, ш, 0), ш, 1)[:H, :W], вид='линия' if q['прямая'] else 'пятно', сила=q['сила'], мера=q['м'], **_слова(q, I, обл, мат)))
    return итог


ЦВЕТ = ((('тёмное', 'dark'), lambda L, C, t: L < 32 and C < 18), (('светлое', 'light'), lambda L, C, t: L > 72 and C < 18), (('серое', 'grey'), lambda L, C, t: C < 18), (('красное', 'red'), lambda L, C, t: t < 45 or t >= 340), (('жёлтое', 'yellow'), lambda L, C, t: 75 <= t < 115 and L > 55),
        (('коричневое', 'brown'), lambda L, C, t: 45 <= t < 115 and L < 55), (('рыжее', 'orange'), lambda L, C, t: 45 <= t < 75), (('зелёное', 'green'), lambda L, C, t: 115 <= t < 190), (('синее', 'blue'), lambda L, C, t: 190 <= t < 300), (('лиловое', 'purple'), lambda L, C, t: True))


def _слова(q, I, обл, мат):
    """какая вещь и где: цвет, вид, на чём и в какой части кадра — чтобы две находки не назывались одинаково."""
    h, w = обл.shape; о, М = q['о'], q['М']; L, a, b = np.median(I[о][М], 0); C, t = math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360; цв = next(с for с, п in ЦВЕТ if п(L, C, t))
    yy, xx = np.nonzero(М); y, x = (yy.mean() + о[0].start) / h, (xx.mean() + о[1].start) / w; ид = np.bincount(обл[о][q['кольцо']]).argmax(); где = ГДЕ.get(мат.get(int(ид)), ('', ''))
    стоя = np.ptp(yy) > 2 * np.ptp(xx); ru = цв[0] + ' пятно'; en = цв[1] + ' spot'
    if q['прямая']: ж = lambda s: {'тёмное': 'тёмная', 'светлое': 'светлая', 'серое': 'серая', 'синее': 'синяя'}.get(s, s[:-2] + 'ая'); ru = ж(цв[0]) + (' стойка' if стоя else ' линия'); en = цв[1] + (' upright' if стоя else ' line')
    if q.get('много', 1) > 1: мн = lambda s: {'синее': 'синие'}.get(s, s[:-2] + 'ые') if s != 'рыжее' else 'рыжие'; ru = f"{мн(цв[0])} {'линии' if q['прямая'] else 'пятна'} ({q['много']})"; en = f"{цв[1]} {'lines' if q['прямая'] else 'spots'} ({q['много']})"
    стор = ('слева', 'left') if x < 0.36 else ('справа', 'right') if x > 0.64 else ('посередине', 'centre'); вс = ('вверху', 'top') if y < 0.33 else ('внизу', 'bottom') if y > 0.67 else ('', '')
    return dict(слова=' '.join(s for s in (ru, где[0], стор[0], вс[0]) if s), слова_en=' '.join(s for s in (en, где[1] + ',' if где[1] else '', вс[1], стор[1]) if s))
