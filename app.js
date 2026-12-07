// pixoil.art — страница: картинка → раскладка → письмо маслом, всё в Web Worker (worker.js).
const V = '45';
const $ = (id) => document.getElementById(id);
$('ver').textContent = 'v' + V;      // версия сайта на странице: видно, свежая ли вкладка
const view = $('view'), ctx = view.getContext('2d');
const tIn = $('t'), nIn = $('n'), sideIn = $('side'), gIn = $('g'), kIn = $('k'), pIn = $('p'), dIn = $('d'), bigIn = $('big');
// телефон или планшет: у вкладки мало памяти, несколько маляров (у каждого свой Python и холст) её роняют — «авто» берёт меньше
const MOBILE = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1) ? 'ios' : (/Android/.test(navigator.userAgent) ? 'android' : '');
const sideVal = () => (+sideIn.value < 640 ? 0 : +sideIn.value);      // 0 — авто: холст подбирается по сетке
function showSide(real) { $('sideOut').textContent = sideVal() ? sideVal() + ' px' : L('auto') + (real ? ' · ' + real + ' px' : ''); }
function showW() { $('wOut').textContent = +$('w').value ? $('w').value : L('auto'); }
function showK(real) { $('kOut').textContent = +kIn.value ? kIn.value : L('auto') + (real ? ' · ' + real : ''); }

const st = {
  worker: null, ready: false, busy: false, job: 0, sentImageTo: null,
  image: null, imageId: 0, smartOn: true, N: 'авто', Nsug: null, seed: newSeed(), lastPng: null, name: 'pixoil',
  light: (() => { try { const v = localStorage.getItem('pixoilLight'); return v == null ? 1 : Math.min(1, Math.max(0, +v)); } catch (e) { return 1; } })(),      // свет на готовой картине 0…1 (1 — полуматовый, как письмо)
  t0: 0, total: 0, stages: [], lastN: 0,
};


// ---------- языки ----------
const ABOUT = '<a href="https://github.com/neokrasav4ik/aibrush">https://github.com/neokrasav4ik/aibrush</a><br><a href="https://github.com/neokrasav4ik/pixoil.art">https://github.com/neokrasav4ik/pixoil.art</a>';
const TXT = {
  en: {
    tag: 'any picture, painted in oil',
    dropTitle: 'Drop a picture here', or: 'or', choose: 'choose a file', paste: ', paste one (Ctrl+V or right-click → Paste), or', sample: 'try a sample',
    private: 'Your picture never leaves your browser: everything is painted right on your device.',
    original: 'original', grid: 'pixel grid', style: 'Stroke', pixel: 'By cells', oil: 'By form',
    cells: 'Grid size', coarse: 'Coarse', fine: 'Fine',
    smart: 'Smart cells', even: 'Even grid', bold: 'Bold',
    impasto: 'Paint', ragged: 'Ragged', smooth: 'smooth', thick: 'Impasto', big: 'Bigger strokes',
    detail: 'Detail', detailOff: 'As is', detailFull: 'Every blade',
    tipDetail: 'How fine the shapes get on top of the cell painting. Each cell is split into smaller parts, down to a single canvas pixel at the far right; shapes of that size are taken from the picture and painted with a wide brush through masking tape, colour by colour. The Stroke slider sets their language: "By cells" gives stepped shapes on a finer grid (small pixels), "By form" gives smooth ones. 0: no fine pass, the painting is as before. Flat areas stay as they are. On fine grids (small cells) the slider also sets how much of the picture gets this pass: at the left only the places where the painting is furthest from the picture, at the far right all of them. Takes extra time, up to about as long again at the far right. It changes only the painting.',
    tipImpasto: 'How the paint lies. At 0.2: ragged — the brush runs dry inside the stroke, dry and scruffy bristles, torn starts, ends and bodies, the underpainting shows through; further left the same ragged paint gets thinner, with less relief under the light. At 0.6: smooth — a thin, opaque, even layer whose strokes are blended into each other, like controlled gouache. Right: impasto — thick paint, the brush is reloaded for every stroke and gives the paint away along it. With the Stroke slider at "By cells" and with big cells everything left of smooth simply stays smooth. It changes only the painting, not the grid.',
    tipBig: 'Works when the Stroke slider is at 0.30 or further right. On: the brush is wider than a cell, strokes are longer, a two-cell brush also covers uneven areas and small corrections are made only where really needed — fewer tiny patches, less fine detail (the Detail slider brings it back). Off: strokes keep the size they had before.',
    tipStyle: 'How the brush treats the grid. Left: strokes stay inside their cells and the pixel grid shows. Right: strokes get longer and looser, follow the shapes and cross cell borders. It changes only the painting, not the grid.',
    tipCells: 'How many cells fit along the long side of the picture. Fewer: big cells, a bolder and more general picture. More: small cells, more detail, slower painting. "suggested" is the value picked for this picture.',
    tipSmart: 'Merges similar neighbouring cells into bigger ones: flat areas get big strokes, details keep small brushes. Further right merges more boldly. 0 turns it off: an even grid.',
    tipCanvas: 'Size of the painting in pixels. A smaller canvas paints faster; a bigger one needs more memory. Leftmost is auto: picked from the grid.',
    tipPaints: 'How many paints are mixed on the palette. More paints: closer colours; fewer: a more poster-like picture. Leftmost is auto: picked from the picture and the grid.',
    leaves: (i) => `, merged into ${i.n} cells of different sizes`,
    dice: '🎲 Another seed', diceTitle: 'Paint again with a different hand (new random seed)', save: 'Download PNG', saveTitle: 'Downloads the painting as shown, with the relief light set in the corner of the painting',
    reset: '↺ Start over', resetTitle: 'Clear the picture and settings, stop painting',
    saveFlat: 'PNG without relief light', light: '☀ Light', lightTitle: 'Relief light on the finished painting: 0 — no light, colour only (as while painting); 100 % — semi-matte light, the paint ridges catch it. Changes only the view and the downloaded PNG, not the painting', export: 'Paint the same strokes larger:',
    s_xprog: (k, s) => `Repainting at ×${k}: ${s} s (×2 takes about 5–10 min, ×3 about 15–20 min)`,
    s_xdone: (i, s) => `Large version ready: ${i.W} × ${i.H}, ${s} s`,
    workers: 'Painters at once', tipWorkers: 'Big grids are painted by several workers side by side, one per CPU core; the picture is exactly the same. Leftmost is auto: picked by your device.',
    more: 'More settings', canvas: 'Canvas size', paints: 'Paints on the palette', seed: 'Seed:',
    about: ABOUT,
    s_pyodide: 'Starting Python in your browser…',
    s_packages: 'Loading the paint engine (about 35 MB on the first visit)…',
    s_engine: 'Setting out the paints…',
    s_layout: 'Laying the picture out on a grid…',
    s_paint: 'Starting to paint…',
    s_ready: 'Ready. Drop a picture to start.',
    s_laid: (i) => `Grid ${i.W} × ${i.H}${i.n ? L('leaves', i) : ''}, ${i.k} paints. Adjust the sliders and press Paint.`,
    s_stopped: 'Stopped.', paint: '🖌 Paint', stop: '■ Stop',
    s_wait: 'Still loading, painting will start right after…',
    s_grid: (i) => `Grid ${i.W} × ${i.H}${i.n ? L('leaves', i) : ''}, ${i.k} paints. Starting to paint…`,
    s_stale: (i) => (i ? `Grid ${i.W} × ${i.H}${i.n ? L('leaves', i) : ''}, ${i.k} paints. ` : '') + 'Settings changed: the painting still shows the old ones. Press Paint to repaint (click the pixel grid to compare).',
    s_frame: (n, s) => `Painting: stroke ${n} · ${s} s`,
    s_done: (n, s, i) => `Done: ${n} strokes in ${s} s · grid ${i.W} × ${i.H}`,
    s_err: 'Something went wrong', s_open: 'Could not open this picture.',
    cellsVal: (n, tip) => `${n} cells` + (tip ? ' · suggested' : ''), auto: 'auto',
    sp: 'Smart painter (experiment)', spSave: 'Download the map files', spBudget: 'Strokes:',
    tipSpBudget: 'About how many strokes the smart painter lays, any number from 10. The budget is not a number of equal strokes: the brush size comes from the form and the importance of the place, and the budget decides how far the painter gets. A few huge strokes go to the background, more and smaller ones to the main subject. With few strokes part of the canvas stays toned ground. The brush is never narrower than 8 px, so beyond some tens of thousands the painter lays as many as fit and says how many. Time grows with the number.',
    sp_wait: 'The analysis is not finished yet: press Paint when the map of areas is ready.',
    sp_stage: (name, n, s) => `Stage "${spName(name)}" done · stroke ${n} · ${s} s`,
    spManner: 'Manner:', spM_tight: 'tight', spM_loose: 'loose', spStop: 'Paint up to:', spS_all: 'the end', spS_under: 'underpainting', spS_masses: 'masses',
    tipSpManner: 'Two opposite manners of the same painter. Tight: the brush is no wider than the form, strokes are shorter and follow the form, colour is taken as is. Loose: a wider brush, longer and freer strokes, softer joins, broken colour, warmer lights and cooler shadows.',
    tipSpStop: 'The painter works in stages: the underpainting closes the background with long wide strokes, then the masses of light and shade of the background, then of the main subject (with a smaller brush), then filling in the areas (when there are enough strokes). You can stop after a stage; the strokes are planned the same way, so a picture stopped after a stage equals that stage in the strip of the full picture.',
    spStyle: 'Style', tipSpStyle: 'A style is a filled-in recipe of the painting: which stages there are and how each one is painted. Tight leans to realism, Loose to impressionism, Bold to expression. The example on each card is painted by this painter in 300 strokes.',
    spDetail: 'How far to paint', spExpert: 'Expert ▸', spExpertH: 'Recipe by stages', spExpClose: 'hide',
    opOn: 'Experiments (search)', tipOp: 'Search modules: ideas tried in parallel with the main plan. Off — the painter is the same as without them, to the last pixel. The module and its sliders apply to the next painting; what it learned is shown under the sliders.',
    tipSpExpert: 'The recipe of the chosen style, stage by stage. Each slider starts where the style puts it; move only what you need. A moved slider is highlighted. Save recipe writes a file with the style and your sliders; Load recipe brings it back and paints the same picture with the same seed.',
    spResetK: 'Back to the style', spSaveR: 'Save recipe', spLoadR: 'Load recipe', spOwn: 'own recipe', sp_badrecipe: 'This file is not a recipe of version 2.',
    sp_recipe: (n, k) => `Recipe: ${n}` + (k ? ` · sliders moved: ${k}` : ''), spDl: 'download', spFinal: 'final',
    spStagesGot: 'Download the canvas after a stage:', sp_frame_out: (n) => `Warning: ${n} strokes went outside their planned frame; with several painters a little paint may be lost there.`,
    sp_done: (i, s) => `Done: ${i['мазков']} strokes (asked for ${i['бюджет']}) in ${s} s · ${i.W} × ${i.H}`,
    tipSp: 'An experiment, off by default. When on, the picture is analysed right in your browser: four small neural networks (about 80 MB, downloaded once and kept by the browser) find what is where, how far it is, where the light and the main subject are. You can look at the maps as layers over the picture and point at the main subject yourself. Paint then uses the new painter: it paints in stages like a painter (underpainting of the background, masses of the background, masses of the main subject), in the style you pick; the expert panel on the right moves the recipe stage by stage. Your picture never leaves your device.',
    sp_pixel: 'Off: with large cells and the stroke "By cells" the picture is painted pixel-style, the smart painter does not work there. Move Stroke to the right or make the grid finer.',
    sp_python: 'Analysis: starting…', sp_open: 'Analysis: reading the picture…', sp_weights: (mb) => `Analysis: downloading the networks (${mb} MB, once)…`,
    sp_net: (n) => `Analysis: network "${n}"…`, sp_faces: 'Analysis: faces…', sp_map: 'Analysis: building the map of areas…', sp_main: 'Moving the main subject…',
    sp_fail: 'The analysis did not work, the usual painting is not affected', sp_paused: 'The analysis was stopped while painting and will run again afterwards.',
    sp_info: (i, s, mb) => `${i['областей']} areas · sure ${Math.round(100 * i['уверенно'])} % · unknown ${Math.round(100 * i['не_знаю'])} % · ${s} s` + (mb ? ` · ${mb} MB downloaded` : ''),
    sp_mainHint: 'Click the picture to point at the main subject.', sp_auto: 'Back to automatic',
    sp_read: (o) => `${spName(o['материал'])}${o['материал'] === 'не знаю' ? (o['догадка'] ? ` (networks said: ${spName(o['догадка'])})` : '') : ` · ${spName(o['ступень'])} ${o['уверенность'].toFixed(2)}`} · ${spName(o['род'])} · depth ${o['план'].toFixed(2)} · focus ${o['резкость'].toFixed(2)} · main ${o['главное'].toFixed(2)}`,
    spL_off: 'Picture', 'spL_области': 'Areas', 'spL_крупные': 'Masses', 'spL_план': 'Depth', 'spL_массы': 'Light & shade', 'spL_главное': 'Main', 'spL_уверенность': 'Confidence', 'spL_направления': 'Directions', 'spL_нейтрально': 'Surface',
    'spT_области': 'Material of each area; grey is "unknown".', 'spT_крупные': 'Big masses by kind.', 'spT_план': 'Lighter is closer.', 'spT_массы': 'Light and shade in a few steps, as seen through half-closed eyes.',
    'spT_главное': 'Bright is important; circles are the centres of interest, the first one leads.', 'spT_уверенность': 'Green: sure, yellow: likely, grey: unknown.', 'spT_направления': 'Blue: along the form (from depth), yellow: along the picture\'s own strokes.',
    'spT_нейтрально': 'What the surface is like, measured from the picture without naming the material:',
  },
  ru: {
    tag: 'любая картинка, написанная маслом',
    dropTitle: 'Перетащите картинку сюда', or: 'или', choose: 'выберите файл', paste: ', вставьте из буфера (Ctrl+V или правой кнопкой → «Вставить») или', sample: 'возьмите пример',
    private: 'Картинка не покидает ваш браузер: всё пишется прямо на вашем устройстве.',
    original: 'исходник', grid: 'пиксельная сетка', style: 'Мазок', pixel: 'По клеткам', oil: 'По форме',
    cells: 'Размер сетки', coarse: 'Крупно', fine: 'Мелко',
    smart: 'Умные клетки', even: 'Ровная сетка', bold: 'Крупнее',
    impasto: 'Краска', ragged: 'Рвано', smooth: 'гладко', thick: 'Пастозно', big: 'Крупный мазок',
    detail: 'Детализация', detailOff: 'Как есть', detailFull: 'Каждая травинка',
    tipDetail: 'Насколько мелкой становится форма поверх письма по клеткам. Клетка делится на части, у правого края до одного пикселя холста; формы такого размера берутся с картинки и пишутся широкой кистью через малярную ленту, краска за краской. Язык формы задаёт «Мазок»: «по клеткам» даёт ступенчатые формы по мелкой сетке (мелкий пиксель), «по форме» гладкие. 0: прохода нет, письмо прежнее. Ровные места остаются как есть. На мелкой сетке (маленькая клетка) ползунок задаёт ещё и долю картины под этим проходом: слева только места, где письмо дальше всего от картинки, у правого края все. Добавляет времени, в крайнем правом положении примерно ещё столько же. Меняет только письмо.',
    tipImpasto: 'Как лежит краска. На 0,2: рвано — краска кончается внутри мазка, сухая и растрёпанная кисть, рваные вход, выход и тело мазка, в просветах виден подмалёвок; левее то же рвано, но краска всё тоньше и под светом меньше густоты. На 0,6: гладко — тонкий кроющий ровный слой, мазки втёрты друг в друга, как контролируемая гуашь. Вправо: пастозно — густая краска, кисть набирает её на каждый мазок заново и отдаёт вдоль него. Когда «Мазок» стоит у края «По клеткам» и при крупной клетке, всё левее «гладко» просто остаётся гладким. Меняет только письмо, сетку не меняет.',
    tipBig: 'Работает, когда «Мазок» стоит на 0,30 и правее. Включено: кисть шире клетки, мазки длиннее, кисть в две клетки идёт и по неровным местам, а мелкие поправки кладутся только там, где без них нельзя — меньше мелких заплаток, меньше мелких подробностей (их возвращает «Детализация»). Выключено: мазки прежнего размера.',
    tipStyle: 'Как кисть обходится с сеткой. Влево: мазки держатся своих клеток, видна пиксельная сетка. Вправо: мазки длиннее и свободнее, идут по форме и переходят границы клеток. Меняет только письмо, сетку не меняет.',
    tipCells: 'Сколько клеток укладывается по длинной стороне картинки. Меньше: крупные клетки, картина обобщённее. Больше: мелкие клетки, больше деталей, письмо дольше. «совет» — значение, подобранное под эту картинку.',
    tipSmart: 'Сливает похожие соседние клетки в крупные: ровным местам — крупные мазки, деталям — мелкие кисти. Чем правее, тем смелее слияние. 0 — выключено, ровная сетка.',
    tipCanvas: 'Размер картины в пикселях. Чем меньше холст, тем быстрее письмо; чем больше, тем больше памяти. Крайнее левое — авто: по сетке.',
    tipPaints: 'Сколько красок смешано на палитре. Больше красок — точнее цвет, меньше — плакатнее. Крайнее левое — авто: по картинке и сетке.',
    leaves: (i) => `, собрана в ${i.n} клеток разного размера`,
    dice: '🎲 Другой сид', diceTitle: 'Написать заново другой рукой (новый случайный сид)', save: 'Скачать PNG', saveTitle: 'Скачивает картину так, как она показана: со светом рельефа, выставленным в углу картины',
    reset: '↺ Сначала', resetTitle: 'Убрать картинку и настройки, остановить письмо',
    saveFlat: 'PNG без света рельефа', light: '☀ Свет', lightTitle: 'Свет рельефа на готовой картине: 0 — без света, только цвет (как по ходу письма); 100 % — полуматовый свет, валики краски ловят его. Меняет только вид и скачанный PNG, не письмо', export: 'Переписать те же мазки крупнее:',
    s_xprog: (k, s) => `Переписываю в ×${k}: ${s} с (×2 — около 5–10 мин, ×3 — около 15–20 мин)`,
    s_xdone: (i, s) => `Большая версия готова: ${i.W} × ${i.H}, ${s} с`,
    workers: 'Маляров сразу', tipWorkers: 'Большие сетки пишут несколько воркеров рядом, по одному на ядро процессора; картина выходит точно та же. Крайнее левое — авто: по устройству.',
    more: 'Ещё настройки', canvas: 'Размер холста', paints: 'Красок в палитре', seed: 'Сид:',
    about: ABOUT,
    s_pyodide: 'Запускаю Python в браузере…',
    s_packages: 'Загружаю движок живописи (около 35 МБ при первом заходе)…',
    s_engine: 'Раскладываю краски…',
    s_layout: 'Раскладываю картинку на клетки…',
    s_paint: 'Начинаю писать…',
    s_ready: 'Готово. Перетащите картинку, чтобы начать.',
    s_laid: (i) => `Сетка ${i.W} × ${i.H}${i.n ? L('leaves', i) : ''}, ${i.k} красок. Настройте ползунки и нажмите «Писать».`,
    s_stopped: 'Остановлено.', paint: '🖌 Писать', stop: '■ Стоп',
    s_wait: 'Ещё загружаюсь, письмо начнётся сразу после…',
    s_grid: (i) => `Сетка ${i.W} × ${i.H}${i.n ? L('leaves', i) : ''}, ${i.k} красок. Начинаю писать…`,
    s_stale: (i) => (i ? `Сетка ${i.W} × ${i.H}${i.n ? L('leaves', i) : ''}, ${i.k} красок. ` : '') + 'Настройки изменены, картина пока по прежним. Нажмите «Писать», чтобы переписать (щелчок по пиксельной сетке — сравнить).',
    s_frame: (n, s) => `Пишу: мазок ${n} · ${s} с`,
    s_done: (n, s, i) => `Готово: ${n} мазков за ${s} с · сетка ${i.W} × ${i.H}`,
    s_err: 'Что-то пошло не так', s_open: 'Не получилось открыть эту картинку.',
    cellsVal: (n, tip) => `${n} клеток` + (tip ? ' · совет' : ''), auto: 'авто',
    sp: 'Умный художник (эксперимент)', spSave: 'Скачать файлы карты', spBudget: 'Мазков:',
    tipSpBudget: 'Около скольких мазков положит умный художник, любое число от 10. Бюджет — не число одинаковых мазков: размер кисти задают форма и важность места, а бюджет решает, как далеко художник успеет зайти. Фону достаётся несколько огромных ходов, главному больше ходов мельче. На малом числе часть холста остаётся тонированным грунтом. Кисть не бывает уже 8 px, поэтому после десятков тысяч художник положит столько, сколько помещается, и скажет, сколько вышло. Время растёт с числом.',
    sp_wait: 'Анализ ещё не закончен: нажмите «Писать», когда карта областей будет готова.',
    sp_stage: (name, n, s) => `Стадия «${spName(name)}» готова · мазок ${n} · ${s} с`,
    spManner: 'Манера:', spM_tight: 'собранная', spM_loose: 'свободная', spStop: 'Писать до:', spS_all: 'конца', spS_under: 'подмалёвка', spS_masses: 'масс',
    tipSpManner: 'Две противоположные манеры одного художника. Собранная: кисть не шире формы, ходы короче и идут по форме, цвет берётся как есть. Свободная: кисть шире, ходы длиннее и вольнее, стыки мягче, цвет разбит на две краски, свет теплее, тень холоднее.',
    tipSpStop: 'Художник пишет стадиями: подмалёвок прокрывает фон длинными широкими ходами, потом массы света и тени фона, потом главного (кистью мельче), потом закраска областей (если мазков хватает). Можно остановиться после стадии; мазки делятся так же, поэтому картина, остановленная после стадии, совпадает с этой стадией в ленте полной картины.',
    spStyle: 'Стиль', tipSpStyle: 'Стиль — это заполненный рецепт картины: какие стадии есть и как пишется каждая. «Собранный» ближе к реализму, «свободный» к импрессионизму, «резкий» к экспрессии. Пример на карточке написан этим художником в 300 мазков.',
    spDetail: 'Как далеко писать', spExpert: 'Эксперт ▸', spExpertH: 'Рецепт по стадиям', spExpClose: 'свернуть',
    opOn: 'Опыты (поиски)', tipOp: 'Модули поисков: идеи, которые пробуются параллельно с основным планом. Выключено — художник тот же, что без них, до пикселя. Модуль и его ползунки действуют на следующее письмо; что модуль узнал, видно под ползунками.',
    tipSpExpert: 'Рецепт выбранного стиля по стадиям. Каждый ползунок стоит там, где его поставил стиль; двигайте только нужные, сдвинутый подсвечен. «Сохранить рецепт» пишет файл со стилем и вашими ползунками; «Загрузить рецепт» возвращает его, и тот же сид даёт ту же картину.',
    spResetK: 'Вернуть стиль', spSaveR: 'Сохранить рецепт', spLoadR: 'Загрузить рецепт', spOwn: 'свой рецепт', sp_badrecipe: 'Этот файл — не рецепт версии 2.',
    sp_recipe: (n, k) => `Рецепт: ${n}` + (k ? ` · сдвинуто ручек: ${k}` : ''), spDl: 'скачать', spFinal: 'итог',
    spStagesGot: 'Скачать холст после стадии:', sp_frame_out: (n) => `Внимание: ${n} мазков вышли за свою рамку; при нескольких малярах там могла потеряться краска.`,
    sp_done: (i, s) => `Готово: ${i['мазков']} мазков (просили ${i['бюджет']}) за ${s} с · ${i.W} × ${i.H}`,
    tipSp: 'Эксперимент, по умолчанию выключен. Если включить, картинка разбирается прямо в браузере: четыре небольшие нейросети (около 80 МБ, качаются один раз и остаются в браузере) находят, что где изображено, что ближе и что дальше, где свет и где главное. Карты можно посмотреть слоями поверх картинки и самому показать главное. «Писать» тогда пишет новым письмом: стадиями, как живописец (подмалёвок фона, массы фона, массы главного), в выбранном стиле; экспертная панель справа двигает рецепт по стадиям. Картинка не покидает ваше устройство.',
    sp_pixel: 'Выключено: при крупной клетке и мазке «по клеткам» картина пишется пиксельно, умный художник там не работает. Сдвиньте «Мазок» вправо или сделайте сетку мельче.',
    sp_python: 'Анализ: запускаюсь…', sp_open: 'Анализ: читаю картинку…', sp_weights: (mb) => `Анализ: загружаю сети (${mb} МБ, один раз)…`,
    sp_net: (n) => `Анализ: сеть «${n}»…`, sp_faces: 'Анализ: лица…', sp_map: 'Анализ: собираю карту областей…', sp_main: 'Переношу главное…',
    sp_fail: 'Анализ не получился, обычное письмо работает как прежде', sp_paused: 'Анализ остановлен на время письма и запустится снова после него.',
    sp_info: (i, s, mb) => `${i['областей']} областей · уверенно ${Math.round(100 * i['уверенно'])} % · «не знаю» ${Math.round(100 * i['не_знаю'])} % · ${s} с` + (mb ? ` · загружено ${mb} МБ` : ''),
    sp_mainHint: 'Щёлкните по картинке, чтобы показать главное.', sp_auto: 'Вернуть автомат',
    sp_read: (o) => `${o['материал']}${o['материал'] === 'не знаю' ? (o['догадка'] ? ` (сети называли: ${o['догадка']})` : '') : ` · ${o['ступень']} ${o['уверенность'].toFixed(2)}`} · ${o['род']} · план ${o['план'].toFixed(2)} · резкость ${o['резкость'].toFixed(2)} · главное ${o['главное'].toFixed(2)}`,
    spL_off: 'Картинка', 'spL_области': 'Области', 'spL_крупные': 'Массы', 'spL_план': 'План', 'spL_массы': 'Свет и тень', 'spL_главное': 'Главное', 'spL_уверенность': 'Уверенность', 'spL_направления': 'Направления', 'spL_нейтрально': 'Поверхность',
    'spT_области': 'Материал каждой области; серое — «не знаю».', 'spT_крупные': 'Крупные массы по виду.', 'spT_план': 'Светлее — ближе.', 'spT_массы': 'Свет и тень в несколько ступеней, «в прищур».',
    'spT_главное': 'Светлое — важное; кружки — центры интереса, первый ведёт.', 'spT_уверенность': 'Зелёное — уверенно, жёлтое — предположительно, серое — «не знаю».', 'spT_направления': 'Голубое — по форме (из глубины), жёлтое — вдоль рисунка самой картинки.',
    'spT_нейтрально': 'Какая поверхность, измерено по картинке без имени материала:',
  },
};
let lang = 'en';
try { const q = new URLSearchParams(location.search).get('lang'); lang = (q || localStorage.getItem('pixoil-lang') || 'en') === 'ru' ? 'ru' : 'en'; } catch (e) {}
const L = (k, ...a) => { const v = TXT[lang][k]; return typeof v === 'function' ? v(...a) : v; };
let lastStatus = null;   // [ключ, аргументы, доля] — чтобы перевести статус при смене языка
function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll('[data-t]').forEach(e => { e.textContent = L(e.dataset.t); });
  document.querySelectorAll('[data-t-html]').forEach(e => { e.innerHTML = L(e.dataset.tHtml); });
  document.querySelectorAll('[data-t-tip]').forEach(e => { e.dataset.tip = L(e.dataset.tTip); e.setAttribute('aria-label', L(e.dataset.tTip)); });
  document.querySelectorAll('[data-t-title]').forEach(e => { e.title = L(e.dataset.tTitle); });
  document.querySelectorAll('.lang button').forEach(b => b.classList.toggle('on', b.dataset.lang === lang));
  showN(); showSide(st.sideReal); showK(st.kReal); showW(); showP(); setPainting(st.busy);
  if (lastStatus) say(...lastStatus);
  spLang();
}
document.querySelectorAll('.lang button').forEach(b => b.addEventListener('click', () => {
  lang = b.dataset.lang; try { localStorage.setItem('pixoil-lang', lang); } catch (e) {}
  applyLang();
}));
function showN() {
  const o = $('nOut');
  if (st.N === 'авто') o.textContent = st.image ? L('auto') : '—';
  else o.textContent = L('cellsVal', st.N, st.N === st.Nsug);
}

function newSeed() { return 1 + Math.floor(Math.random() * 1e6); }

// ---------- статус ----------
function say(key, args, frac, err) {
  lastStatus = [key, args, frac, err];
  const s = $('status');
  s.innerHTML = '';
  if (frac != null) {
    const bar = document.createElement('span'); bar.className = 'bar';
    const i = document.createElement('i'); i.style.width = Math.round(100 * Math.min(1, frac)) + '%';
    bar.appendChild(i); s.appendChild(bar);
  }
  const t = document.createElement('span');
  t.textContent = L(key, ...(args || [])) + (err ? ': ' + err : '');
  if (err || key === 's_open') t.className = 'err';
  s.appendChild(t);
}

// ---------- воркер ----------
function makeWorker() {
  const w = new Worker('worker.js?v=' + V, { type: 'module' });
  st.worker = w; st.ready = false; st.sentImageTo = null;
  w.onmessage = (e) => onMsg(w, e.data);
  w.onerror = (e) => { if (w === st.worker) say('s_err', [], null, String(e.message || e)); };
}

function onMsg(w, m) {
  if (w !== st.worker) return;
  if (m.job != null && m.job !== st.job) return;
  switch (m.type) {
    case 'stage':
      if (st.image || m.stage === 'pyodide' || m.stage === 'packages') say('s_' + m.stage);
      break;
    case 'ready':
      st.ready = true;
      if (!st.image) say('s_ready');
      break;
    case 'layout': {
      const i = m.info;
      st.N = i.N; st.Nsug = i['N_совет']; nIn.value = i.N; showN();
      const кл = i['кл'] || Math.max(8, Math.round((sideVal() || 1280) / Math.max(i.W, i.H)));
      st.mode = i['режим']; spSync(); st.sideReal = i['сторона']; st.kReal = i['красок']; showSide(st.sideReal); showK(st.kReal);
      view.width = i.W * кл; view.height = i.H * кл;      // холст письма; кадры и схема рисуются в него с масштабом
      st.schemePng = m.png;
      setImg($('scheme'), m.png);
      // готовая картина остаётся в поле до «Писать», новая сетка — в миниатюре (или в поле, если сейчас сравнивают)
      if (st.busy || !hasPainting() || !document.body.classList.contains('final-on')) { if (document.body.classList.contains('sp-paint') && st.image) showPng(st.image); else showPng(m.png, true); }      // шаг 4: умному художнику сетка ни к чему — в середине сама картинка
      say(st.busy ? 's_grid' : (hasPainting() ? 's_stale' : 's_laid'), [{ W: i.W, H: i.H, k: i['красок'], n: i['листьев'] || 0 }], st.busy ? 0 : null);
      break;
    }
    case 'frame':
      st.total = m.total; st.lastN = m.n;
      showPng(m.png);
      say('s_frame', [m.n, secs()], m.n / Math.max(m.total, m.n * 1.1));
      break;
    case 'tile':                 // несколько маляров: кадр полосы холста от одного из них
      showTile(m);
    // fallthrough
    case 'prog':
      st.total = m.total; st.lastN = m.n;
      say('s_frame', [m.n, secs()], m.n / Math.max(m.total, m.n * 1.1));
      break;
    case 'stagepng':             // умный художник: снимок холста на границе стадии
      st.stages.push({ name: m.name, index: m.index, png: m.png, flat: m.flat }); window.__pixoilStages = st.stages;
      showPng(m.flat); spStages(true);
      say('sp_stage', [m.name, st.lastN || 0, secs()], null);
      break;
    case 'note': console.warn(m.message); break;
    case 'done': {
      st.busy = false; setPainting(false);
      showPng(m.png);
      st.lastPng = m.png; st.lastFlat = m.flat;
      showFinal(m.png);
      $('save').disabled = $('saveFlat').disabled = false;
      const i = m.info; window.__pixoilInfo = i;
      if (i['режим'] === 'умный') say('sp_done', [i, secs()]); else
      say('s_done', [i['мазков'], secs(), { W: i.W, H: i.H }]);
      st.painted = st.worker; setExport(i['экспорт'] !== false); spAfterPaint();
      opAfter(i);
      if (i['режим'] === 'умный') { spStages(); if (i['вышло_за_рамку'] > 0) spNote('sp_frame_out', [i['вышло_за_рамку']], null, ''); }      // замечание приёмки шага 3а: о выходе за рамку страница говорит
      if (st.pending) { st.pending = false; markStale(); run(false); }   // ползунки двигали во время письма — только сетка
      break;
    }
    case 'blend':                // смесь света для «Скачать PNG»
      download(m.png, '_light' + Math.round(m.k * 100));
      break;
    case 'xprog':
      say('s_xprog', [st.xk, secs()], m.frac);
      break;
    case 'xdone': {
      st.busy = false; setPainting(false);
      st.lastPng = m.png; st.lastFlat = m.flat; showFinal(m.png);
      $('save').disabled = $('saveFlat').disabled = false;
      say('s_xdone', [m.info, secs()]);
      setExport(true);
      break;
    }
    case 'error':
      st.busy = false; setPainting(false);
      say('s_err', [], null, String(m.message).slice(0, 400));
      console.error(m);
      break;
  }
}

function setPainting(on) {
  $('paint').textContent = L(on ? 'stop' : 'paint');
  $('paint').classList.toggle('stop', on);
  $('paint').disabled = !st.image;
}
function setExport(on) { document.querySelectorAll('.xp').forEach(b => { b.disabled = !on || st.painted !== st.worker; }); }
function stop() {
  makeWorker(); st.busy = false; st.job++; setPainting(false);
  say('s_stopped');
}

function secs() { return Math.round((performance.now() - st.t0) / 1000); }
function escapeHtml(s) { return String(s).replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c])); }

let showing = 0;
async function showPng(buf, pixel) {
  const my = ++showing;
  const bmp = await createImageBitmap(new Blob([buf], { type: 'image/png' }));
  if (my !== showing) { bmp.close(); return; }
  if (view.width < 8) { view.width = bmp.width; view.height = bmp.height; }
  ctx.imageSmoothingEnabled = !pixel; ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(bmp, 0, 0, view.width, view.height);
  bmp.close();
}
async function showTile(m) {
  const my = showing;
  const bmp = await createImageBitmap(new ImageData(new Uint8ClampedArray(m.rgba), m.tw, m.th));
  if (my !== showing || !st.busy) { bmp.close(); return; }
  ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(bmp, m.at[0], m.at[1], m.at[2] - m.at[0], m.at[3] - m.at[1]);
  bmp.close();
}
// готовая картинка — настоящий <img>: правой кнопкой «открыть в новой вкладке» / «сохранить как» в полном размере
// готовая картина: под ней та же без света (st.lastFlat), ползунок «Свет» в углу поля — прозрачность картины со светом.
// Смесь в sRGB, как у прозрачности браузера; скачивается та же смесь (её считает воркер, `конвейер.смесь_света`).
function showFinal(buf, flatBuf) {      // flatBuf — та же картина без света (стадия из ленты); иначе — последняя картина
  const img = $('final'), flat = $('finalFlat');
  if (buf) {
    if (img.src) URL.revokeObjectURL(img.src);
    img.src = URL.createObjectURL(new Blob([buf], { type: 'image/png' }));
    if (flat.src) URL.revokeObjectURL(flat.src);
    const f = flatBuf || st.lastFlat; if (f) flat.src = URL.createObjectURL(new Blob([f], { type: 'image/png' })); else flat.removeAttribute('src');
  }
  img.hidden = false; document.body.classList.add('final-on'); lightSync();
}
const lightIn = $('light');
function lightSync() {
  const k = $('finalFlat').getAttribute('src') ? st.light : 1;
  $('final').style.opacity = k < 1 ? String(k) : ''; lightIn.value = st.light; $('lightOut').textContent = Math.round(st.light * 100) + ' %';
}
lightIn.addEventListener('input', () => { st.light = +lightIn.value; lightSync(); });
lightIn.addEventListener('change', () => { try { localStorage.setItem('pixoilLight', String(st.light)); } catch (e) { /* без хранилища — до перезагрузки */ } });
$('lightSw').addEventListener('click', (e) => e.stopPropagation());
lightIn.value = st.light; $('lightOut').textContent = Math.round(st.light * 100) + ' %';      // выбор прошлого раза
function hideFinal() { document.body.classList.remove('final-on'); }
function setImg(img, buf) {
  if (img.src) URL.revokeObjectURL(img.src);
  img.src = URL.createObjectURL(new Blob([buf], { type: 'image/png' }));
}

// ---------- запуск письма ----------
// paint=false — только раскладка (сетка для предпросмотра), paint=true — раскладка (если нужна) и письмо
function run(paint) {
  if (!st.image) return;
  const smart = paint && spSmart();         // галочка включена и карта готова — пишет новое письмо
  if (paint && sp.on && !smart && sp.state === 'loading') { spNote('sp_wait'); return; }      // анализ ещё идёт: письмо только по кнопке, когда карта готова
  if (st.busy) makeWorker();                // письмо нельзя прервать изнутри — новый воркер (Python из кэша)
  st.busy = !!paint; st.job++; st.t0 = performance.now();
  setPainting(st.busy);
  if (paint) { st.paintedImage = st.imageId; $('save').disabled = $('saveFlat').disabled = true; $('seedOut').textContent = st.seed; }
  if (paint || !hasPainting()) { hideFinal(); setExport(false); }   // одна сетка — готовую картину не трогаем
  if (paint) { markStale(false); spBeforePaint(); }
  const msg = { cmd: 'run', paint: !!paint, job: st.job, imageId: st.imageId, N: st.N, G: +gIn.value, t: +tIn.value, p: +pIn.value, big: bigIn.checked, d: +dIn.value, seed: st.seed, side: sideVal(), paints: +kIn.value, every: 10,
    cores: navigator.hardwareConcurrency || 2, mem: navigator.deviceMemory || 0, mobile: MOBILE, workers: +$('w').value };
  if (st.sentImageTo !== st.worker) { msg.image = st.image.slice(0); st.sentImageTo = st.worker; }
  if (paint) { st.stages = []; window.__pixoilStages = st.stages; st.lastN = 0; document.body.classList.toggle('sp-painted', !!smart); }
  if (smart) {                              // карта областей уходит воркеру письма (один раз на карту и воркер)
    msg.smart = { budget: spBudget(), mapId: sp.mapId, passport: spPassport(), stop: $('spStop').value || null };
    const opyt = opPayload(); if (opyt) msg.smart.opyt = opyt;      // поиски: только когда «Опыты» включены — иначе сообщение то же, что без них
    if (sp.sentMapTo !== st.worker || sp.sentMapId !== sp.mapId) { msg.smart.map = { npz: sp.map.npz.slice(0), json: sp.map.json.slice(0) }; sp.sentMapTo = st.worker; sp.sentMapId = sp.mapId; }
  }
  st.worker.postMessage(msg);
  if (!st.ready) say('s_wait');
}

// ---------- вход картинки ----------
async function takeFile(file) {
  if (!file || !/^image\//.test(file.type || 'image/')) return;
  let bmp;
  try { bmp = await createImageBitmap(file); } catch (e) { say('s_open'); return; }
  const MAX = 2048, k = Math.min(1, MAX / Math.max(bmp.width, bmp.height));
  const c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(bmp.width * k)); c.height = Math.max(1, Math.round(bmp.height * k));
  c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height); bmp.close();
  const blob = await new Promise(r => c.toBlob(r, 'image/png'));
  st.image = await blob.arrayBuffer();
  st.imageId++; st.N = 'авто'; st.seed = newSeed();
  st.sentImageTo = null;                    // новая картинка — воркеру надо отправить её байты, иначе он пишет старую
  st.name = (file.name || 'pixoil').replace(/\.[^.]+$/, '') || 'pixoil';
  st.file = file;                           // исходный файл: его прочтёт анализатор «умного художника», если галочка включена
  showN();
  setImg($('src'), st.image); $('scheme').removeAttribute('src');
  document.body.classList.add('has-image'); $('reset').hidden = false;
  view.width = 1; view.height = 1;
  st.lastPng = st.lastFlat = null; $('save').disabled = $('saveFlat').disabled = true;
  st.pending = false; markStale(false);
  st.mode = null; spSync();
  run(false);
  spNewImage();
}

$('file').addEventListener('change', (e) => takeFile(e.target.files[0]));
$('sample').addEventListener('click', async () => {
  const r = await fetch('sample.png'); const b = await r.blob();
  takeFile(new File([b], 'pixoil-sample.png', { type: 'image/png' }));
});
const drop = $('drop');
['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', (e) => takeFile(e.dataTransfer.files[0]));
window.addEventListener('paste', (e) => {
  const it = [...(e.clipboardData?.items || [])].find(i => i.type.startsWith('image/'));
  if (it) { e.preventDefault(); takeFile(it.getAsFile()); }
  else if (e.target === catcher) e.preventDefault();
  hideCatcher();
});
// правая кнопка по полю — в меню браузера есть «Вставить»: меню «Вставить» браузер показывает только над
// редактируемым полем, поэтому на нажатие правой кнопки подкладываем под курсор невидимый contenteditable;
// меню строится уже над ним (Chrome и Firefox), а вставка приходит обычным событием paste выше.
// Над готовой картинкой (<img>) тоже подкладываем: Chrome показывает и пункты картинки («открыть / сохранить»), и «Вставить».
const catcher = document.createElement('div');
catcher.contentEditable = 'true'; catcher.className = 'paste-catcher'; catcher.setAttribute('aria-hidden', 'true');
document.body.appendChild(catcher);
function hideCatcher() { catcher.style.display = 'none'; catcher.textContent = ''; }
hideCatcher();
drop.addEventListener('mousedown', (e) => {
  if (e.button !== 2 || e.target.closest('a, button, label, input')) return;
  catcher.style.left = (e.clientX - 12) + 'px'; catcher.style.top = (e.clientY - 12) + 'px';
  catcher.style.display = 'block'; catcher.focus({ preventScroll: true });
});
catcher.addEventListener('input', () => { catcher.textContent = ''; });
catcher.addEventListener('drop', (e) => { e.preventDefault(); hideCatcher(); takeFile(e.dataTransfer.files[0]); });
document.addEventListener('mousedown', (e) => { if (e.target !== catcher) hideCatcher(); }, true);   // любой другой клик убирает поле
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hideCatcher(); });
// клик по пустому холсту — выбрать файл
drop.addEventListener('click', (e) => { if (!st.image && e.target === drop) $('file').click(); });

// ---------- ручки ----------
// Письмо начинается только по «Писать» (и «Другой сид»). Ползунок сетки сразу перестраивает сетку: до письма — в поле,
// после письма — в миниатюре «пиксельная сетка», а готовая картина остаётся в поле с пометкой «устарела» до «Писать».
// Во время письма ползунки письмо не трогают: новая сетка покажется, когда оно закончится.
function hasPainting() { return !st.busy && !!st.lastPng && st.paintedImage === st.imageId; }
function markStale(on = true) {
  st.stale = on && hasPainting();
  $('paint').classList.toggle('again', !!st.stale);
  document.body.classList.toggle('stale', !!st.stale);
}
function again() {
  if (!st.image) return;
  if (st.busy) { st.pending = true; return; }
  markStale(); run(false);
}
tIn.addEventListener('input', () => { $('tOut').textContent = (+tIn.value).toFixed(2); });
tIn.addEventListener('change', () => spSync());
tIn.addEventListener('change', () => {          // «Мазок» сетку не меняет — только напомнить про «Писать»
  if (st.busy) st.pending = true;
  else if (hasPainting()) { markStale(); say('s_stale'); }
});
const showP = () => { $('pOut').textContent = (+pIn.value).toFixed(2) + (Math.abs(+pIn.value - 0.6) < 0.03 ? ' · ' + L('smooth') : ''); };      // «гладко» — 0,6 (конвейер.К_ГЛАДКО)
pIn.addEventListener('input', showP);
bigIn.addEventListener('change', () => {       // «Крупный мазок» сетку не меняет
  if (st.busy) st.pending = true;
  else if (hasPainting()) { markStale(); say('s_stale'); }
});
pIn.addEventListener('change', () => {          // «Краска» сетку тоже не меняет
  if (st.busy) st.pending = true;
  else if (hasPainting()) { markStale(); say('s_stale'); }
});
dIn.addEventListener('input', () => { $('dOut').textContent = (+dIn.value).toFixed(2); });
dIn.addEventListener('change', () => {          // «Детализация» сетку не меняет
  if (st.busy) st.pending = true;
  else if (hasPainting()) { markStale(); say('s_stale'); }
});
// щелчок по миниатюре «пиксельная сетка» при готовой картине — показать в поле сетку / вернуть картину
$('scheme').addEventListener('click', () => {
  if (!hasPainting() || !st.schemePng) return;
  if (document.body.classList.contains('final-on')) { hideFinal(); showPng(st.schemePng, true); }
  else showFinal();
});
$('final').addEventListener('click', () => { if (st.stale && st.schemePng) { hideFinal(); showPng(st.schemePng, true); } });
view.addEventListener('click', () => { if (hasPainting()) showFinal(); });
nIn.addEventListener('input', () => { $('nOut').textContent = L('cellsVal', +nIn.value, +nIn.value === st.Nsug); });
nIn.addEventListener('change', () => { st.N = +nIn.value; again(); });
gIn.addEventListener('input', () => { $('gOut').textContent = (+gIn.value).toFixed(2); });
gIn.addEventListener('change', () => { if ((+gIn.value > 0) !== st.smartOn) { st.smartOn = +gIn.value > 0; st.N = 'авто'; } again(); });
sideIn.addEventListener('input', () => showSide());
sideIn.addEventListener('change', again);
kIn.addEventListener('input', () => showK());
kIn.addEventListener('change', again);
$('w').addEventListener('input', () => showW());
$('dice').addEventListener('click', () => { st.seed = newSeed(); run(true); });
$('paint').addEventListener('click', () => { if (st.busy) { stop(); st.paintedImage = null; } else run(true); });
function download(buf, suffix) {
  if (!buf) return;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([buf], { type: 'image/png' }));
  a.download = `${st.name}_pixoil_N${st.N}${+gIn.value > 0 ? '_g' + (+gIn.value).toFixed(2) : ''}_t${(+tIn.value).toFixed(2)}_p${(+pIn.value).toFixed(2)}${bigIn.checked ? '' : 's'}${+dIn.value > 0 ? '_d' + (+dIn.value).toFixed(2) : ''}_${st.seed}${suffix}.png`;
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
// скачать как показано: свет 100 % — картина со светом, 0 — без света, между ними — смесь из воркера
$('save').addEventListener('click', () => {
  const k = st.lastFlat ? st.light : 1;
  if (k >= 1) download(st.lastPng, ''); else if (k <= 0) download(st.lastFlat, '_flat');
  else st.worker.postMessage({ cmd: 'blend', job: st.job, k, lit: st.lastPng.slice(0), flat: st.lastFlat.slice(0) });
});
// «без света» — не скачивать, а открыть в новой вкладке в полном размере.
// blob: URL своего же сайта открывается в Chrome и Firefox (data: URL верхним окном заблокирован);
// window.open вызываем прямо в обработчике клика, без noopener — иначе Chrome не отдаёт blob новой вкладке.
// URL живёт, пока не сменится картинка, чтобы вкладку можно было обновить.
let flatUrl = null, flatBuf = null;
function openPng(buf) {
  if (!buf) return;
  if (flatBuf !== buf) {
    if (flatUrl) URL.revokeObjectURL(flatUrl);
    flatUrl = URL.createObjectURL(new Blob([buf], { type: 'image/png' })); flatBuf = buf;
  }
  if (!window.open(flatUrl, '_blank')) download(buf, '_flat');   // всплывающие окна запрещены — хотя бы скачать
}
$('saveFlat').addEventListener('click', () => openPng(st.lastFlat));
document.querySelectorAll('.xp').forEach(b => b.addEventListener('click', () => {
  if (st.busy || st.painted !== st.worker) return;
  st.xk = +b.dataset.k; st.busy = true; st.job++; st.t0 = performance.now();
  setPainting(true); setExport(false);
  $('save').disabled = $('saveFlat').disabled = true;
  say('s_xprog', [st.xk, 0], 0);
  st.worker.postMessage({ cmd: 'export', job: st.job, k: st.xk });
}));

// ---------- сброс: без перезагрузки страницы ----------
$('reset').addEventListener('click', () => {
  if (st.busy) makeWorker();                // идёт письмо — останавливаем (Python поднимется из кэша)
  st.busy = false; st.job++; st.image = null; st.imageId++; st.N = 'авто'; st.Nsug = null; st.seed = newSeed();
  st.lastPng = st.lastFlat = null; st.painted = null; st.pending = false; st.schemePng = null; st.file = null; st.mode = null; markStale(false); spReset();
  tIn.value = 0.75; $('tOut').textContent = '0.75';
  pIn.value = 0.6; showP(); bigIn.checked = true;
  dIn.value = 0; $('dOut').textContent = '0.00';
  gIn.value = 0.3; $('gOut').textContent = '0.30'; st.smartOn = true;
  sideIn.value = 480; showSide(); kIn.value = 0; showK(); $('w').value = 0; showW(); $('seedOut').textContent = '—';
  hideFinal(); setExport(false); setPainting(false);
  ['src', 'scheme', 'final'].forEach(id => { const i = $(id); if (i.src) URL.revokeObjectURL(i.src); i.removeAttribute('src'); });
  $('save').disabled = $('saveFlat').disabled = true;
  $('file').value = '';
  view.width = 1; view.height = 1;
  document.body.classList.remove('has-image'); $('reset').hidden = true;
  showN(); lastStatus = null;
  say(st.ready ? 's_ready' : 's_pyodide');
});

// ---------- «Умный художник (эксперимент)», шаг 2: анализ картинки и просмотр карт ----------
// Галочка по умолчанию выключена: без неё не создаётся поток анализа и не запрашивается ни один файл сетей.
// Письмо на этом шаге прежнее и с галочкой; карта нужна письму следующих шагов и видна здесь слоями.
const SP_COL = { 'не знаю': '#969696', 'лицо': '#ff9682', 'кожа': '#ffc8a0', 'волосы': '#965a1e', 'одежда': '#3c78dc', 'вещь при человеке': '#f0e63c', 'человек': '#ff3c3c', 'небо': '#78b4ff', 'вода': '#285ac8',
  'дерево': '#1e8228', 'ствол': '#78461e', 'трава': '#8cd250', 'цветы': '#ff5ac8', 'земля': '#a07846', 'дорога': '#7d7d87', 'скала': '#785f5f', 'постройка': '#e6aa5a', 'стена': '#ebdcb9', 'пол': '#bea082', 'животное': '#ffa000',
  'фон': '#828282', 'фигура': '#ff5a5a', 'предмет': '#ffbe28', 'зелень': '#3ca03c',
  'гладкое': '#96c8ff', 'плавный спад': '#be96ff', 'полосатое': '#ffc850', 'зернистое': '#96d282', 'пёстрое': '#ff78a0' };
const SP_EN = { 'подмалёвок': 'underpainting', 'массы': 'masses', 'массы_фона': 'background masses', 'массы_главного': 'main subject', 'грунт': 'ground', 'собранный': 'Tight', 'свободный': 'Loose', 'резкий': 'Bold', 'закраска': 'filling in', 'не знаю': 'unknown', 'лицо': 'face', 'кожа': 'skin', 'волосы': 'hair', 'одежда': 'clothes', 'вещь при человеке': 'accessory', 'человек': 'person', 'небо': 'sky', 'вода': 'water', 'дерево': 'tree', 'ствол': 'trunk',
  'трава': 'grass', 'цветы': 'flowers', 'земля': 'ground', 'дорога': 'road', 'скала': 'rock', 'постройка': 'building', 'стена': 'wall', 'пол': 'floor', 'животное': 'animal', 'фон': 'background', 'фигура': 'figure', 'предмет': 'object',
  'зелень': 'greenery', 'гладкое': 'smooth', 'плавный спад': 'gradient', 'полосатое': 'streaky', 'зернистое': 'grainy', 'пёстрое': 'mottled', 'уверенно': 'sure', 'предположительно': 'likely',
  'свет': 'light', 'вертикаль': 'vertical', 'указано': 'picked', 'выступ на месте': 'small object', 'рукотворная масса': 'building mass', 'ближняя масса': 'near mass', 'запасной': 'fallback' };
const SP_RU = { 'массы_фона': 'массы фона', 'массы_главного': 'массы главного', 'собранный': 'Собранный', 'свободный': 'Свободный', 'резкий': 'Резкий' };
const spName = (k) => (lang === 'ru' ? (SP_RU[k] || k) : (SP_EN[k] || k));
const SP_LAYERS = ['области', 'крупные', 'план', 'массы', 'главное', 'уверенность', 'направления', 'нейтрально'];
const sp = { on: false, worker: null, job: 0, state: 'off', forImage: -1, info: null, layers: {}, ids: null, map: null, mapId: 0, mapN: 0, sentMapTo: null, sentMapId: 0, auto: null, layer: 'off', note: null, t0: 0 };
const spBox = $('sp');

function spPixel() { return !!st.mode && st.mode !== 'масло' && +tIn.value < 0.3; }     // пиксельное письмо: крупная клетка и мазок «по клеткам»
function spNote(key, args, frac, err) {
  sp.note = key ? [key, args, frac, err] : null;
  const p = $('spNote'); p.hidden = !key; p.classList.toggle('err', !!err); p.innerHTML = '';
  if (!key) return;
  if (frac != null) { const bar = document.createElement('span'); bar.className = 'bar'; const i = document.createElement('i'); i.style.width = Math.round(100 * Math.min(1, frac)) + '%'; bar.appendChild(i); p.appendChild(bar); }
  p.appendChild(document.createTextNode(L(key, ...(args || [])) + (err ? ': ' + err : '')));
}
// доступность галочки: при пиксельном письме она гаснет и объясняет почему
function spSync() {
  const px = spPixel();
  spBox.disabled = px;
  if (px) { if (sp.on) { spBox.checked = false; spOff(); } spNote('sp_pixel'); }
  else if (sp.note && sp.note[0] === 'sp_pixel') spNote(null);
  spControls();
}
function spKill() { if (sp.worker) { sp.worker.terminate(); sp.worker = null; } }
function spOff() {
  sp.on = false; spKill(); sp.job++; sp.state = 'off'; sp.info = null; sp.layers = {}; sp.ids = null; sp.map = null; sp.auto = null; sp.forImage = -1;
  spShow('off'); $('spMap').hidden = true; if (!spPixel()) spNote(null);
  window.__pixoilMap = null; spControls();
}
function spWorker() {
  if (sp.worker) return sp.worker;
  const w = new Worker('analyzer.js?v=' + V, { type: 'module' });
  w.onmessage = (e) => { if (w === sp.worker) spMsg(e.data); };
  w.onerror = (e) => { if (w === sp.worker) spFail(String(e.message || e)); };
  sp.worker = w; return w;
}
function spFail(text) { spKill(); sp.state = 'error'; spNote('sp_fail', [], null, String(text).slice(0, 300)); }
// анализ текущей картинки: исходный файл (его читает PIL, как на стенде) и запасной PNG, который раскодировал браузер
async function spStart() {
  if (!sp.on || !st.image || st.busy) return;
  if (sp.forImage === st.imageId && (sp.state === 'ready' || sp.state === 'loading')) return;
  const job = ++sp.job, id = st.imageId; sp.state = 'loading'; sp.forImage = id; sp.info = null; sp.layers = {}; sp.map = null; sp.auto = null; sp.t0 = performance.now();
  spShow('off'); $('spMap').hidden = true; spNote('sp_python');
  let file = null;
  try { if (st.file && st.file.size < 60e6) file = await st.file.arrayBuffer(); } catch (e) { file = null; }
  if (job !== sp.job || id !== st.imageId) return;
  const fb = st.image.slice(0), img = file || fb.slice(0);
  spWorker().postMessage({ cmd: 'analyze', job, image: img, fallback: fb, debug: !!window.__pixoilDebug }, [img, fb]);
}
function spMsg(m) {
  if (m.job !== sp.job) return;
  if (m.type === 'astage') {
    if (m.stage === 'weights') spNote('sp_weights', [m.mb], m.frac);
    else if (m.stage === 'net') spNote('sp_net', [spName(m.net)], 0.1 + 0.6 * m.frac);
    else spNote('sp_' + m.stage, [], m.stage === 'map' ? 0.75 : m.stage === 'faces' ? 0.7 : null);
  } else if (m.type === 'amap') {
    const first = !sp.info || sp.state !== 'ready';
    sp.info = m.info; Object.assign(sp.layers, m.layers); sp.ids = { a: new Uint16Array(m.ids.buf), w: m.ids.w, h: m.ids.h }; sp.map = m.map; sp.mapId = ++sp.mapN; sp.state = 'ready';
    if (first && !m.info['указано']) sp.auto = { info: m.info, main: m.layers['главное'], map: m.map };
    window.__pixoilMap = { info: sp.info, map: sp.map, layers: sp.layers };       // для проверок: карта сайта против карты стенда
    $('spMap').hidden = st.busy; spNote(null); spPanel(); spShow(sp.layer);
  } else if (m.type === 'atime') { sp.T = m.T; sp.netBytes = m.net_bytes; window.__pixoilMapTime = { T: m.T, net_bytes: m.net_bytes }; spPanel(); }
  else if (m.type === 'araw') window.__pixoilRaw = m.raw;
  else if (m.type === 'aerror') spFail(m.message);
}
function spPanel() {
  const box = $('spLayers'); box.innerHTML = '';
  for (const k of ['off', ...SP_LAYERS]) {
    const b = document.createElement('button'); b.type = 'button'; b.textContent = L('spL_' + k); b.className = k === sp.layer ? 'on' : '';
    b.addEventListener('click', () => spShow(k)); box.appendChild(b);
  }
  const i = sp.info; if (!i) return;
  $('spInfo').textContent = L('sp_info', i, sp.T ? Math.round(sp.T.total / 1000) : Math.round((performance.now() - sp.t0) / 1000), sp.netBytes ? Math.round(sp.netBytes / 1e6) : 0);
  spLegend();
}
function spLegend() {
  const el = $('spLegend'); el.innerHTML = ''; const i = sp.info; if (!i || sp.layer === 'off') return;
  el.appendChild(document.createTextNode(L('spT_' + sp.layer)));
  const key = sp.layer === 'области' ? 'материал' : sp.layer === 'крупные' ? 'вид' : sp.layer === 'нейтрально' ? 'род' : null;
  if (key) for (const k of [...new Set(i['области'].map(o => o[key]))]) {
    const c = document.createElement('span'); c.className = 'chip'; c.style.background = SP_COL[k] || '#888'; el.appendChild(c); el.appendChild(document.createTextNode(spName(k)));
  }
  $('spMain').hidden = sp.layer !== 'главное'; $('spMainHint').textContent = L('sp_mainHint'); $('spAuto').hidden = !i['указано']; $('spAuto').textContent = L('sp_auto');
}
// новое письмо пишет, когда галочка включена, карта этой картинки готова и письмо не пиксельное
function spBudget() { const e = $('spBudget'); const v = Math.max(10, Math.round(+e.value || 300)); if (String(v) !== e.value) e.value = v; return v; }      // любое число мазков от 10; список — только подсказки
function spSmart() { return sp.on && sp.state === 'ready' && sp.forImage === st.imageId && !!sp.map && !spPixel(); }
// ползунки, которых новое письмо пока не слушает, при галочке неактивны (чтобы не обманывать); сетка и холст остаются: от них размер холста
const SP_OFF = ['t', 'p', 'big', 'd', 'g', 'k'];
function spControls() {
  const on = sp.on && !spPixel();
  document.body.classList.toggle('sp-paint', on); $('spPaint').hidden = !on; $('spExpert').hidden = !on; if (!on) $('spStages').hidden = true;
  if (on) spRecipes();
  for (const id of SP_OFF) { const e = $(id); e.disabled = on; const c = e.closest('.ctl'); if (c) c.classList.toggle('sp-off', on); }
}
function spShow(k) {
  if (k !== 'off' && st.busy) k = 'off';        // замечание приёмки шага 2: во время письма слой не открывается (он закрывал бы холст с ходом письма)
  if (k !== 'off' && !sp.layers[k]) k = 'off';
  sp.layer = k; document.body.classList.toggle('map-on', k !== 'off'); document.body.classList.toggle('map-pick', k === 'главное');
  document.querySelectorAll('#spLayers button').forEach((b, n) => b.classList.toggle('on', ['off', ...SP_LAYERS][n] === k));
  $('mapread').textContent = '';
  if (k === 'off') { spLegend(); return; }
  const img = $('mapimg'); if (img.src) URL.revokeObjectURL(img.src);
  img.onload = spMarks; img.src = URL.createObjectURL(new Blob([sp.layers[k]], { type: 'image/png' }));
  spLegend();
}
// центры интереса и пятно света — поверх слоя «главное»
function spMarks() {
  const img = $('mapimg'), c = $('mapmarks'), g = c.getContext('2d'); c.width = img.naturalWidth; c.height = img.naturalHeight; g.clearRect(0, 0, c.width, c.height);
  if (sp.layer !== 'главное' || !sp.info) return;
  const W = c.width, H = c.height, r = Math.max(10, W / 40); g.lineWidth = Math.max(2, W / 400); g.font = `bold ${Math.round(r * 0.9)}px sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
  for (const s of sp.info['свет'] || []) { g.strokeStyle = '#fff8'; g.setLineDash([6, 6]); g.beginPath(); g.arc(s.x * W, s.y * H, s.r50 * W, 0, 7); g.stroke(); g.setLineDash([]); }
  sp.info['центры'].forEach((ц, n) => {
    const x = ц.x * W, y = ц.y * H; g.strokeStyle = n ? '#ffe9a0' : '#ffe600'; g.beginPath(); g.arc(x, y, r, 0, 7); g.stroke();
    g.fillStyle = '#000a'; g.fillRect(x - r * 2.6, y + r * 1.2, r * 5.2, r * 1.2); g.fillStyle = n ? '#ffe9a0' : '#ffe600'; g.fillText((n + 1) + ' · ' + spName(ц['что']), x, y + r * 1.85);
  });
}
function spAt(e) { const b = $('mapimg').getBoundingClientRect(); return [Math.min(1, Math.max(0, (e.clientX - b.left) / b.width)), Math.min(1, Math.max(0, (e.clientY - b.top) / b.height))]; }
$('mapwrap').addEventListener('mousemove', (e) => {
  if (!sp.ids || !sp.info) return;
  const [x, y] = spAt(e), id = sp.ids.a[Math.min(sp.ids.h - 1, Math.floor(y * sp.ids.h)) * sp.ids.w + Math.min(sp.ids.w - 1, Math.floor(x * sp.ids.w))];
  const o = sp.info['области'].find(q => q.id === id); if (o) $('mapread').textContent = L('sp_read', o);
});
$('mapwrap').addEventListener('mouseleave', () => { $('mapread').textContent = ''; });
// щелчок по слою «главное» — указать главное вручную (пожелание: и автомат, и указание)
$('mapwrap').addEventListener('click', (e) => {
  if (sp.layer !== 'главное' || sp.state !== 'ready' || !sp.auto || st.busy) return;      // во время письма щелчок не принимается (замечание приёмки шага 2)
  const [x, y] = spAt(e), job = ++sp.job, msg = { cmd: 'main', job, x, y };
  if (!sp.worker) msg.restore = { npz: sp.auto.map.npz.slice(0), json: sp.auto.map.json.slice(0), png: st.image.slice(0) };     // поток был отпущен перед письмом
  spNote('sp_main'); spWorker().postMessage(msg);
});
$('spAuto').addEventListener('click', () => {
  if (!sp.auto || st.busy) return;
  sp.job++; sp.info = sp.auto.info; sp.layers['главное'] = sp.auto.main; sp.map = sp.auto.map; sp.mapId = ++sp.mapN; window.__pixoilMap = { info: sp.info, map: sp.map, layers: sp.layers };
  if (sp.worker) sp.worker.postMessage({ cmd: 'main', job: -1, x: null, y: null });
  spNote(null); spPanel(); spShow(sp.layer);
});
$('spSave').addEventListener('click', () => {
  if (!sp.map) return;
  for (const [buf, ext, type] of [[sp.map.npz, '.npz', 'application/octet-stream'], [sp.map.json, '.json', 'application/json']]) {
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([buf], { type })); a.download = st.name + '_map' + ext; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
});
spBox.addEventListener('change', () => { if (spBox.checked) { sp.on = true; spControls(); spStart(); } else spOff(); if (hasPainting()) { markStale(); say('s_stale'); } });
for (const id of ['spBudget', 'spStop']) $(id).addEventListener('change', spChanged);
function spChanged() { spChipsMark(); if (st.busy) st.pending = true; else if (hasPainting()) { markStale(); say('s_stale'); } }
// шаг 3б: снимки холста на границах стадий можно скачать («после подмалёвка», «после масс», …); последний снимок — сама картина
// шаг 4: лента стадий под холстом — миниатюра каждой стадии; щелчок показывает картину на этой стадии, «скачать» — её PNG
function spStages(going) {
  const p = $('spStages'); p.innerHTML = ''; p.hidden = !st.stages.length; if (!st.stages.length) return;
  st.stages.forEach((s, n) => {
    const f = document.createElement('figure'), im = document.createElement('img'), c = document.createElement('figcaption'), b = document.createElement('button');
    if (!s.url) s.url = URL.createObjectURL(new Blob([s.png], { type: 'image/png' }));
    im.src = s.url; im.alt = spName(s.name); im.title = spName(s.name);
    im.addEventListener('click', () => { if (st.busy) return; showFinal(s.png, s.flat); p.querySelectorAll('figure').forEach(x => x.classList.toggle('on', x === f)); });
    b.type = 'button'; b.className = 'link'; b.textContent = L('spDl'); b.dataset.stage = s.name; b.addEventListener('click', () => download(s.png, '_' + (n + 1) + '_' + s.name));
    const t = document.createElement('span'); t.textContent = (n + 1) + '. ' + spName(s.name) + (!going && n === st.stages.length - 1 ? ' · ' + L('spFinal') : '');
    c.appendChild(t); c.appendChild(b); f.appendChild(im); f.appendChild(c); if (!going && n === st.stages.length - 1) f.classList.add('on'); p.appendChild(f);
  });
}
function spNewImage() { if (sp.on) { spKill(); sp.state = 'off'; sp.forImage = -1; sp.auto = null; sp.info = null; sp.layers = {}; spShow('off'); $('spMap').hidden = true; spStart(); } }
// перед письмом поток анализа отпускается: память сетей и его Python свободны, слои и карта остаются у страницы
function spBeforePaint() { for (const s of st.stages) if (s.url) URL.revokeObjectURL(s.url); $('spStages').hidden = true; if (sp.worker) { spKill(); sp.job++; if (sp.state === 'loading') { sp.state = 'off'; sp.forImage = -1; spNote('sp_paused'); } } spShow('off'); $('spMap').hidden = true; }      // слои на время письма убраны
function spAfterPaint() { if (sp.on && sp.state !== 'ready') spStart(); if (sp.on && sp.state === 'ready') $('spMap').hidden = false; }
function spReset() { spBox.checked = false; spOff(); spBox.disabled = false; spNote(null); }
function spLang() { opLang(); if (sp.recipe) { spCards(); spKnobs(); spStops(); spChips(); } if (!$('spStages').hidden) spStages(); if (sp.note) spNote(...sp.note); if (sp.state === 'ready') spPanel(); if (sp.layer === 'главное') spMarks(); }

// ---------- шаг 4: рецепт картины — стиль карточками, ручки по стадиям, сохранить и загрузить ----------
// Стиль — файл рецепта (py/письмо/паспорта/<стиль>.json): числа стиля и положения его ручек. Таблица ручек
// (py/письмо/ручки.json) говорит, какие ручки у какой стадии и какими словами они подписаны. Ручка двигает числа стиля от
// его положения (py/письмо/рецепт.py): страница шлёт письму рецепт и положения ручек, числа считает Python.
const SP_STYLES = ['собранный', 'свободный', 'резкий'];
const SP_CHIPS = [[60, 'эскиз', 'sketch'], [300, 'этюд', 'study'], [1000, 'картина', 'painting'], [3000, 'подробно', 'detailed']];
const KNOB_EN = { 'тон_грунта': ['Ground', 'picture colour', 'warm ochre', 'cool grey'], 'светлота_грунта': ['Ground value', 'darker', 'lighter'], 'кисть': ['Brush', 'larger', 'smaller'], 'длина': ['Stroke length', 'shorter', 'longer'],
  'густота': ['Paint', 'thin', 'impasto'], 'вольно': ['Stroke', 'tight', 'loose'], 'цвет': ['Colour', 'as in the photo', 'free'], 'мазков': ['Strokes', 'fewer', 'more'], 'рвано': ['Paint', 'smooth', 'ragged'] };
const KNOB_RU = { 'тон_грунта': 'Грунт', 'светлота_грунта': 'Светлота грунта', 'кисть': 'Кисть', 'длина': 'Длина мазка', 'густота': 'Краска', 'вольно': 'Мазок', 'цвет': 'Цвет', 'мазков': 'Сколько мазков', 'рвано': 'Краска' };
const STYLE_EN = { 'собранный': 'Leans to realism: the brush follows the form, strokes are shorter and stricter, joins drier.', 'свободный': 'Leans to impressionism: wider brush, longer and freer strokes, broken colour, soft joins.', 'резкий': 'Leans to expression: brush larger than the form, thick paint, hard joins, brighter colour.' };
Object.assign(sp, { table: null, styles: {}, style: null, recipe: null, knobs: {}, loading: null });
const spUrl = (path) => path.split('/').map(encodeURIComponent).join('/') + '?v=' + V;
function spRecipes() {
  if (sp.loading) return sp.loading;
  sp.loading = (async () => {
    try {
      sp.table = await (await fetch(spUrl('py/письмо/ручки.json'))).json();
      for (const n of SP_STYLES) sp.styles[n] = await (await fetch(spUrl('py/письмо/паспорта/' + n + '.json'))).json();
      const sel = $('spManner'); sel.innerHTML = ''; for (const n of SP_STYLES) { const o = document.createElement('option'); o.value = n; o.textContent = n; sel.appendChild(o); }
      spPickStyle(SP_STYLES[0], true); spChips();
    } catch (e) { sp.loading = null; $('spExpNote').textContent = String(e).slice(0, 200); }
  })();
  return sp.loading;
}
function spPickStyle(name, quiet) {
  const r = name === 'свой' ? sp.own : sp.styles[name]; if (!r) return;
  sp.style = name; sp.recipe = r; $('spManner').value = SP_STYLES.includes(name) ? name : '';
  sp.knobs = JSON.parse(JSON.stringify(r['ручки'] || {}));
  spCards(); spKnobs(); spStops(); if (!quiet) spChanged();
}
$('spManner').addEventListener('change', () => spPickStyle($('spManner').value));
function spCards() {
  const box = $('spCards'); box.innerHTML = '';
  const all = SP_STYLES.map(n => [n, sp.styles[n]]); if (sp.own) all.push(['свой', sp.own]);
  for (const [n, r] of all) {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'card' + (n === sp.style ? ' on' : ''); b.setAttribute('role', 'radio'); b.setAttribute('aria-checked', n === sp.style); b.dataset.style = n;
    if (n !== 'свой') { const im = document.createElement('img'); im.src = spUrl('img/стиль_' + n + '.jpg'); im.alt = ''; im.onerror = () => im.remove(); b.appendChild(im); }
    const t = document.createElement('b'); t.textContent = n === 'свой' ? L('spOwn') + ': ' + (r['имя'] || '') : (lang === 'ru' ? (r['название'] || n) : (SP_EN[n] || n)); b.appendChild(t);
    const d = document.createElement('span'); d.textContent = n === 'свой' ? '' : (lang === 'ru' ? (r['описание'] || '') : (STYLE_EN[n] || '')); b.appendChild(d);
    b.addEventListener('click', () => spPickStyle(n)); box.appendChild(b);
  }
}
function spChips() {
  const box = $('spChips'); box.innerHTML = '';
  for (const [n, ru, en] of SP_CHIPS) { const b = document.createElement('button'); b.type = 'button'; b.dataset.n = n; b.textContent = (lang === 'ru' ? ru : en) + ' · ' + n;
    b.addEventListener('click', () => { $('spBudget').value = n; spChanged(); }); box.appendChild(b); }
  spChipsMark();
}
function spChipsMark() { const v = +$('spBudget').value; $('spChips').querySelectorAll('button').forEach(b => b.classList.toggle('on', +b.dataset.n === v)); }
function spStages0() { return sp.recipe ? sp.recipe['числа']['стадии'].map(s => s['имя']) : []; }
function spStops() {
  const sel = $('spStop'), was = sel.value; sel.innerHTML = '';
  const o = document.createElement('option'); o.value = ''; o.textContent = L('spS_all'); sel.appendChild(o);
  for (const n of spStages0()) { const q = document.createElement('option'); q.value = n; q.textContent = spName(n); sel.appendChild(q); }
  sel.value = [...sel.options].some(q => q.value === was) ? was : '';
}
function spStyleKnob(where, k) { const r = sp.recipe, st0 = (r['ручки_стиля'] || r['ручки'] || {})[where] || {}; return k in st0 ? st0[k] : sp.table['ручки'][k]['середина']; }
function spKnobVal(where, k) { const v = (sp.knobs[where] || {})[k]; return v === undefined ? spStyleKnob(where, k) : v; }
function spMoved() { let n = 0; for (const w in sp.knobs) for (const k in sp.knobs[w]) if (sp.knobs[w][k] !== spStyleKnob(w, k)) n++; return n; }
function spKnobs() {
  const box = $('spKnobs'); box.innerHTML = ''; if (!sp.recipe || !sp.table) return;
  const T = sp.table['ручки'];
  for (const where of ['грунт', ...spStages0()]) {
    const ks = Object.keys(T).filter(k => (T[k]['стадии'] || []).includes(where) && (T[k]['сайт'] === true || (Array.isArray(T[k]['сайт']) && T[k]['сайт'].includes(where)))); if (!ks.length) continue;      // ручка на сайте — только прошедшая лист пяти положений
    const d = document.createElement('details'); d.className = 'expstage'; d.open = where !== 'грунт';
    const sm = document.createElement('summary'); sm.textContent = spName(where); d.appendChild(sm);
    for (const k of ks) {
      const o = T[k], en = KNOB_EN[k] || [k], words = lang === 'ru' ? o['слова'] : en.slice(1), name = lang === 'ru' ? (KNOB_RU[k] || k) : en[0];
      const c = document.createElement('label'); c.className = 'ctl small'; c.dataset.knob = k; c.dataset.where = where;
      const nm = document.createElement('span'); nm.className = 'name'; nm.textContent = name;
      if (lang === 'ru' && o['подсказка']) { const tp = document.createElement('span'); tp.className = 'tip'; tp.tabIndex = 0; tp.textContent = '?'; tp.dataset.tip = o['подсказка']; nm.appendChild(document.createTextNode(' ')); nm.appendChild(tp); }
      c.appendChild(nm);
      if (o['вид'] === 'выбор') {
        const sel = document.createElement('select'); Object.keys(o['значения']).forEach((v, i) => { const q = document.createElement('option'); q.value = v; q.textContent = words[i] || v; sel.appendChild(q); });
        sel.value = spKnobVal(where, k); sel.addEventListener('change', () => { (sp.knobs[where] = sp.knobs[where] || {})[k] = sel.value; spKnobMark(c); spChanged(); }); c.appendChild(sel);
      } else {
        const row = document.createElement('span'); row.className = 'row'; const a = document.createElement('span'); a.textContent = words[0]; const out = document.createElement('output'); const z = document.createElement('span'); z.textContent = words[1];
        row.appendChild(a); row.appendChild(out); row.appendChild(z); c.appendChild(row);
        const inp = document.createElement('input'); inp.type = 'range'; inp.min = 0; inp.max = 1; inp.step = 0.05; inp.value = spKnobVal(where, k); out.textContent = (+inp.value).toFixed(2);
        inp.addEventListener('input', () => { out.textContent = (+inp.value).toFixed(2); });
        inp.addEventListener('change', () => { (sp.knobs[where] = sp.knobs[where] || {})[k] = +inp.value; spKnobMark(c); spChanged(); }); c.appendChild(inp);
      }
      spKnobMark(c); d.appendChild(c);
    }
    box.appendChild(d);
  }
  spRecipeNote();
}
function spKnobMark(c) { c.classList.toggle('moved', spKnobVal(c.dataset.where, c.dataset.knob) !== spStyleKnob(c.dataset.where, c.dataset.knob)); spRecipeNote(); }
function spRecipeNote() { if (sp.recipe) $('spRecipeName').textContent = L('sp_recipe', sp.style === 'свой' ? (sp.recipe['имя'] || L('spOwn')) : spName(sp.style), spMoved()); }
// что уходит письму: рецепт стиля и положения ручек (Python: паспорт.числа → рецепт.развернуть)
function spPassport() { return sp.recipe ? JSON.stringify({ 'рецепт': sp.recipe, 'ручки': sp.knobs }) : ($('spManner').value || 'собранный'); }
$('spExpTab').addEventListener('click', () => { document.body.classList.add('exp-open'); $('spExpBody').hidden = false; $('spExpTab').setAttribute('aria-expanded', 'true'); });
$('spExpClose').addEventListener('click', () => { document.body.classList.remove('exp-open'); $('spExpBody').hidden = true; $('spExpTab').setAttribute('aria-expanded', 'false'); });
$('spReset').addEventListener('click', () => { if (!sp.recipe) return; sp.knobs = JSON.parse(JSON.stringify(sp.recipe['ручки'] || {})); spKnobs(); spChanged(); });
// сохранить: тот же рецепт, «ручки_стиля» — где стоял стиль, «ручки» — куда их сдвинули (рецепт.с_ручками в Python — то же самое)
$('spSaveR').addEventListener('click', () => {
  if (!sp.recipe) return;
  const r = JSON.parse(JSON.stringify(sp.recipe)); r['ручки_стиля'] = r['ручки_стиля'] || r['ручки'] || {}; r['ручки'] = JSON.parse(JSON.stringify(sp.knobs)); r['основа'] = r['основа'] || sp.style;
  r['сид'] = st.seed;      // смена 27 (правка 7 приёмки шага 4): сид в файле — загруженный рецепт и завтра пишет ту же картину
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(r, null, 1)], { type: 'application/json' })); a.download = st.name + '_рецепт_' + (r['основа'] || 'свой') + '.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
});
$('spLoadR').addEventListener('change', async (e) => {
  const f = e.target.files[0]; e.target.value = ''; if (!f) return;
  try { const r = JSON.parse(await f.text()); if (r['версия'] !== 2 || !r['числа']) throw new Error('v');
    if (Number.isInteger(r['сид']) && r['сид'] > 0) { st.seed = r['сид']; $('seedOut').textContent = st.seed; }      // тот же сид — та же картина
    sp.own = r; spPickStyle('свой'); $('spExpNote').textContent = '';
  } catch (er) { $('spExpNote').textContent = L('sp_badrecipe'); }
});

applyLang();
makeWorker();

// ---------- поиски: опыты под галочкой «Опыты» (py/поиски) — модули нового письма, которые пробуются на сайте ----------
// Список и ползунки — py/поиски/список.json. Выключено — письмо получает то же сообщение, что без опытов. `var`, а не const:
// spLang() зовёт opLang() и при первой раскладке языка, раньше этой строки. Служебные опыты (проверки) скрыты; проверки
// включают их window.__opytyAll = true до галочки.
var op = { list: null, on: false, name: '', vals: {} };
async function opLoad() {
  if (op.list) return;
  try { op.list = await (await fetch(spUrl('py/поиски/список.json'))).json(); opFill(); } catch (e) { $('opOut').textContent = String(e).slice(0, 200); }
}
function opFill() {
  const sel = $('opPick'); sel.innerHTML = '';
  for (const n of Object.keys(op.list || {})) { if (op.list[n]['служебный'] && !window.__opytyAll) continue; const o = document.createElement('option'); o.value = n; o.textContent = n.replace(/_/g, ' '); sel.appendChild(o); }
  if (!op.name || !(op.list || {})[op.name]) op.name = sel.options.length ? sel.options[0].value : '';
  sel.value = op.name; opDraw();
}
function opDraw() {
  const d = op.list && op.list[op.name], box = $('opKnobs'); box.innerHTML = ''; $('opDesc').textContent = d ? (lang === 'ru' ? d.ru : d.en) : '';
  if (!d) return;
  const v = op.vals[op.name] = op.vals[op.name] || {};
  for (const k of d['ручки'] || []) {
    if (!(k['ключ'] in v)) v[k['ключ']] = JSON.parse(JSON.stringify(k['умолч']));
    if (k['вид'] === 'цвета') { box.appendChild(opColours(k, v)); continue; }
    const c = document.createElement('label'); c.className = 'ctl small';
    const nm = document.createElement('span'); nm.className = 'name'; nm.textContent = lang === 'ru' ? k.ru : k.en; const out = document.createElement('output'); out.textContent = String(v[k['ключ']]);
    nm.appendChild(document.createTextNode(' ')); nm.appendChild(out); c.appendChild(nm);
    const inp = document.createElement('input'); inp.type = 'range'; inp.min = k['от']; inp.max = k['до']; inp.step = k['шаг']; inp.value = v[k['ключ']];
    inp.addEventListener('input', () => { out.textContent = inp.value; });
    inp.addEventListener('change', () => { v[k['ключ']] = +inp.value; spChanged(); }); c.appendChild(inp); box.appendChild(c);
  }
}
// ручка-список цветов: образцы цвета, «+» и «−», «с картинки» (главные цвета другой картинки — k-средних прямо здесь, картинка
// никуда не уходит)
function opColours(k, v) {
  const key = k['ключ'], box = document.createElement('div'); box.className = 'ctl small opcolours';
  const nm = document.createElement('span'); nm.className = 'name'; nm.textContent = lang === 'ru' ? k.ru : k.en; box.appendChild(nm);
  const row = document.createElement('span'); row.className = 'row'; box.appendChild(row);
  const draw = () => {
    row.innerHTML = '';
    v[key].forEach((hex, i) => { const c = document.createElement('input'); c.type = 'color'; c.value = hex; c.addEventListener('change', () => { v[key][i] = c.value; spChanged(); }); row.appendChild(c); });
    const add = document.createElement('button'); add.type = 'button'; add.className = 'link'; add.textContent = '+';
    add.addEventListener('click', () => { if (v[key].length < 9) { v[key].push(v[key].length ? v[key][v[key].length - 1] : '#3d5a80'); draw(); spChanged(); } });
    const del = document.createElement('button'); del.type = 'button'; del.className = 'link'; del.textContent = '−';
    del.addEventListener('click', () => { v[key].pop(); draw(); spChanged(); });
    const pick = document.createElement('label'); pick.className = 'link'; pick.textContent = lang === 'ru' ? 'с картинки' : 'from a picture';
    const f = document.createElement('input'); f.type = 'file'; f.accept = 'image/*'; f.hidden = true; pick.appendChild(f);
    f.addEventListener('change', async () => { if (!f.files[0]) return; v[key] = await opMainColours(f.files[0], Math.max(3, v[key].length || 5)); draw(); spChanged(); });
    row.appendChild(add); row.appendChild(del); row.appendChild(pick);
  };
  draw(); return box;
}
async function opMainColours(file, k) {
  const im = await createImageBitmap(file), s = Math.min(1, 160 / Math.max(im.width, im.height)), w = Math.max(1, Math.round(im.width * s)), h = Math.max(1, Math.round(im.height * s));
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h; const g = cv.getContext('2d'); g.drawImage(im, 0, 0, w, h);
  const d = g.getImageData(0, 0, w, h).data, px = []; for (let i = 0; i < d.length; i += 4) px.push([d[i], d[i + 1], d[i + 2]]);
  const lum = (p) => 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]; px.sort((a, b) => lum(a) - lum(b));
  let c = Array.from({ length: k }, (_, j) => px[Math.floor((j + 0.5) / k * (px.length - 1))].slice());      // начало — квантили светлоты: без случая
  for (let it = 0; it < 12; it++) {
    const sum = c.map(() => [0, 0, 0, 0]);
    for (const p of px) { let b = 0, bd = 1e18; c.forEach((q, j) => { const e = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2; if (e < bd) { bd = e; b = j; } }); const t = sum[b]; t[0] += p[0]; t[1] += p[1]; t[2] += p[2]; t[3]++; }
    c = c.map((q, j) => sum[j][3] ? [sum[j][0] / sum[j][3], sum[j][1] / sum[j][3], sum[j][2] / sum[j][3]] : q);
  }
  return c.map(q => '#' + q.map(x => Math.round(x).toString(16).padStart(2, '0')).join(''));
}
function opLang() { if (op && op.list) opDraw(); }
function opPayload() { return (op.on && op.name && op.list) ? { 'имя': op.name, 'ручки': Object.assign({}, op.vals[op.name] || {}) } : null; }
function opAfter(i) { $('opOut').textContent = i && i['опыт'] ? JSON.stringify({ 'опыт': i['опыт'], 'узнал': i['опыт_итог'] }) : ''; }
$('opOn').addEventListener('change', () => { op.on = $('opOn').checked; $('opBody').hidden = !op.on; if (op.on) opLoad(); spChanged(); });
$('opPick').addEventListener('change', () => { op.name = $('opPick').value; opDraw(); spChanged(); });
