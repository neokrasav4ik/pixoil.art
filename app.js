// pixoil.art — страница: картинка → раскладка → письмо маслом, всё в Web Worker (worker.js).
const V = '1';
const $ = (id) => document.getElementById(id);
const view = $('view'), ctx = view.getContext('2d');
const tIn = $('t'), nIn = $('n'), sideIn = $('side');

const st = {
  worker: null, ready: false, busy: false, job: 0, sentImageTo: null,
  image: null, imageId: 0, N: 'авто', seed: newSeed(), lastPng: null, name: 'pixoil',
  t0: 0, total: 0,
};

function newSeed() { return 1 + Math.floor(Math.random() * 1e6); }

// ---------- статус ----------
const СТАДИИ = {
  pyodide: 'запускаю Python в браузере…',
  packages: 'гружу numpy, scipy, pillow и движок (первый раз ~45 МБ)…',
  engine: 'раскладываю краски по столу…',
  layout: 'раскладываю картинку на клетки…',
  paint: 'начинаю писать…',
};
function status(html, frac) {
  const s = $('status');
  s.innerHTML = '';
  if (frac != null) {
    const bar = document.createElement('span'); bar.className = 'bar';
    const i = document.createElement('i'); i.style.width = Math.round(100 * Math.min(1, frac)) + '%';
    bar.appendChild(i); s.appendChild(bar);
  }
  const t = document.createElement('span'); t.innerHTML = html; s.appendChild(t);
}

// ---------- воркер ----------
function makeWorker() {
  const w = new Worker('worker.js?v=' + V, { type: 'module' });
  st.worker = w; st.ready = false; st.sentImageTo = null;
  w.onmessage = (e) => onMsg(w, e.data);
  w.onerror = (e) => { if (w === st.worker) status('<span class="err">ошибка воркера: ' + (e.message || e) + '</span>'); };
}

function onMsg(w, m) {
  if (w !== st.worker) return;
  if (m.job != null && m.job !== st.job) return;
  switch (m.type) {
    case 'stage':
      if (st.image || m.stage === 'pyodide' || m.stage === 'packages') status(СТАДИИ[m.stage] || m.stage);
      break;
    case 'ready':
      st.ready = true;
      if (!st.image) status('готово: дайте картинку');
      break;
    case 'layout': {
      const i = m.info;
      st.N = i.N; nIn.value = i.N; $('nOut').textContent = i.N + (i.N === i['N_совет'] ? ' (совет)' : '');
      const кл = Math.max(8, Math.round(+sideIn.value / Math.max(i.W, i.H)));
      view.width = i.W * кл; view.height = i.H * кл;      // холст письма; кадры и схема рисуются в него с масштабом
      showPng(m.png, true);
      setImg($('scheme'), m.png);
      status(`сетка ${i.W}×${i.H}, ${i['красок']} красок · начинаю писать…`, 0);
      break;
    }
    case 'frame':
      st.total = m.total;
      showPng(m.png);
      status(`пишу: мазок ${m.n} · ${secs()} с`, m.n / Math.max(m.total, m.n * 1.1));
      break;
    case 'done': {
      st.busy = false;
      showPng(m.png);
      st.lastPng = m.png;
      $('save').disabled = false;
      const i = m.info;
      status(`готово: ${i['мазков']} мазков, ${secs()} с · сетка ${i.W}×${i.H}, t ${(+i.t).toFixed(2)}`);
      break;
    }
    case 'error':
      st.busy = false;
      status('<span class="err">ошибка (' + m.where + '): ' + escapeHtml(m.message).slice(0, 600) + '</span>');
      console.error(m);
      break;
  }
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
function setImg(img, buf) {
  if (img.src) URL.revokeObjectURL(img.src);
  img.src = URL.createObjectURL(new Blob([buf], { type: 'image/png' }));
}

// ---------- запуск письма ----------
function run() {
  if (!st.image) return;
  if (st.busy) makeWorker();                // письмо нельзя прервать изнутри — новый воркер (Python из кэша)
  st.busy = true; st.job++; st.t0 = performance.now();
  $('save').disabled = true;
  $('seedOut').textContent = st.seed;
  const msg = { cmd: 'run', job: st.job, imageId: st.imageId, N: st.N, t: +tIn.value, seed: st.seed, side: +sideIn.value, every: 10 };
  if (st.sentImageTo !== st.worker) { msg.image = st.image.slice(0); st.sentImageTo = st.worker; }
  st.worker.postMessage(msg);
  if (!st.ready) status('Python ещё грузится, письмо начнётся сразу после…');
}

// ---------- вход картинки ----------
async function takeFile(file) {
  if (!file || !/^image\//.test(file.type || 'image/')) return;
  let bmp;
  try { bmp = await createImageBitmap(file); } catch (e) { status('<span class="err">не получилось открыть картинку</span>'); return; }
  const MAX = 1600, k = Math.min(1, MAX / Math.max(bmp.width, bmp.height));
  const c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(bmp.width * k)); c.height = Math.max(1, Math.round(bmp.height * k));
  c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height); bmp.close();
  const blob = await new Promise(r => c.toBlob(r, 'image/png'));
  st.image = await blob.arrayBuffer();
  st.imageId++; st.N = 'авто'; st.seed = newSeed();
  st.name = (file.name || 'pixoil').replace(/\.[^.]+$/, '') || 'pixoil';
  $('nOut').textContent = 'авто';
  setImg($('src'), st.image); $('scheme').removeAttribute('src');
  document.body.classList.add('has-image');
  view.width = 1; view.height = 1;
  run();
}

$('file').addEventListener('change', (e) => takeFile(e.target.files[0]));
$('sample').addEventListener('click', async () => {
  const r = await fetch('sample.png'); const b = await r.blob();
  takeFile(new File([b], 'pixoil-пример.png', { type: 'image/png' }));
});
const drop = $('drop');
['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', (e) => takeFile(e.dataTransfer.files[0]));
window.addEventListener('paste', (e) => {
  const it = [...(e.clipboardData?.items || [])].find(i => i.type.startsWith('image/'));
  if (it) takeFile(it.getAsFile());
});
// клик по пустому холсту — выбрать файл
drop.addEventListener('click', (e) => { if (!st.image && e.target === drop) $('file').click(); });

// ---------- ручки ----------
tIn.addEventListener('input', () => { $('tOut').textContent = (+tIn.value).toFixed(2); });
tIn.addEventListener('change', run);
nIn.addEventListener('input', () => { $('nOut').textContent = nIn.value; });
nIn.addEventListener('change', () => { st.N = +nIn.value; run(); });
sideIn.addEventListener('input', () => { $('sideOut').textContent = sideIn.value; });
sideIn.addEventListener('change', run);
$('dice').addEventListener('click', () => { st.seed = newSeed(); run(); });
$('save').addEventListener('click', () => {
  if (!st.lastPng) return;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([st.lastPng], { type: 'image/png' }));
  a.download = `${st.name}_pixoil_N${st.N}_t${(+tIn.value).toFixed(2)}_${st.seed}.png`;
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
});

makeWorker();
