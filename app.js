// pixoil.art — страница: картинка → раскладка → письмо маслом, всё в Web Worker (worker.js).
const V = '81';
const $ = (id) => document.getElementById(id);
$('ver').textContent = 'v' + V;      // версия сайта на странице: видно, свежая ли вкладка
const view = $('view'), ctx = view.getContext('2d');
const tIn = $('t'), nIn = $('n'), sideIn = $('side'), gIn = $('g'), kIn = $('k'), rvIn = $('rv'), paIn = $('pa'), dIn = $('d'), bigIn = $('big');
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


// тексты RU/EN — texts.js; «умный художник» — smart.js (получает от страницы то, что ему нужно, через подключить)
import { lang, setLang, L, spName, addLabels, SP_CHIPS } from './texts.js?v=81';
import { подключить, spGroundFit, spDecision, opPayload, opAfter, sp, spLang, spSync, spStages, spAfterPaint, spNote, spSmart, spBeforePaint, spBudget, spPassport, spNewImage, spReset, spFileTag, spCheck } from './smart.js?v=81';
подключить({ V, st, tIn, L, spName, addLabels, язык: () => lang, SP_CHIPS, say, markStale, hasPainting, showFinal, download, smartView });

// смена 55: режим «умный художник» на странице (галочка включена, письмо не пиксельное) — без следов старого письма:
// без «Размера сетки» и пиксельной сетки, до письма в поле — фото, сравнение — шторкой «фото / картина».
const smartMode = () => document.body.classList.contains('sp-paint');
// сетка нужна новому письму только как размер холста (кадр_раскладки): при галочке — всегда совет раскладки; своё число
// сетки старого письма (st.N) не трогается и вернётся, когда галочку снимут
const Neff = () => (smartMode() && st.Nsug != null ? st.Nsug : st.N);
// тексты статуса старого письма («Сетка …», «щелчок по пиксельной сетке») в режиме умного художника — свои
const SP_SAY = { s_laid: 'sp_laid', s_grid: 'sp_grid', s_stale: 'sp_stale', s_layout: 'sp_layout', s_stopped: 'sp_stopped' };

let lastStatus = null;   // [ключ, аргументы, доля] — чтобы перевести статус при смене языка
function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll('[data-t]').forEach(e => { e.textContent = L(e.dataset.t); });
  document.querySelectorAll('[data-t-html]').forEach(e => { e.innerHTML = L(e.dataset.tHtml); });
  document.querySelectorAll('[data-t-tip]').forEach(e => { e.dataset.tip = L(e.dataset.tTip); e.setAttribute('aria-label', L(e.dataset.tTip)); });
  document.querySelectorAll('[data-t-title]').forEach(e => { e.title = L(e.dataset.tTitle); });
  document.querySelectorAll('.lang button').forEach(b => b.classList.toggle('on', b.dataset.lang === lang));
  showN(); showSide(st.sideReal); showK(st.kReal); showW(); showKr(); setPainting(st.busy);
  $('cmpBtn').textContent = L(st.cmp ? 'cmpOff' : 'cmpOn');      // смена 70: кнопка шторки — на языке страницы (приёмка 62, правка 2)
  if (lastStatus) say(...lastStatus);
  spLang();
}
// смена 161 (№94): подсказка «?» на телефоне закрывается, как только тронули что-то другое (ползунок фокуса не берёт, и она висела поверх него)
document.addEventListener('pointerdown', (e) => { const a = document.activeElement; if (a && a.classList.contains('tip') && a !== e.target) a.blur(); });
document.querySelectorAll('.lang button').forEach(b => b.addEventListener('click', () => {
  setLang(b.dataset.lang);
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
  if (smartMode() && SP_SAY[key]) key = SP_SAY[key];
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
// смена 70 (ЗАДАЧИ №62): прежний поток гасится. Письмо нельзя прервать изнутри (Python занят), поэтому «Стоп», «Сначала»,
// новая картинка или «Писать» во время письма заводят новый поток; раньше старый считал дальше в фоне (≈100 % ядра на
// каждый брошенный, память вкладки росла до 15 ГБ, следующее письмо шло вдвое дольше). Вложенные маляры гаснут с ним.
function makeWorker() {
  if (st.worker) { st.worker.onmessage = st.worker.onerror = null; st.worker.terminate(); }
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
      if ((st.stopShown || st.stopQuiet) && !st.busy) break;      // смена 55: после «Стоп» новый поток грузится молча — статус «Остановлено…» остаётся
      if (m.stage === 'paint' && st.canvases && st.canvases[1]) fitView(...st.canvases[smartMode() ? 1 : 0]);
      if (st.image || m.stage === 'pyodide' || m.stage === 'packages') say('s_' + m.stage);
      break;
    case 'ready':
      st.ready = true;
      if (!st.image) say('s_ready');
      break;
    case 'layout': {
      const i = m.info;
      st.Nsug = i['N_совет']; if (!smartMode()) { st.N = i.N; nIn.value = i.N; } showN();
      st.layoutInfo = { W: i.W, H: i.H, k: i['красок'], n: i['листьев'] || 0 };
      const кл = i['кл'] || Math.max(8, Math.round((sideVal() || 1280) / Math.max(i.W, i.H)));
      st.mode = i['режим']; spSync(); showKr(); st.sideReal = i['сторона']; st.kReal = i['красок']; showSide(st.sideReal); showK(st.kReal);
      view.width = i.W * кл; view.height = i.H * кл; st.canvases = [[view.width, view.height]];      // холст письма; кадры и схема рисуются в него с масштабом
      st.schemePng = m.png;
      setImg($('scheme'), m.png);
      // готовая картина остаётся в поле до «Писать», новая сетка — в миниатюре (или в поле, если сейчас сравнивают)
      if (st.busy || !hasPainting() || !document.body.classList.contains('final-on')) { if (smartMode() && st.image) showPhoto(); else showPng(m.png, true); }      // шаг 4: умному художнику сетка ни к чему — в середине сама картинка
      say(st.busy ? 's_grid' : (hasPainting() ? 's_stale' : 's_laid'), [st.layoutInfo], st.busy ? 0 : null);
      break;
    }
    case 'frame':
      st.total = m.total; st.lastN = m.n;
      showPng(m.png, false, true);
      say('s_frame', [m.n, secs()], m.n / Math.max(m.total, m.n * 1.1));
      break;
    case 'tile':                 // несколько маляров: кадр полосы холста от одного из них
      showTile(m);
    // fallthrough
    case 'prog':
      st.total = m.total; st.lastN = m.n;
      if (thinking()) say('sp_think', [st.think, m.n, secs()], m.n / Math.max(m.total, m.n * 1.1));      // смена 115: художник ещё и обдумывает следующую стадию
      else say('s_frame', [m.n, secs()], m.n / Math.max(m.total, m.n * 1.1));
      break;
    case 'think':                // смена 115 (жалоба Den 12.12): умный художник обдумывает стадию — где он сейчас, а не немая пауза
      st.think = m; st.thinkAt = performance.now();
      say('sp_think', [m, st.lastN || 0, secs()], st.lastN ? st.lastN / Math.max(st.total || 0, st.lastN * 1.1) : null);
      break;
    case 'stagepng':             // умный художник: снимок холста на границе стадии
      st.stages.push({ name: m.name, index: m.index, png: m.png, flat: m.flat }); window.__pixoilStages = st.stages;
      showPng(m.flat); spStages(true);
      say('sp_stage', [m.name, st.lastN || 0, secs()], null);
      break;
    case 'ground': spGroundFit(m); break;      // смена 144: где в месте годится грунт
    case 'natura': {            // смена 55: фото на холсте письма (для поля до письма и шторки)
      if (m.key !== st.imageId) break;
      const c = document.createElement('canvas'); c.width = m.w; c.height = m.h; c.className = 'cmpnat';
      c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(m.rgba), m.w, m.h), 0, 0);
      if (st.canvases) st.canvases = [st.canvases[0], [m.w, m.h]];          // смена 145 (№162): у умного художника кадр весь, у старого письма — по зеркальной оси
      if (smartMode() && st.canvases && !hasPainting() && !st.stopShown) fitView(m.w, m.h);
      st.natura = c; cmpSync();
      if (smartMode() && !st.busy && !st.stopShown && !hasPainting()) showPhoto();
      break;
    }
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
      opAfter(i); if (i['режим'] === 'умный') spDecision(i);
      if (i['режим'] === 'умный') { spStages(); spCheck(i['вышло_за_рамку'] || 0); }      // замечание приёмки шага 3а: о выходе за рамку страница говорит — с смены 55 строкой под «Картами анализа»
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
  const smart = smartMode(), shot = smart && st.lastN > 0;
  makeWorker(); st.busy = false; st.job++; setPainting(false);
  if (shot) stopShot(); else { if (smart && st.image) showPhoto(); say('s_stopped'); }      // смена 70 (№84): до первого мазка в поле — фото, а не прошлая картина
  if (smart) { st.stopQuiet = true; spAfterPaint(); }      // смена 55: карты анализа снова доступны
}
// смена 55 (пожелание Den «скачать на полпути»): после «Стоп» у умного художника недописанная картина остаётся в поле и
// скачивается — ровно то, что было на холсте в миг остановки. Прервать письмо изнутри поток не может (без общей памяти
// страницы), поэтому полного холста нет: кадры письма приходят ужатыми — картина берётся в размере последнего кадра, без
// растяжения. Законченные стадии лежат в ленте в полном размере.
function stopShot() {
  const k = Math.min(1, st.frameK || 1), w = Math.max(1, Math.round(view.width * k)), h = Math.max(1, Math.round(view.height * k)), n = st.lastN;
  const c = document.createElement('canvas'), id = st.imageId; c.width = w; c.height = h; st.stopShown = true;
  const g = c.getContext('2d'); g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high'; g.drawImage(view, 0, 0, w, h);
  say('s_stopped', [n, st.total, w, h, w === view.width, st.stages.length]);
  // в поле — сам холст как был (в его размере, чтобы картина не прыгала), скачивается — в размере кадра
  const ok = () => !st.busy && id === st.imageId && st.stopShown;
  view.toBlob(async (v) => { if (v && ok()) { st.stopView = await v.arrayBuffer(); if (ok()) showFinal(st.stopView, st.stopView); } }, 'image/png');
  c.toBlob(async (b) => {
    if (!b || !ok()) return;
    st.stopPng = await b.arrayBuffer(); st.stopN = n;
    $('save').disabled = false; spStages(true);
  }, 'image/png');
}

function thinking() { return !!st.think && performance.now() - st.thinkAt < 2500; }      // смена 115: весть о раздумье свежая
function secs() { return Math.round((performance.now() - st.t0) / 1000); }
function escapeHtml(s) { return String(s).replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c])); }

let showing = 0;
async function showPng(buf, pixel, frame) {
  const my = ++showing;
  const bmp = await createImageBitmap(new Blob([buf], { type: 'image/png' }));
  if (my !== showing) { bmp.close(); return; }
  if (view.width < 8) { view.width = bmp.width; view.height = bmp.height; }
  else if (st.canvases && st.canvases[1]) fitView(bmp.width, bmp.height);
  st.frameK = frame ? bmp.width / view.width : 1;      // смена 55: во сколько раз кадр письма мельче холста (для картины после «Стоп»)
  ctx.imageSmoothingEnabled = !pixel; ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(bmp, 0, 0, view.width, view.height);
  bmp.close();
}
async function showTile(m) {
  const my = showing;
  const bmp = await createImageBitmap(new ImageData(new Uint8ClampedArray(m.rgba), m.tw, m.th));
  if (my !== showing || !st.busy) { bmp.close(); return; }
  st.frameK = m.tw / Math.max(1, m.at[2] - m.at[0]);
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
// смена 55: до письма у умного художника в поле — фото, уложенное на холст так же, как его будет писать художник
// («натура» из воркера); пока её нет — сама картинка
// холст письма той же формы, что пришедшая картинка: у умного художника и у старого письма кадр бывает разный
function fitView(w, h) {
  const off = (c) => Math.abs(Math.log((c[0] / c[1]) / (w / h))), c = st.canvases.reduce((a, b) => (off(b) < off(a) - 0.004 ? b : a));
  if (view.width !== c[0] || view.height !== c[1]) { view.width = c[0]; view.height = c[1]; cmpSync(); }
}
function showPhoto() {
  if (st.natura && st.natura.width === view.width && st.natura.height === view.height) {
    showing++; ctx.imageSmoothingEnabled = true; ctx.drawImage(st.natura, 0, 0);
  } else if (st.image) showPng(st.image);
}
// режим поменялся (галочку включили или сняли): поле, статус и сетка — под режим
function smartView(on) {
  cmpSync();
  if (!st.image || st.busy) return;
  if (!hasPainting() && !st.stopShown) {
    if (on) showPhoto(); else if (st.schemePng) showPng(st.schemePng, true);
    if (st.layoutInfo) say('s_laid', [st.layoutInfo]);
  } else if (lastStatus) say(...lastStatus);
  if (on || Neff() !== st.Nsug || st.N === 'авто') run(false);      // при галочке — раскладка по совету и натура; без неё — своя сетка
}
// шторка «фото / картина»: слева от черты — фото (натура), справа — картина; тянуть мышью или пальцем, стрелки с клавиатуры
const cmp = $('cmp'), cmpBar = $('cmpBar');
function cmpSync() {
  const can = smartMode() && !!st.natura && Math.abs(st.natura.width * view.height - st.natura.height * view.width) < 0.02 * view.width * view.height;      // в поле картина другого кадра (старое письмо) — сравнивать не с чем
  $('cmpBtn').hidden = !can; if (!can) st.cmp = false;
  cmp.hidden = !st.cmp; $('cmpBtn').textContent = L(st.cmp ? 'cmpOff' : 'cmpOn'); $('cmpBtn').classList.toggle('on', !!st.cmp);
  for (const x of [...cmp.querySelectorAll('canvas.cmpnat')]) if (x !== st.natura || !st.cmp) x.remove();
  if (st.cmp && st.natura && st.natura.parentNode !== cmp) cmp.insertBefore(st.natura, cmp.firstChild);
  cmpAt(st.cmpX ?? 0.5);
}
function cmpAt(x) {
  st.cmpX = Math.min(1, Math.max(0, x)); const pc = (100 * st.cmpX).toFixed(2) + '%';
  if (st.natura) st.natura.style.clipPath = `inset(0 calc(100% - ${pc}) 0 0)`;
  cmpBar.style.left = pc; cmpBar.setAttribute('aria-valuenow', Math.round(100 * st.cmpX));
}
$('cmpBtn').addEventListener('click', (e) => { e.stopPropagation(); st.cmp = !st.cmp; cmpSync(); });
cmp.addEventListener('pointerdown', (e) => { e.preventDefault(); e.stopPropagation(); cmp.setPointerCapture(e.pointerId); const b = cmp.getBoundingClientRect(); cmpAt((e.clientX - b.left) / b.width); });
cmp.addEventListener('pointermove', (e) => { if (!cmp.hasPointerCapture(e.pointerId)) return; const b = cmp.getBoundingClientRect(); cmpAt((e.clientX - b.left) / b.width); });
cmp.addEventListener('click', (e) => e.stopPropagation());
cmpBar.addEventListener('keydown', (e) => { const d = { ArrowLeft: -0.02, ArrowRight: 0.02, Home: -1, End: 1 }[e.key]; if (d != null) { e.preventDefault(); cmpAt(st.cmpX + d); } });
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
  if (paint || (!hasPainting() && !st.stopShown)) { hideFinal(); setExport(false); }   // одна сетка — готовую (и остановленную) картину не трогаем
  if (paint) { markStale(false); spBeforePaint(); }
  const msg = { cmd: 'run', paint: !!paint, job: st.job, imageId: st.imageId, N: Neff(), G: +gIn.value, t: +tIn.value, p: +rvIn.value, pa: +paIn.value, big: bigIn.checked, d: +dIn.value, seed: st.seed, side: sideVal(), paints: +kIn.value, every: 10,
    cores: navigator.hardwareConcurrency || 2, mem: navigator.deviceMemory || 0, mobile: MOBILE, workers: +$('w').value };
  if (smartMode()) msg.natura = true;      // смена 55: фото на холсте письма — для поля до письма и шторки (старое письмо его не просит)
  if (st.sentImageTo !== st.worker) { msg.image = st.image.slice(0); st.sentImageTo = st.worker; }
  if (paint) { st.think = null; st.stages = []; window.__pixoilStages = st.stages; st.lastN = 0; st.total = 0; st.frameK = 1; stopClear(); st.tag = smart ? spFileTag() : null; document.body.classList.toggle('sp-painted', !!smart); }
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
  st.natura = null; st.layoutInfo = null; stopClear(); cmpSync();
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
// «Краска» — два ползунка (смена 64, конвейер.краска_по_двум): «Рвано — Плотно» rv 0 рвано … 1 плотно (умолчание) — кроет ли
// краска сплошь; «Гладко — Пастозно» pa 0 тонко · 0,25 гладко (умолчание) · 1 пастозно — толщина слоя. Прежняя «Краска»:
// 0 = (0, 0), 0,2 = (0, 0,25), 0,6 = (1, 0,25), 1 = (1, 1) — бит в бит на мелкой клетке (письмо «масло»); на крупной
// клетке (рвани нет) прежнее 0,2 = «Гладко — Пастозно» 0 при любом rv (приёмка 74, Den 09.12 «ok»). На странице — слова, не числа.
const KR = {
  rv: { el: () => rvIn, words: [[0.125, 'rv0'], [0.375, 'rv1'], [0.625, 'rv2'], [0.875, 'rv3'], [9, 'rv4']] },
  pa: { el: () => paIn, words: [[0.06, 'pa0'], [0.2, 'pa1'], [0.3, 'pa2'], [0.5, 'pa3'], [0.7, 'pa4'], [0.94, 'pa5'], [9, 'pa6']] },
};
function krWord(k, v) { for (const [до, w] of KR[k].words) if (v < до) return L(w); }
// рвань есть только у письма «масло» (мелкая клетка) при «Мазке» от 0,3: иначе «Рвано — Плотно» серый, с пояснением
const krRvOn = () => (st.mode == null || st.mode === 'масло') && +tIn.value >= 0.3;
function showKr() {
  const on = krRvOn(); rvIn.closest('.ctl').classList.toggle('off', !on); $('rvNote').hidden = on;
  for (const k of ['rv', 'pa']) {
    $(k + 'Out').textContent = krWord(k, +KR[k].el().value);
  }
}
// картинки пяти положений под ползунками «Краски» убраны по слову Den 10.12 16:23 UTC («в обычном режиме … картинки подсказки
// (с цветком) — не нужны. убрать»), смена 83
for (const k of ['rv', 'pa']) KR[k].el().addEventListener('input', showKr);
tIn.addEventListener('input', showKr);
bigIn.addEventListener('change', () => {       // «Крупный мазок» сетку не меняет
  if (st.busy) st.pending = true;
  else if (hasPainting()) { markStale(); say('s_stale'); }
});
for (const e of [rvIn, paIn]) e.addEventListener('change', () => {          // «Краска» сетку тоже не меняет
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
$('final').addEventListener('click', () => { if (st.stale && st.schemePng && !smartMode()) { hideFinal(); showPng(st.schemePng, true); } });      // у умного художника сравнение — шторкой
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
  if (st.tag) a.download = `${st.name}_pixoil_${st.tag}_${st.seed}${suffix}.png`; else      // смена 55: у умного художника в имени стиль и мазки, а не ползунки старого письма
  a.download = `${st.name}_pixoil_N${st.N}${+gIn.value > 0 ? '_g' + (+gIn.value).toFixed(2) : ''}_t${(+tIn.value).toFixed(2)}_rv${(+rvIn.value).toFixed(2)}_pa${(+paIn.value).toFixed(2)}${bigIn.checked ? '' : 's'}${+dIn.value > 0 ? '_d' + (+dIn.value).toFixed(2) : ''}_${st.seed}${suffix}.png`;
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
// скачать как показано: свет 100 % — картина со светом, 0 — без света, между ними — смесь из воркера
$('save').addEventListener('click', () => {
  if (st.stopPng && !hasPainting()) { download(st.stopPng, '_stop' + st.stopN); return; }      // смена 55: недописанная картина после «Стоп»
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
  st.natura = null; st.layoutInfo = null; stopClear(); cmpSync();
  tIn.value = 0.75; $('tOut').textContent = '0.75';
  rvIn.value = 1; paIn.value = 0.25; showKr(); bigIn.checked = true;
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

function stopClear() { st.stopPng = st.stopView = null; st.stopN = 0; st.stopShown = st.stopQuiet = false; if (st.stopUrl) { URL.revokeObjectURL(st.stopUrl); st.stopUrl = null; } }

applyLang();
makeWorker();
