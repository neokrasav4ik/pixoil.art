// pixoil.art — страница: картинка → раскладка → письмо маслом, всё в Web Worker (worker.js).
const V = '33';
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
  t0: 0, total: 0,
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
    tipImpasto: 'How the paint lies. Left: ragged — the brush runs dry inside the stroke, dry and scruffy bristles, torn starts, ends and bodies, the underpainting shows through. Middle: smooth — a thin, opaque, even layer whose strokes are blended into each other, like controlled gouache. Right: impasto — thick paint, the brush is reloaded for every stroke and gives the paint away along it. With the Stroke slider at "By cells" and with big cells the left half simply stays smooth. It changes only the painting, not the grid.',
    tipBig: 'Works when the Stroke slider is at 0.30 or further right. On: the brush is wider than a cell, strokes are longer, a two-cell brush also covers uneven areas and small corrections are made only where really needed — fewer tiny patches, less fine detail (the Detail slider brings it back). Off: strokes keep the size they had before.',
    tipStyle: 'How the brush treats the grid. Left: strokes stay inside their cells and the pixel grid shows. Right: strokes get longer and looser, follow the shapes and cross cell borders. It changes only the painting, not the grid.',
    tipCells: 'How many cells fit along the long side of the picture. Fewer: big cells, a bolder and more general picture. More: small cells, more detail, slower painting. "suggested" is the value picked for this picture.',
    tipSmart: 'Merges similar neighbouring cells into bigger ones: flat areas get big strokes, details keep small brushes. Further right merges more boldly. 0 turns it off: an even grid.',
    tipCanvas: 'Size of the painting in pixels. A smaller canvas paints faster; a bigger one needs more memory. Leftmost is auto: picked from the grid.',
    tipPaints: 'How many paints are mixed on the palette. More paints: closer colours; fewer: a more poster-like picture. Leftmost is auto: picked from the picture and the grid.',
    leaves: (i) => `, merged into ${i.n} cells of different sizes`,
    dice: '🎲 Another seed', diceTitle: 'Paint again with a different hand (new random seed)', save: 'Download PNG', saveTitle: 'With relief light: the paint ridges catch the light',
    reset: '↺ Start over', resetTitle: 'Clear the picture and settings, stop painting',
    saveFlat: 'PNG without relief light', export: 'Paint the same strokes larger:',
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
    tipImpasto: 'Как лежит краска. Влево: рвано — краска кончается внутри мазка, сухая и растрёпанная кисть, рваные вход, выход и тело мазка, в просветах виден подмалёвок. Середина: гладко — тонкий кроющий ровный слой, мазки втёрты друг в друга, как контролируемая гуашь. Вправо: пастозно — густая краска, кисть набирает её на каждый мазок заново и отдаёт вдоль него. Когда «Мазок» стоит у края «По клеткам» и при крупной клетке, левая половина ползунка просто остаётся гладкой. Меняет только письмо, сетку не меняет.',
    tipBig: 'Работает, когда «Мазок» стоит на 0,30 и правее. Включено: кисть шире клетки, мазки длиннее, кисть в две клетки идёт и по неровным местам, а мелкие поправки кладутся только там, где без них нельзя — меньше мелких заплаток, меньше мелких подробностей (их возвращает «Детализация»). Выключено: мазки прежнего размера.',
    tipStyle: 'Как кисть обходится с сеткой. Влево: мазки держатся своих клеток, видна пиксельная сетка. Вправо: мазки длиннее и свободнее, идут по форме и переходят границы клеток. Меняет только письмо, сетку не меняет.',
    tipCells: 'Сколько клеток укладывается по длинной стороне картинки. Меньше: крупные клетки, картина обобщённее. Больше: мелкие клетки, больше деталей, письмо дольше. «совет» — значение, подобранное под эту картинку.',
    tipSmart: 'Сливает похожие соседние клетки в крупные: ровным местам — крупные мазки, деталям — мелкие кисти. Чем правее, тем смелее слияние. 0 — выключено, ровная сетка.',
    tipCanvas: 'Размер картины в пикселях. Чем меньше холст, тем быстрее письмо; чем больше, тем больше памяти. Крайнее левое — авто: по сетке.',
    tipPaints: 'Сколько красок смешано на палитре. Больше красок — точнее цвет, меньше — плакатнее. Крайнее левое — авто: по картинке и сетке.',
    leaves: (i) => `, собрана в ${i.n} клеток разного размера`,
    dice: '🎲 Другой сид', diceTitle: 'Написать заново другой рукой (новый случайный сид)', save: 'Скачать PNG', saveTitle: 'Со светом рельефа: валики краски ловят свет',
    reset: '↺ Сначала', resetTitle: 'Убрать картинку и настройки, остановить письмо',
    saveFlat: 'PNG без света рельефа', export: 'Переписать те же мазки крупнее:',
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
      st.mode = i['режим']; st.sideReal = i['сторона']; st.kReal = i['красок']; showSide(st.sideReal); showK(st.kReal);
      view.width = i.W * кл; view.height = i.H * кл;      // холст письма; кадры и схема рисуются в него с масштабом
      st.schemePng = m.png;
      setImg($('scheme'), m.png);
      // готовая картина остаётся в поле до «Писать», новая сетка — в миниатюре (или в поле, если сейчас сравнивают)
      if (st.busy || !hasPainting() || !document.body.classList.contains('final-on')) showPng(m.png, true);
      say(st.busy ? 's_grid' : (hasPainting() ? 's_stale' : 's_laid'), [{ W: i.W, H: i.H, k: i['красок'], n: i['листьев'] || 0 }], st.busy ? 0 : null);
      break;
    }
    case 'frame':
      st.total = m.total;
      showPng(m.png);
      say('s_frame', [m.n, secs()], m.n / Math.max(m.total, m.n * 1.1));
      break;
    case 'tile':                 // несколько маляров: кадр полосы холста от одного из них
      showTile(m);
    // fallthrough
    case 'prog':
      st.total = m.total;
      say('s_frame', [m.n, secs()], m.n / Math.max(m.total, m.n * 1.1));
      break;
    case 'done': {
      st.busy = false; setPainting(false);
      showPng(m.png);
      st.lastPng = m.png; st.lastFlat = m.flat;
      showFinal(m.png);
      $('save').disabled = $('saveFlat').disabled = false;
      const i = m.info;
      say('s_done', [i['мазков'], secs(), { W: i.W, H: i.H }]);
      st.painted = st.worker; setExport(i['экспорт'] !== false);
      if (st.pending) { st.pending = false; markStale(); run(false); }   // ползунки двигали во время письма — только сетка
      break;
    }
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
function showFinal(buf) {
  const img = $('final');
  if (buf) {
    if (img.src) URL.revokeObjectURL(img.src);
    img.src = URL.createObjectURL(new Blob([buf], { type: 'image/png' }));
  }
  img.hidden = false; document.body.classList.add('final-on');
}
function hideFinal() { document.body.classList.remove('final-on'); }
function setImg(img, buf) {
  if (img.src) URL.revokeObjectURL(img.src);
  img.src = URL.createObjectURL(new Blob([buf], { type: 'image/png' }));
}

// ---------- запуск письма ----------
// paint=false — только раскладка (сетка для предпросмотра), paint=true — раскладка (если нужна) и письмо
function run(paint) {
  if (!st.image) return;
  if (st.busy) makeWorker();                // письмо нельзя прервать изнутри — новый воркер (Python из кэша)
  st.busy = !!paint; st.job++; st.t0 = performance.now();
  setPainting(st.busy);
  if (paint) { st.paintedImage = st.imageId; $('save').disabled = $('saveFlat').disabled = true; $('seedOut').textContent = st.seed; }
  if (paint || !hasPainting()) { hideFinal(); setExport(false); }   // одна сетка — готовую картину не трогаем
  if (paint) markStale(false);
  const msg = { cmd: 'run', paint: !!paint, job: st.job, imageId: st.imageId, N: st.N, G: +gIn.value, t: +tIn.value, p: +pIn.value, big: bigIn.checked, d: +dIn.value, seed: st.seed, side: sideVal(), paints: +kIn.value, every: 10,
    cores: navigator.hardwareConcurrency || 2, mem: navigator.deviceMemory || 0, mobile: MOBILE, workers: +$('w').value };
  if (st.sentImageTo !== st.worker) { msg.image = st.image.slice(0); st.sentImageTo = st.worker; }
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
  showN();
  setImg($('src'), st.image); $('scheme').removeAttribute('src');
  document.body.classList.add('has-image'); $('reset').hidden = false;
  view.width = 1; view.height = 1;
  st.lastPng = st.lastFlat = null; $('save').disabled = $('saveFlat').disabled = true;
  st.pending = false; markStale(false);
  run(false);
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
tIn.addEventListener('change', () => {          // «Мазок» сетку не меняет — только напомнить про «Писать»
  if (st.busy) st.pending = true;
  else if (hasPainting()) { markStale(); say('s_stale'); }
});
const showP = () => { $('pOut').textContent = (+pIn.value).toFixed(2) + (Math.abs(+pIn.value - 0.5) < 0.03 ? ' · ' + L('smooth') : ''); };      // середина ползунка — «гладко»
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
$('save').addEventListener('click', () => download(st.lastPng, ''));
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
  st.lastPng = st.lastFlat = null; st.painted = null; st.pending = false; st.schemePng = null; markStale(false);
  tIn.value = 0.75; $('tOut').textContent = '0.75';
  pIn.value = 0.5; showP(); bigIn.checked = true;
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

applyLang();
makeWorker();
