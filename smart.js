// pixoil.art — «умный художник» на странице: анализ картинки и слои карты (шаг 2), стиль карточками, рецепт и ручки по
// стадиям, лента стадий (шаги 3а–4). Старое письмо — app.js; тексты — texts.js; сборка стиля «общее + отличия» — recipe.js.
// Что нужно от страницы (состояние, статус, показ картины), app.js отдаёт через подключить() — без обратного импорта.
import { собрать } from './recipe.js?v=82';
import { подключитьУчастки, участкиПисьму, участкиИзФайла, участкиФото, участкиЯзык, участкиОбновить, новоеФото, предложено, предложеноХод, грунтОтвет, участкиИтог, показать as участкиПоказать } from './areas.js?v=82';
const $ = (id) => document.getElementById(id);
let V, st, tIn, L, spName, addLabels, язык, SP_CHIPS, say, markStale, hasPainting, showFinal, download, smartView;
export function подключить(о) { ({ V, st, tIn, L, spName, addLabels, язык, SP_CHIPS, say, markStale, hasPainting, showFinal, download, smartView } = о);
  подключитьУчастки({ V, L, язык, sp, st, изменилось: spChanged, предложить: spSuggest, ключГрунта: () => spBudget() + spPassportGround(), спроситьГрунт: spGround, закрытьСлои: () => spShow('off') }); }

// ---------- «Умный художник (эксперимент)», шаг 2: анализ картинки и просмотр карт ----------
// Галочка по умолчанию выключена: без неё не создаётся поток анализа и не запрашивается ни один файл сетей.
// Письмо на этом шаге прежнее и с галочкой; карта нужна письму следующих шагов и видна здесь слоями.
const SP_COL = { 'не знаю': '#969696', 'лицо': '#ff9682', 'кожа': '#ffc8a0', 'волосы': '#965a1e', 'одежда': '#3c78dc', 'вещь при человеке': '#f0e63c', 'человек': '#ff3c3c', 'небо': '#78b4ff', 'вода': '#285ac8',
  'дерево': '#1e8228', 'ствол': '#78461e', 'трава': '#8cd250', 'цветы': '#ff5ac8', 'земля': '#a07846', 'дорога': '#7d7d87', 'скала': '#785f5f', 'постройка': '#e6aa5a', 'стена': '#ebdcb9', 'пол': '#bea082', 'животное': '#ffa000',
  'фон': '#828282', 'фигура': '#ff5a5a', 'предмет': '#ffbe28', 'зелень': '#3ca03c',
  'гладкое': '#96c8ff', 'плавный спад': '#be96ff', 'полосатое': '#ffc850', 'зернистое': '#96d282', 'пёстрое': '#ff78a0' };
// смена 70: слоя «главное» нет (Den 08.12 11:37 «на картине не бывает неглавного») — ни показа, ни щелчка «указать главное»
const SP_LAYERS = ['области', 'крупные', 'план', 'массы', 'уверенность', 'направления', 'нейтрально'];
export const sp = { on: false, worker: null, job: 0, state: 'off', forImage: -1, info: null, layers: {}, ids: null, map: null, mapId: 0, mapN: 0, sentMapTo: null, sentMapId: 0, layer: 'off', note: null, t0: 0, fix: [], fixSel: 0, mats: null, mapId0: -1 };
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
// смена 55: карты анализа (слои) свёрнуты под «Карты анализа»
function spMapVis(on) { $('spMap').hidden = !on; }
function spKill() { if (sp.worker) { sp.worker.terminate(); sp.worker = null; } if (sp.suggest) { sp.suggest = false; предложено(null); } }
function spOff() {
  sp.on = false; spKill(); sp.job++; sp.fix = []; sp.fixSel = 0; sp.mats = null; sp.state = 'off'; sp.info = null; sp.layers = {}; sp.ids = null; sp.map = null; sp.forImage = -1;
  spShow('off'); spMapVis(false); if (!spPixel()) spNote(null); участкиПоказать(false);
  window.__pixoilMap = null; spControls();
}
function spWorker() {
  if (sp.worker) return sp.worker;
  const w = new Worker('analyzer.js?v=' + V, { type: 'module' });
  w.onmessage = (e) => { if (w === sp.worker) spMsg(e.data); };
  w.onerror = (e) => { if (w !== sp.worker) return; if (sp.suggest && sp.state === 'ready') { spKill(); предложено([], true); } else spFail(String(e.message || e)); };
  sp.worker = w; return w;
}
function spFail(text) { spKill(); sp.state = 'error'; spNote('sp_fail', [], null, String(text).slice(0, 300)); }
// анализ текущей картинки: исходный файл (его читает PIL, как на стенде) и запасной PNG, который раскодировал браузер
async function spStart() {
  if (!sp.on || !st.image || st.busy) return;
  if (sp.forImage === st.imageId && (sp.state === 'ready' || sp.state === 'loading')) return;
  const job = ++sp.job, id = st.imageId; sp.state = 'loading'; sp.forImage = id; sp.info = null; sp.layers = {}; sp.map = null; sp.t0 = performance.now();
  spShow('off'); spMapVis(false); spNote('sp_python');
  let file = null;
  try { if (st.file && st.file.size < 60e6) file = await st.file.arrayBuffer(); } catch (e) { file = null; }
  if (job !== sp.job || id !== st.imageId) return;
  const fb = st.image.slice(0), img = file || fb.slice(0);
  spWorker().postMessage({ cmd: 'analyze', job, image: img, fallback: fb, debug: !!window.__pixoilDebug }, [img, fb]);
}
function spMsg(m) {
  if (m.type === 'sstage') { if (m.imageId === st.imageId) предложеноХод(m.frac); return; }
  if (m.type === 'suggested') { spSuggested(m); return; }
  if (m.job !== sp.job) return;
  if (m.type === 'astage') {
    if (m.stage === 'weights') spNote('sp_weights', [m.mb], m.frac);
    else if (m.stage === 'net') spNote('sp_net', [spName(m.net)], 0.1 + 0.6 * m.frac);
    else spNote('sp_' + m.stage, [], m.stage === 'map' ? 0.75 : m.stage === 'faces' ? 0.7 : null);
  } else if (m.type === 'amap') {
    sp.info = m.info; Object.assign(sp.layers, m.layers); sp.ids = { a: new Uint16Array(m.ids.buf), w: m.ids.w, h: m.ids.h }; sp.map = m.map; sp.mats = null; if (sp.mapId0 !== st.imageId) { sp.fix = []; sp.fixSel = 0; sp.mapId0 = st.imageId; } sp.mapId = ++sp.mapN; sp.state = 'ready'; участкиОбновить();
    window.__pixoilMap = { info: sp.info, map: sp.map, layers: sp.layers };       // для проверок: карта сайта против карты стенда
    spMapVis(!st.busy); spNote(null); spPanel(); spShow(sp.layer);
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
}
// новое письмо пишет, когда галочка включена, карта этой картинки готова и письмо не пиксельное
function spBudget() { const e = $('spBudget'); const v = Math.max(10, Math.round(+e.value || 300)); if (String(v) !== e.value) e.value = v; return v; }      // любое число мазков от 10; список — только подсказки
function spSmart() { return sp.on && sp.state === 'ready' && sp.forImage === st.imageId && !!sp.map && !spPixel(); }
// ползунки, которых новое письмо пока не слушает, при галочке неактивны (чтобы не обманывать); сетка и холст остаются: от них размер холста
const SP_OFF = ['t', 'rv', 'pa', 'big', 'd', 'g', 'k'];
let spWas = false;
function spControls() {
  const on = sp.on && !spPixel();
  document.body.classList.toggle('sp-paint', on); $('spPaint').hidden = !on; $('spExpert').hidden = !on; if (!on) $('spStages').hidden = true;
  if (on !== spWas) { spWas = on; smartView(on); }      // смена 55: поле, статус и сетка — под режим
  if (on) spRecipes();
  for (const id of SP_OFF) { const e = $(id); e.disabled = on; const c = e.closest('.ctl'); if (c) c.classList.toggle('sp-off', on); }
}
function spShow(k) {
  if (k !== 'off' && st.busy) k = 'off';        // замечание приёмки шага 2: во время письма слой не открывается (он закрывал бы холст с ходом письма)
  if (k !== 'off' && !sp.layers[k]) k = 'off';
  if (k !== 'off') участкиПоказать(false);
  sp.layer = k; document.body.classList.toggle('map-on', k !== 'off');
  document.querySelectorAll('#spLayers button').forEach((b, n) => b.classList.toggle('on', ['off', ...SP_LAYERS][n] === k));
  $('mapread').textContent = '';
  spFixShow(); if (k === 'off') { spLegend(); return; }
  const img = $('mapimg'); if (img.src) URL.revokeObjectURL(img.src);
  img.src = URL.createObjectURL(new Blob([sp.layers[k]], { type: 'image/png' }));
  spLegend();
}
function spAt(e) { const b = $('mapimg').getBoundingClientRect(); return [Math.min(1, Math.max(0, (e.clientX - b.left) / b.width)), Math.min(1, Math.max(0, (e.clientY - b.top) / b.height))]; }
$('mapwrap').addEventListener('mousemove', (e) => {
  if (!sp.ids || !sp.info) return;
  const [x, y] = spAt(e), id = sp.ids.a[Math.min(sp.ids.h - 1, Math.floor(y * sp.ids.h)) * sp.ids.w + Math.min(sp.ids.w - 1, Math.floor(x * sp.ids.w))];
  const o = sp.info['области'].find(q => q.id === id), м = o && spFixMat(id); if (o) $('mapread').textContent = L('sp_read', м ? { ...o, 'материал': м, 'ступень': 'уверенно', 'уверенность': 1 } : o);
});
// Ф11 (шаг 10, смена 180): поправить анализ — щелчок по области на карте, другой материал или «это лицо». Правки уходят письму
// в паспорте (правки_анализа, py/анализ/правки.py) и письма не запускают; новое фото и выключенная галочка их снимают.
function spMats() { if (!sp.mats && sp.map) { try { sp.mats = JSON.parse(new TextDecoder().decode(sp.map.json))['материалы']; } catch (e) { sp.mats = null; } } return sp.mats || []; }
function spFixMat(id) { let m = null; for (const f of sp.fix) if (f['область'] === id && f['вид'] !== 'граница') m = f['вид'] === 'лицо' ? 'лицо' : f['материал']; return m; }
function spFixShow() {
  const box = $('spFix'); box.hidden = !sp.info || (sp.layer === 'off' && !sp.fix.length); if (box.hidden) { document.body.classList.remove('fix-brush'); return; }
  const o = sp.info['области'].find(q => q.id === sp.fixSel); $('spFixN').textContent = L('fix_n', sp.fix.length);
  for (const id of ['spFixT', 'spFixMat', 'spFixFace', 'spFixB']) $(id).hidden = !o;
  spFixDraw(); document.body.classList.toggle('fix-brush', !!o && $('spFixTool').value !== 'нет');
  $('spFixReset').hidden = !sp.fix.length; if (!o) return;
  const сейчас = spFixMat(o.id) || o['материал']; $('spFixT').textContent = L('fix_area', o.id, spName(o['материал']));
  const s = $('spFixMat'); s.innerHTML = ''; for (const m of spMats()) { const e = document.createElement('option'); e.value = m; e.textContent = spName(m); e.selected = m === сейчас; s.appendChild(e); }
}
function spFixAdd(f) { sp.fix = sp.fix.filter(q => q['область'] !== f['область'] || q['вид'] === 'граница'); const o = sp.info['области'].find(q => q.id === f['область']); if (f['вид'] === 'лицо' || f['материал'] !== o['материал']) sp.fix.push(f); spFixShow(); spChanged(); }
// Ф11, граница (смена 181): кисть по карте — отмеченные клетки переходят к выбранной области (её материал, уверенность, крупная).
// Маска — в сетке областей страницы (sp.ids), письму — сериями, как участки Ф12 (py/анализ/правки.py, «граница»).
function spRuns(a) { const r = []; let v = 0, n = 0; for (const x of a) { if (x === v) n++; else { r.push(n); v = x; n = 1; } } r.push(n); return r; }
function spUnruns(ряд, n) { const a = new Uint8Array(n); let i = 0, v = 0; for (const k of ряд) { if (v) a.fill(1, i, i + k); i += k; v ^= 1; } return a; }
function spFixOut() { return sp.fix.map(({ _a, ...q }) => q); }
function spBorder(id) { return sp.fix.find(q => q['вид'] === 'граница' && q['область'] === id); }
function spFixDraw() {
  const c = $('spFixCv'), ids = sp.ids; if (!ids) return; if (c.width !== ids.w || c.height !== ids.h) { c.width = ids.w; c.height = ids.h; }
  const g = c.getContext('2d'), d = g.createImageData(ids.w, ids.h), p = d.data, w = ids.w;
  const рис = (a, тут) => { for (let i = 0; i < a.length; i++) if (a[i]) { const край = i % w === 0 || i % w === w - 1 || i < w || i >= a.length - w || !a[i - 1] || !a[i + 1] || !a[i - w] || !a[i + w]; p[4 * i] = p[4 * i + 1] = p[4 * i + 2] = край ? 255 : 250; p[4 * i + 3] = край ? 255 : тут ? 120 : 70; } };
  for (const f of sp.fix) if (f['вид'] === 'граница') рис(f._a || (f._a = spUnruns(f['ряд'], w * ids.h)), f['область'] === sp.fixSel);
  if (sp.fixSel) { const a = sp.ids.a; for (let i = 0; i < a.length; i++) if (a[i] === sp.fixSel && !p[4 * i + 3] && (a[i - 1] !== sp.fixSel || a[i + 1] !== sp.fixSel || a[i - w] !== sp.fixSel || a[i + w] !== sp.fixSel)) { p[4 * i] = 255; p[4 * i + 1] = 214; p[4 * i + 2] = 0; p[4 * i + 3] = 255; } }
  g.putImageData(d, 0, 0);
}
function spBrushAt(e, f) {
  const ids = sp.ids, [x, y] = spAt(e), X = x * ids.w, Y = y * ids.h, r = Math.max(1, +$('spFixR').value / 200 * Math.max(ids.w, ids.h)), v = $('spFixTool').value === 'ластик' ? 0 : 1;
  const A = sp.brushLast || [X, Y], n = Math.max(1, Math.ceil(Math.hypot(X - A[0], Y - A[1]) / (r / 2)));
  for (let k = 0; k <= n; k++) { const cx = A[0] + (X - A[0]) * k / n, cy = A[1] + (Y - A[1]) * k / n;
    for (let j = Math.max(0, Math.floor(cy - r)); j <= Math.min(ids.h - 1, Math.ceil(cy + r)); j++) { const s = r * r - (j + 0.5 - cy) ** 2; if (s <= 0) continue; const dd = Math.sqrt(s), a = Math.max(0, Math.round(cx - dd)), b = Math.min(ids.w, Math.round(cx + dd)); if (b > a) f._a.fill(v, j * ids.w + a, j * ids.w + b); } }
  sp.brushLast = [X, Y]; spFixDraw();
}
$('mapwrap').addEventListener('pointerdown', (e) => {
  if (!sp.ids || !sp.info || st.busy || !sp.fixSel || $('spFixTool').value === 'нет') return;
  let f = spBorder(sp.fixSel); if (!f) { f = { 'вид': 'граница', 'область': sp.fixSel, w: sp.ids.w, h: sp.ids.h, 'ряд': [] }; f._a = new Uint8Array(sp.ids.w * sp.ids.h); sp.fix.push(f); }
  else if (!f._a) f._a = spUnruns(f['ряд'], sp.ids.w * sp.ids.h);
  sp.brushing = f; sp.brushLast = null; $('mapwrap').setPointerCapture(e.pointerId); e.preventDefault(); spBrushAt(e, f);
});
$('mapwrap').addEventListener('pointermove', (e) => { if (sp.brushing) spBrushAt(e, sp.brushing); });
function spBrushEnd() {
  const f = sp.brushing; if (!f) return; sp.brushing = null; sp.brushLast = null; sp.brushed = true;
  const a = f._a; for (let i = 0; i < a.length; i++) if (a[i] && sp.ids.a[i] === f['область']) a[i] = 0;          // свои клетки области — не правка
  if (!a.some(v => v)) sp.fix = sp.fix.filter(q => q !== f); else f['ряд'] = spRuns(a);
  spFixShow(); spChanged();
}
$('mapwrap').addEventListener('pointerup', spBrushEnd); $('mapwrap').addEventListener('pointercancel', spBrushEnd);
$('mapwrap').addEventListener('click', (e) => {
  if (sp.brushed) { sp.brushed = false; return; }
  if (!sp.ids || !sp.info || st.busy) return; const [x, y] = spAt(e);
  sp.fixSel = sp.ids.a[Math.min(sp.ids.h - 1, Math.floor(y * sp.ids.h)) * sp.ids.w + Math.min(sp.ids.w - 1, Math.floor(x * sp.ids.w))]; spFixShow();
});
$('spFixMat').addEventListener('change', () => spFixAdd({ 'вид': 'материал', 'область': sp.fixSel, 'материал': $('spFixMat').value }));
$('spFixFace').addEventListener('click', () => spFixAdd({ 'вид': 'лицо', 'область': sp.fixSel }));
$('spFixReset').addEventListener('click', () => { sp.fix = []; spFixShow(); spChanged(); });
$('spFixTool').addEventListener('change', spFixShow);
$('mapwrap').addEventListener('mouseleave', () => { $('mapread').textContent = ''; });
$('spSave').addEventListener('click', () => {
  if (!sp.map) return;
  for (const [buf, ext, type] of [[sp.map.npz, '.npz', 'application/octet-stream'], [sp.map.json, '.json', 'application/json']]) {
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([buf], { type })); a.download = st.name + '_map' + ext; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
});
spBox.addEventListener('change', () => { if (spBox.checked) { sp.on = true; spControls(); spStart(); } else spOff(); if (hasPainting()) { markStale(); say('s_stale'); } });
for (const id of ['spBudget', 'spStop']) $(id).addEventListener('change', spChanged);
function spChanged() { участкиОбновить(); spChipsMark(); if (st.busy) st.pending = true; else if (hasPainting()) { markStale(); say('s_stale'); } }
// шаг 3б: снимки холста на границах стадий можно скачать («после подмалёвка», «после масс», …); последний снимок — сама картина
// шаг 4: лента стадий под холстом — миниатюра каждой стадии; щелчок показывает картину на этой стадии, «скачать» — её PNG
function spStages(going) {
  const p = $('spStages'); p.innerHTML = ''; p.hidden = !st.stages.length && !st.stopPng; if (p.hidden) return;
  st.stages.forEach((s, n) => {
    const f = document.createElement('figure'), im = document.createElement('img'), c = document.createElement('figcaption'), b = document.createElement('button');
    if (!s.url) s.url = URL.createObjectURL(new Blob([s.png], { type: 'image/png' }));
    im.src = s.url; im.alt = spName(s.name); im.title = spName(s.name);
    im.addEventListener('click', () => { if (st.busy) return; showFinal(s.png, s.flat); p.querySelectorAll('figure').forEach(x => x.classList.toggle('on', x === f)); });
    b.type = 'button'; b.className = 'link'; b.textContent = L('spDl'); b.dataset.stage = s.name; b.addEventListener('click', () => download(s.png, '_' + (n + 1) + '_' + s.name));
    const t = document.createElement('span'); t.textContent = (n + 1) + '. ' + spName(s.name) + (!going && n === st.stages.length - 1 ? ' · ' + L('spFinal') : '');
    c.appendChild(t); c.appendChild(b); f.appendChild(im); f.appendChild(c); if (!going && n === st.stages.length - 1) f.classList.add('on'); p.appendChild(f);
  });
  if (st.stopPng) {      // смена 55: недописанная картина после «Стоп» — последней в ленте
    const f = document.createElement('figure'), im = document.createElement('img'), c = document.createElement('figcaption'), b = document.createElement('button'), t = document.createElement('span');
    if (!st.stopUrl) st.stopUrl = URL.createObjectURL(new Blob([st.stopPng], { type: 'image/png' }));
    im.src = st.stopUrl; im.alt = im.title = L('spStopFig', st.stopN); f.className = 'stopfig on';
    im.addEventListener('click', () => { if (st.busy || !st.stopPng) return; const v = st.stopView || st.stopPng; showFinal(v, v); p.querySelectorAll('figure').forEach(x => x.classList.toggle('on', x === f)); });
    b.type = 'button'; b.className = 'link'; b.textContent = L('spDl'); b.addEventListener('click', () => download(st.stopPng, '_stop' + st.stopN));
    t.textContent = (st.stages.length + 1) + '. ' + L('spStopFig', st.stopN); c.appendChild(t); c.appendChild(b); f.appendChild(im); f.appendChild(c); p.appendChild(f);
  }
}
// шаг 7б: «Что не писать?» — считает поток анализа (у него сети), письма не запускает. После письма этот поток отпущен: он поднимается
// заново, поэтому картинка и карта идут с просьбой
async function spSuggest() {
  if (!spSmart() || st.busy) { предложено([], true); return; }
  const id = st.imageId; let file = null;
  try { if (st.file && st.file.size < 60e6) file = await st.file.arrayBuffer(); } catch (e) { file = null; }
  if (id !== st.imageId) return;
  if (!spSmart() || st.busy) { предложено(null); return; }
  const fb = st.image.slice(0), img = file || fb.slice(0), map = { npz: sp.map.npz.slice(0), json: sp.map.json.slice(0) };
  sp.suggest = true; spWorker().postMessage({ cmd: 'suggest', imageId: id, budget: spBudget(), image: img, fallback: fb, map }, [img, fb, map.npz, map.json]);
}
// смена 144: место «оставить грунт» — где грунт годится, до письма
function spPassportGround() { const уч = (участкиПисьму() || []).filter(q => q['приём'] !== 'край' && q['приём'] !== 'фактура' && q['приём'] !== 'ход').map(q => q['приём'] === 'грунт' ? { ...q, 'значение': 1 } : q); return JSON.stringify({ 'рецепт': sp.recipe, 'ручки': sp.knobs, 'участки': уч, ...(sp.fix.length ? { 'правки_анализа': spFixOut() } : {}) }); }
function spGround(key) {
  if (!spSmart() || st.busy || !sp.recipe || st.sentImageTo !== st.worker) return false;
  const m = { cmd: 'ground', imageId: st.imageId, mapId: sp.mapId, key, budget: spBudget(), passport: spPassportGround() };
  if (sp.sentMapTo !== st.worker || sp.sentMapId !== sp.mapId) { m.map = { npz: sp.map.npz.slice(0), json: sp.map.json.slice(0) }; sp.sentMapTo = st.worker; sp.sentMapId = sp.mapId; }
  st.worker.postMessage(m); return true;
}
function spGroundFit(m) { if (m.imageId === st.imageId) грунтОтвет(m.key, m.items); }
function spSuggested(m) { sp.suggest = false; sp.suggestT = m.T; if (m.imageId === st.imageId) предложено(m.items || [], m.message); }
function spNewImage() { новоеФото(); участкиФото($('src').src); spDecision(null); if (sp.on) { spKill(); sp.state = 'off'; sp.forImage = -1; sp.info = null; sp.layers = {}; spShow('off'); spMapVis(false); spStart(); } }
// перед письмом поток анализа отпускается: память сетей и его Python свободны, слои и карта остаются у страницы
function spBeforePaint() { участкиПоказать(false); for (const s of st.stages) if (s.url) URL.revokeObjectURL(s.url); $('spStages').hidden = true; if (sp.worker) { spKill(); sp.job++; if (sp.state === 'loading') { sp.state = 'off'; sp.forImage = -1; spNote('sp_paused'); } } spShow('off'); spMapVis(false); }      // слои на время письма убраны
function spAfterPaint() { участкиОбновить(); spFixShow(); if (sp.on && sp.state !== 'ready') spStart(); if (sp.on && sp.state === 'ready') spMapVis(true); }
function spReset() { новоеФото(); spBox.checked = false; spOff(); spBox.disabled = false; spNote(null); }
function spLang() { участкиЯзык(); opLang(); if (sp.recipe) { spCards(); spKnobs(); spStops(); spChips(); } if (!$('spStages').hidden) spStages(!!st.stopPng); if (sp.note) spNote(...sp.note); if (sp.state === 'ready') spPanel(); spCheck(); }
// замечание приёмки шага 3а (выход мазков за рамку) — строкой под «Картами анализа», не тревогой у кнопки (разбор 54, Н12)
function spCheck(n) { if (n !== undefined) sp.out = n; const e = $('spCheck'); e.hidden = !(sp.out > 0); e.textContent = sp.out > 0 ? L('sp_frame_out', sp.out) : ''; }
// имя файла картины у умного художника: стиль и число мазков
function spFileTag() { return (sp.style || 'стиль') + '_' + spBudget(); }

// ---------- шаг 4: рецепт картины — стиль карточками, ручки по стадиям, сохранить и загрузить ----------
// Стиль — файл py/письмо/стили/<стиль>.json: отличия от общей части (стили/общее.json), название и описание RU/EN, положения
// его ручек; порядок карточек — стили/список.json. Полный рецепт = общее + отличия (recipe.js, то же правило, что
// паспорт.собрать в Python). Таблица ручек (py/письмо/ручки.json) говорит, какие ручки у какой стадии и какими словами они
// подписаны. Ручка двигает числа стиля от его положения (py/письмо/рецепт.py): страница шлёт письму рецепт и положения
// ручек, числа считает Python.
Object.assign(sp, { table: null, styles: {}, list: [], style: null, recipe: null, knobs: {}, loading: null });
const spUrl = (path) => path.split('/').map(encodeURIComponent).join('/') + '?v=' + V;
function spRecipes() {
  if (sp.loading) return sp.loading;
  sp.loading = (async () => {
    try {
      sp.table = await (await fetch(spUrl('py/письмо/ручки.json'))).json();
      const стиль = async (n) => (await fetch(spUrl('py/письмо/стили/' + n + '.json'))).json();
      const список = await (await fetch(spUrl('py/письмо/стили/список.json'))).json(), общее = await стиль('общее'); addLabels(общее['подписи']);
      for (const n of список) { const r = собрать(await стиль(n), общее); sp.styles[n] = r; addLabels({ [n]: [r['название'] || n, r['название_en'] || r['название'] || n] }); }
      sp.list = список;
      const sel = $('spManner'); sel.innerHTML = ''; for (const n of sp.list) { const o = document.createElement('option'); o.value = n; o.textContent = n; sel.appendChild(o); }
      spPickStyle(sp.list[0], true); spChips();
    } catch (e) { sp.loading = null; $('spExpNote').textContent = String(e).slice(0, 200); }
  })();
  return sp.loading;
}
function spPickStyle(name, quiet) {
  const r = name === 'свой' ? sp.own : sp.styles[name]; if (!r) return;
  sp.style = name; sp.recipe = r; $('spManner').value = sp.list.includes(name) ? name : '';
  sp.knobs = JSON.parse(JSON.stringify(r['ручки'] || {}));
  spCards(); spKnobs(); spStops(); if (!quiet) spChanged();
}
$('spManner').addEventListener('change', () => spPickStyle($('spManner').value));
function spCards() {
  const box = $('spCards'); box.innerHTML = '';
  const all = sp.list.map(n => [n, sp.styles[n]]); if (sp.own) all.push(['свой', sp.own]);
  for (const [n, r] of all) {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'card' + (n === sp.style ? ' on' : ''); b.setAttribute('role', 'radio'); b.setAttribute('aria-checked', n === sp.style); b.dataset.style = n;
    if (n !== 'свой') { const im = document.createElement('img'); im.src = spUrl('img/стиль_' + n + '.jpg'); im.alt = ''; im.onerror = () => im.remove(); b.appendChild(im); }
    const t = document.createElement('b'); t.textContent = n === 'свой' ? L('spOwn') + ': ' + (r['имя'] || '') : spName(n); b.appendChild(t);
    const d = document.createElement('span'); d.textContent = n === 'свой' ? '' : (язык() === 'ru' ? (r['описание'] || '') : (r['описание_en'] || r['описание'] || '')); b.appendChild(d);
    b.addEventListener('click', () => spPickStyle(n)); box.appendChild(b);
  }
}
function spChips() {
  const box = $('spChips'); box.innerHTML = '';
  for (const [n, ru, en] of SP_CHIPS) { const b = document.createElement('button'); b.type = 'button'; b.dataset.n = n; b.textContent = (язык() === 'ru' ? ru : en) + ' · ' + n;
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
  for (const where of ['картина', 'грунт', ...spStages0(), 'подпись']) {      // «картина» — решение картины (шаг 6б): тон, свет, палитра
    const ks = Object.keys(T).filter(k => (T[k]['стадии'] || []).includes(where) && (T[k]['сайт'] === true || (Array.isArray(T[k]['сайт']) && T[k]['сайт'].includes(where)))); if (!ks.length) continue;      // ручка на сайте — только прошедшая лист пяти положений
    const d = document.createElement('details'); d.className = 'expstage'; d.open = where !== 'грунт' && where !== 'подпись';
    const sm = document.createElement('summary'); sm.textContent = spName(where === 'картина' ? 'решение картины' : where); d.appendChild(sm);
    if (where === 'картина') { const p = document.createElement('p'); p.className = 'small spdec'; p.id = 'spDecision'; d.appendChild(p); }
    for (const k of ks) {
      const o = T[k], ru = язык() === 'ru', words = ru ? o['слова'] : (o['слова_en'] || o['слова']), name = ru ? (o['имя'] || k) : (o['имя_en'] || o['имя'] || k);
      const c = document.createElement(o['предпросмотр'] ? 'div' : 'label'); c.className = 'ctl small'; c.dataset.knob = k; c.dataset.where = where;
      const nm = document.createElement('span'); nm.className = 'name'; nm.textContent = name;
      if (язык() === 'ru' && o['подсказка']) { const tp = document.createElement('span'); tp.className = 'tip'; tp.tabIndex = 0; tp.textContent = '?'; tp.dataset.tip = o['подсказка']; nm.appendChild(document.createTextNode(' ')); nm.appendChild(tp); }
      c.appendChild(nm);
      if (o['вид'] === 'выбор' && o['предпросмотр']) {      // Ф29: ручка с картинками своих положений на образце, текущее подсвечено, подписи словами
        const row = document.createElement('span'); row.className = 'pv'; row.setAttribute('role', 'radiogroup');
        const mark = () => row.querySelectorAll('button').forEach(b => { const on = b.dataset.v === String(spKnobVal(where, k)); b.classList.toggle('on', on); b.setAttribute('aria-checked', on); });
        Object.keys(o['значения']).forEach((v, i) => {
          const b = document.createElement('button'); b.type = 'button'; b.dataset.v = v; b.setAttribute('role', 'radio');
          const im = document.createElement('img'); im.loading = 'lazy'; im.alt = ''; im.src = `img/ручки/${k}_${v}.jpg?v=${V}`; b.appendChild(im);
          const t = document.createElement('span'); t.textContent = words[i] || v; b.appendChild(t);
          b.addEventListener('click', () => { (sp.knobs[where] = sp.knobs[where] || {})[k] = v; mark(); spKnobMark(c); spChanged(); });
          row.appendChild(b);
        });
        mark(); c.appendChild(row);
      } else if (o['вид'] === 'текст') {      // Ф9 (смена 119): текст подписи
        const inp = document.createElement('input'); inp.type = 'text'; inp.maxLength = o['букв_до'] || 24; inp.value = spKnobVal(where, k) || ''; inp.placeholder = ru ? 'Д.К. 2026' : 'J.D. 2026';
        inp.addEventListener('change', () => { (sp.knobs[where] = sp.knobs[where] || {})[k] = inp.value; spKnobMark(c); spChanged(); }); c.appendChild(inp);
      } else if (o['вид'] === 'выбор') {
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
  spRecipeNote(); spDecision();
}
// что решил художник (шаг 6б, правило 1 плана Ф): слова из итога последнего письма; до письма — подсказка
function spDecision(i) { участкиИтог(i);
  if (i !== undefined) sp.decision = i && i['решение'] ? i['решение'] : null;
  const e = $('spDecision'); if (!e) return; const d = sp.decision;
  e.textContent = d ? L('sp_decided', язык() === 'ru' ? d['слова'] : (d['слова_en'] || d['слова'])) : L('sp_decide_later');
}
function spKnobMark(c) { c.classList.toggle('moved', spKnobVal(c.dataset.where, c.dataset.knob) !== spStyleKnob(c.dataset.where, c.dataset.knob)); spRecipeNote(); }
function spRecipeNote() { if (sp.recipe) $('spRecipeName').textContent = L('sp_recipe', sp.style === 'свой' ? (sp.recipe['имя'] || L('spOwn')) : spName(sp.style), spMoved()); }
// что уходит письму: рецепт стиля и положения ручек (Python: паспорт.числа → рецепт.развернуть)
function spPassport() { const уч = участкиПисьму(); return sp.recipe ? JSON.stringify({ 'рецепт': sp.recipe, 'ручки': sp.knobs, ...(уч ? { 'участки': уч } : {}), ...(sp.fix.length ? { 'правки_анализа': spFixOut() } : {}) }) : ($('spManner').value || 'собранный'); }
$('spExpTab').addEventListener('click', () => { document.body.classList.add('exp-open'); $('spExpBody').hidden = false; $('spExpTab').setAttribute('aria-expanded', 'true'); });
$('spExpClose').addEventListener('click', () => { document.body.classList.remove('exp-open'); $('spExpBody').hidden = true; $('spExpTab').setAttribute('aria-expanded', 'false'); });
$('spReset').addEventListener('click', () => { if (!sp.recipe) return; sp.knobs = JSON.parse(JSON.stringify(sp.recipe['ручки'] || {})); spKnobs(); spChanged(); });
// сохранить: тот же рецепт, «ручки_стиля» — где стоял стиль, «ручки» — куда их сдвинули (рецепт.с_ручками в Python — то же самое)
$('spSaveR').addEventListener('click', () => {
  if (!sp.recipe) return;
  const r = JSON.parse(JSON.stringify(sp.recipe)); r['ручки_стиля'] = r['ручки_стиля'] || r['ручки'] || {}; r['ручки'] = JSON.parse(JSON.stringify(sp.knobs)); r['основа'] = r['основа'] || sp.style;
  const уч = участкиПисьму(); if (уч) r['участки'] = уч; else delete r['участки'];      // шаг 7б: выделенные места — в том же файле (маски в долях кадра)
  r['сид'] = st.seed;      // смена 27 (правка 7 приёмки шага 4): сид в файле — загруженный рецепт и завтра пишет ту же картину
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(r, null, 1)], { type: 'application/json' })); a.download = st.name + '_рецепт_' + (r['основа'] || 'свой') + '.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
});
$('spLoadR').addEventListener('change', async (e) => {
  const f = e.target.files[0]; e.target.value = ''; if (!f) return;
  try { const r = JSON.parse(await f.text()); if (r['версия'] !== 2 || !r['числа']) throw new Error('v');
    if (Number.isInteger(r['сид']) && r['сид'] > 0) { st.seed = r['сид']; $('seedOut').textContent = st.seed; }      // тот же сид — та же картина
    const уч = r['участки']; delete r['участки'];
    sp.own = r; addLabels(r['подписи']); spPickStyle('свой'); $('spExpNote').textContent = участкиИзФайла(уч) ? '' : L('ar_otherframe');
  } catch (er) { $('spExpNote').textContent = L('sp_badrecipe'); }
});

// ---------- поиски: опыты под галочкой «Опыты» (py/поиски) — модули нового письма, которые пробуются на сайте ----------
// Список и ползунки — py/поиски/список.json. Выключено — письмо получает то же сообщение, что без опытов. Служебные опыты
// (проверки) скрыты; проверки включают их window.__opytyAll = true до галочки. (Перенесено из app.js main acafec9 в шаге
// «Устройство»: smart.js вычисляется раньше app.js, поэтому op готов к первому spLang().)
const op = { list: null, on: false, name: '', vals: {} };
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
  const d = op.list && op.list[op.name], box = $('opKnobs'); box.innerHTML = ''; $('opDesc').textContent = d ? (язык() === 'ru' ? d.ru : d.en) : '';
  if (!d) return;
  const v = op.vals[op.name] = op.vals[op.name] || {};
  for (const k of d['ручки'] || []) {
    if (!(k['ключ'] in v)) v[k['ключ']] = JSON.parse(JSON.stringify(k['умолч']));
    if (k['вид'] === 'цвета') { box.appendChild(opColours(k, v)); continue; }
    const c = document.createElement('label'); c.className = 'ctl small';
    const nm = document.createElement('span'); nm.className = 'name'; nm.textContent = язык() === 'ru' ? k.ru : k.en; const out = document.createElement('output'); out.textContent = String(v[k['ключ']]);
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
  const nm = document.createElement('span'); nm.className = 'name'; nm.textContent = язык() === 'ru' ? k.ru : k.en; box.appendChild(nm);
  const row = document.createElement('span'); row.className = 'row'; box.appendChild(row);
  const draw = () => {
    row.innerHTML = '';
    v[key].forEach((hex, i) => { const c = document.createElement('input'); c.type = 'color'; c.value = hex; c.addEventListener('change', () => { v[key][i] = c.value; spChanged(); }); row.appendChild(c); });
    const add = document.createElement('button'); add.type = 'button'; add.className = 'link'; add.textContent = '+';
    add.addEventListener('click', () => { if (v[key].length < 9) { v[key].push(v[key].length ? v[key][v[key].length - 1] : '#3d5a80'); draw(); spChanged(); } });
    const del = document.createElement('button'); del.type = 'button'; del.className = 'link'; del.textContent = '−';
    del.addEventListener('click', () => { v[key].pop(); draw(); spChanged(); });
    const pick = document.createElement('label'); pick.className = 'link'; pick.textContent = язык() === 'ru' ? 'с картинки' : 'from a picture';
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

export { spGroundFit, spDecision, opPayload, opAfter, spLang, spSync, spStages, spAfterPaint, spNote, spSmart, spBeforePaint, spBudget, spPassport, spNewImage, spReset, spFileTag, spCheck };
