// pixoil.art — счёт в отдельном потоке: Pyodide + раскладка + письмо + движок aibrush. Картинка не покидает браузер.
import { loadPyodide } from './pyodide/pyodide.mjs';

const V = new URL(import.meta.url).searchParams.get('v') || '';
let py = null, ключ = null, сторона = 0, работа = 0, карта_ид = null, натура_ключ = null;
const шлю = (m, t) => self.postMessage(m, t || []);

async function старт() {
  шлю({ type: 'stage', stage: 'pyodide' });
  py = await loadPyodide({ indexURL: new URL('./pyodide/', import.meta.url).href });
  шлю({ type: 'stage', stage: 'packages' });
  const [, пакет] = await Promise.all([
    py.loadPackage(['numpy', 'scipy', 'pillow'], { messageCallback: () => {} }),
    fetch('./pack.zip?v=' + V).then(r => { if (!r.ok) throw new Error('pack.zip ' + r.status); return r.arrayBuffer(); }),
  ]);
  шлю({ type: 'stage', stage: 'engine' });
  py.unpackArchive(new Uint8Array(пакет), 'zip', { extractDir: '/pix' });
  py.globals.set('_ход_js', (доля, n) => шлю({ type: 'xprog', frac: доля, n }));
  py.globals.set('_кадр_js', (png, n, всего) => {
    const b = png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength);
    шлю({ type: 'frame', png: b, n, total: всего }, [b]);
  });
  py.globals.set('_мысль_js', (стадия, проба, попытка, k, N, ходов) => шлю({ type: 'think', job: работа, stage: стадия, probe: проба, try: попытка, k, N, n: ходов }));      // смена 115: письмо одним маляром и запасной путь
  py.globals.set('_стадия_js', (имя, номер, png, плоско) => {
    const a = png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength), b = плоско.buffer.slice(плоско.byteOffset, плоско.byteOffset + плоско.byteLength);
    шлю({ type: 'stagepng', job: работа, name: имя, index: номер, png: a, flat: b }, [a, b]);
  });
  await py.runPythonAsync(`
import sys
sys.path.insert(0, '/pix')
import конвейер as К
from pyodide.ffi import to_js
К.импорт()
def _кадр(png, n, всего): _кадр_js(to_js(png), n, всего)
def _разложить(N, G, ид, красок, сторона):
    инфо, png = К.разложить('/tmp/вход', N, G, ид, красок or 'авто', сторона or 'авто')
    return to_js([to_js(инфо, dict_converter=__import__('js').Object.fromEntries), to_js(png)])
def _экспорт(k):
    инфо, png, плоско = К.экспорт(k, lambda доля, n: _ход_js(доля, n))
    return to_js([to_js(инфо, dict_converter=__import__('js').Object.fromEntries), to_js(png), to_js(плоско)])
def _писать(t, сид, сторона, каждые, краска, деталь, крупно, густо=None):
    инфо, png, плоско = К.писать(t, сид, _кадр, каждые=каждые, сторона=сторона, деталь=деталь, краска=краска, крупно=bool(крупно), густо=густо)
    return to_js([to_js(инфо, dict_converter=__import__('js').Object.fromEntries), to_js(png), to_js(плоско)])
def _смесь(a, b, k): return to_js(К.смесь_света(a.to_bytes(), b.to_bytes(), k))
def _масло_ответ(w, r, данные): К.масло_ответ(w, r.to_py() if hasattr(r, 'to_py') else None, данные if isinstance(данные, str) else данные.to_bytes())
def _масло_карта(): return to_js(К.масло_карта())
def _масло_вид(w, a, b): К.масло_вид(w, a.to_bytes(), b.to_bytes())
def _масло_крупно(k, n, сек):
    инфо, png, плоско = К.масло_крупно(k, n, сек)
    return to_js([to_js(инфо, dict_converter=__import__('js').Object.fromEntries), to_js(png), to_js(плоско)])
def _масло_итог(вышло):
    инфо, png, плоско = К.масло_итог(вышло)
    return to_js([to_js(инфо, dict_converter=__import__('js').Object.fromEntries), to_js(png), to_js(плоско)])
# «Умный художник», шаг 3а: новое письмо (только при включённой галочке)
import json as _json
def _умно_карта(npz, js): return _json.dumps(К.умно_карта(npz.to_bytes(), js.to_bytes()), ensure_ascii=False)
def _стадия(имя, номер, png, плоско): _стадия_js(имя, номер, to_js(png), to_js(плоско))
def _умно_писать(бюджет, сид, каждые, паспорт, до, опыт=''):
    К.умно_мысль(_мысль_js)      # смена 115: показ раздумья (обёртки ставятся один раз, картину не меняют)
    инфо, png, плоско = К.умно_писать(бюджет, сид, _кадр, _стадия, каждые=каждые, паспорт_=паспорт or 'собранный', до_стадии=до or None, опыт=опыт or None)
    return to_js([_json.dumps(инфо, ensure_ascii=False), to_js(png), to_js(плоско)])
def _умно_начать(бюджет, сид, K, паспорт, до, опыт=''):
    К.умно_мысль(_мысль_js)
    return К.умно_начать(бюджет, сид, K, паспорт or 'собранный', None, до or None, опыт or None)
def _умно_взгляд(w, b): К.умно_взгляд(w, b.to_bytes())
def _умно_вид(w, a, b): К.умно_вид(w, a.to_bytes(), b.to_bytes())
def _умно_снимок():
    png, плоско = К.умно_снимок(); return to_js([to_js(png), to_js(плоско)])
# смена 115: план считает свой поток (planner.js) — отдать ему План и принять обратно в конце; показ раздумья планировщика
def _умно_отдать():
    import pickle
    return to_js(pickle.dumps({k: v for k, v in К._умно.items() if k != 'г'}, protocol=pickle.HIGHEST_PROTOCOL))
def _умно_вернули(б):
    import pickle
    К._умно.update(pickle.loads(б.to_bytes()))
def _умно_итог(вышло):
    инфо, png, плоско = К.умно_итог(вышло)
    return to_js([_json.dumps(инфо, ensure_ascii=False), to_js(png), to_js(плоско)])
# смена 55: «натура» для шторки «фото / картина» — фото на холсте нового письма, ровно как цель письма (конвейер.умно_на_холст,
# out['цель']): та же раскладка, та же укладка. Только читает; зовётся лишь при галочке «умный художник».
def _натура():
    import os, numpy as np, раскладка
    п = os.path.join(К.ТУТ, 'анализ')
    if п not in sys.path: sys.path.insert(0, п)
    import карта as КР
    кадр = К.кадр_раскладки()
    rgb, альфа = раскладка.загрузить(К._вход); rgb = np.clip(np.asarray(rgb) + 0.5, 0, 255).astype(np.uint8)
    ув = КР.укладка_сайта(кадр['вход'], кадр['вход'], кадр['кадр'], кадр['фаза'], кадр['S'], кадр['сетка'], кадр['кл'], фигура=кадр['фигура'])
    ц = К._на_холст_картинку(rgb[..., :3], ув); h, w = ц.shape[:2]
    rgba = np.empty((h, w, 4), np.uint8); rgba[..., :3] = ц; rgba[..., 3] = 255
    return to_js([int(w), int(h), to_js(rgba.tobytes())])
`);
  шлю({ type: 'ready' });
}

// ---------- бригада маляров: письмо «масло» на нескольких ядрах ----------
// Каждый маляр — воркер painter.js со своим Pyodide; план и расклад — здесь (конвейер.масло_*). Итог бит в бит тот же,
// что у одного маляра: это тот же движок, просто полосы холста пишутся разом.
const маляры = [];
let ид = 0;
let запись = null;          // последнее письмо бригадой: шапка, окна, полосы и все сценарии — по ним экспорт крупнее
function маляр(w) {
  if (маляры[w]) return маляры[w];
  const в = new Worker(new URL('./painter.js?v=' + V, import.meta.url), { type: 'module' });
  const м = { в, ждут: new Map(), n: 0, на: null };
  м.готов = new Promise((да, нет) => { м.да = да; м.нет = нет; });
  в.onmessage = (ev) => {
    const d = ev.data;
    if (d.type === 'ready') м.да();
    else if (d.type === 'error') { const e = new Error(d.message); м.нет(e); for (const [, p] of м.ждут) p.нет(e); м.ждут.clear(); if (м.беда) м.беда(e); }
    else if (d.type === 'tile' || d.type === 'prog') { м.n = d.n; if (м.на) м.на(d); }
    else if (м.ждут.has(d.id)) { const p = м.ждут.get(d.id); м.ждут.delete(d.id); p.да(d); }
  };
  в.onerror = (e) => { const err = new Error('маляр ' + w + ': ' + String(e.message || e)); м.нет(err); for (const [, p] of м.ждут) p.нет(err); м.ждут.clear(); };
  м.спросить = (сообщение, передать) => new Promise((да, нет) => { const id = ++ид; м.ждут.set(id, { да, нет }); в.postMessage({ ...сообщение, id }, передать || []); });
  маляры[w] = м;
  return м;
}

// экспорт крупнее: те же маляры переигрывают те же сценарии на холстах в k раз больше (мазки те же, фактура настоящая);
// память делится между малярами — каждый держит только свою полосу
async function крупно_маслом(m) {
  const з = запись, k = m.k, K = з.K, t0 = performance.now();
  const бр = []; for (let w = 0; w < K; w++) бр.push(маляр(w));
  for (const м of бр) { м.n = 0; м.на = () => шлю({ type: 'xprog', frac: Math.min(0.99, бр.reduce((s, q) => s + q.n, 0) / Math.max(1, з['мазков'])), n: бр.reduce((s, q) => s + q.n, 0) }); }
  const каналы = []; for (let j = 0; j < K - 1; j++) каналы.push(new MessageChannel());
  await Promise.all(бр.map((м, w) => {
    const порты = [];
    if (w > 0) порты.push([w - 1, каналы[w - 1].port2]);
    if (w < K - 1) порты.push([w + 1, каналы[w].port1]);
    return м.спросить({ cmd: 'init', w, head: JSON.stringify({ ...з['шапка'], 'окно': з.окна[w], 'масштаб': k }), band: null, ports: порты }, порты.map(p => p[1]));
  }));
  const пустить = (сц, кисти) => Promise.all(бр.map((м, w) => (сц[w] && сц[w].length) ? м.спросить({ cmd: 'run', steps: сц[w], brushes: кисти }) : null));
  for (const [сц, кисти] of з['пачки']) {
    if (сц === 'карта') await Promise.all(бр.map(м => м.спросить({ cmd: 'map', buf: з['карта'].buf.slice(0), h: з['карта'].h, w: з['карта'].w })));   // карта красок детализации: маляр растянет её под свой масштаб
    else await пустить(сц, кисти);
  }
  await пустить(з['обмен'], null);
  const виды = await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'view', rect: з.полосы[w], surface: 'полуматовое' })));
  виды.forEach((d, w) => py.globals.get('_масло_вид')(w, new Uint8Array(d.lit), new Uint8Array(d.flat)));
  for (const м of бр) м.на = null;
  // холсты крупного размера малярам больше не нужны — отпустить память
  await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'init', w, head: JSON.stringify({ ...з['шапка'], 'окно': [0, 0, 8, 8] }), band: null, ports: [] })));
  return py.globals.get('_масло_крупно')(k, з['мазков'], (performance.now() - t0) / 1000);
}

async function писать_маслом(m, K, сторона_) {
  const К = py.globals.get('К');
  const нач = JSON.parse(К.масло_начать(m.t, m.seed, сторона_, K, 0.5, m.d || 0, m.p == null ? 0.6 : m.p, m.big !== false, m.pa == null ? null : m.pa));
  if (нач.K < 2) return null;                                  // холст в одну зону — пишет один маляр здесь
  K = нач.K;
  const бр = []; for (let w = 0; w < K; w++) бр.push(маляр(w));       // воркеры грузятся, пока здесь считается план
  let всего = 0, был = 0;
  const счёт = () => бр.reduce((s, м) => s + м.n, 0);
  for (const м of бр) {
    м.n = 0;
    м.на = (d) => {
      if (d.type === 'tile') шлю({ type: 'tile', job: m.job, rgba: d.rgba, tw: d.tw, th: d.th, at: d.at, n: счёт(), total: всего }, [d.rgba]);
      else if (performance.now() - был > 500) { был = performance.now(); шлю({ type: 'prog', job: m.job, n: счёт(), total: всего }); }
    };
  }
  let шаг = JSON.parse(К.масло_шаг());                         // первая пачка: подмалёвок и живопись
  всего = нач['всего'] || Math.round(шаг['мазков'] * 4.5) + 30;      // первая пачка — только подмалёвок; оценка всего — от плана
  await Promise.all(бр.map(м => м.готов));
  const { 'полосы': полосы, 'окна': окна } = JSON.parse(К.масло_полосы());
  const каналы = []; for (let j = 0; j < K - 1; j++) каналы.push(new MessageChannel());
  const кадр_шаг = Math.max(1, Math.ceil(Math.max(нач.шапка.W, нач.шапка.H) / 900));
  await Promise.all(бр.map((м, w) => {
    const порты = [];
    if (w > 0) порты.push([w - 1, каналы[w - 1].port2]);
    if (w < K - 1) порты.push([w + 1, каналы[w].port1]);
    return м.спросить({ cmd: 'init', w, head: JSON.stringify({ ...нач.шапка, 'окно': окна[w] }), band: полосы[w], frameStep: кадр_шаг, ports: порты }, порты.map(p => p[1]));
  }));
  запись = { 'шапка': нач.шапка, окна, полосы, K, 'пачки': [], 'мазков': 0 };
  const пустить = (сц, кисти) => Promise.all(бр.map((м, w) => (сц[w] && сц[w].length) ? м.спросить({ cmd: 'run', steps: сц[w], brushes: кисти }) : null));
  for (;;) {
    const кисти = JSON.stringify(шаг['кисти']);
    if (шаг['сценарии']) { await пустить(шаг['сценарии'], кисти); запись['пачки'].push([шаг['сценарии'], кисти]); }
    if (шаг['запрос'] === 'клетки') {
      const отв = await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'cells', rect: шаг['прямоугольники'][w] })));
      отв.forEach((d, w) => py.globals.get('_масло_ответ')(w, d.rect, new Uint8Array(d.buf)));
    } else if (шаг['запрос'] === 'плоско') {                     // детализация: планировщик сравнивает холст с картинкой
      const отв = await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'flat', rect: шаг['прямоугольники'][w] })));
      отв.forEach((d, w) => py.globals.get('_масло_ответ')(w, d.rect, new Uint8Array(d.buf)));
    } else if (шаг['запрос'] === 'карта') {                      // карта красок — каждому маляру (и в запись: для экспорта крупнее)
      const u = py.globals.get('_масло_карта')(); const buf = u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength);
      запись['карта'] = { buf, h: шаг['карта'][0], w: шаг['карта'][1] }; запись['пачки'].push(['карта', null]);
      await Promise.all(бр.map(м => м.спросить({ cmd: 'map', buf: buf.slice(0), h: шаг['карта'][0], w: шаг['карта'][1] })));
    } else if (шаг['запрос'] === 'дыры') {
      await пустить(шаг['обмен'], кисти);
      const отв = await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'holes', zones: шаг['зоны'][w], args: шаг['дыры'] })));
      отв.forEach((d, w) => py.globals.get('_масло_ответ')(w, undefined, d.json));
    }
    if (шаг['конец']) break;
    шаг = JSON.parse(К.масло_шаг());
    всего = Math.max(всего, Math.round(шаг['мазков'] * 1.05));
  }
  await пустить(шаг['обмен'], null);
  запись['обмен'] = шаг['обмен']; запись['мазков'] = счёт();
  const виды = await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'view', rect: шаг['полосы'][w], surface: 'полуматовое' })));
  let вышло = 0;
  виды.forEach((d, w) => { py.globals.get('_масло_вид')(w, new Uint8Array(d.lit), new Uint8Array(d.flat)); вышло += JSON.parse(d.info)['вышло'] || 0; });
  for (const м of бр) м.на = null;
  return py.globals.get('_масло_итог')(вышло);
}

// ---------- «Умный художник», шаг 3а: новое письмо бригадой ----------
// План и расклад — конвейер.умно_* (py/письмо/умный_план.py, умные_ядра.py). Маляр 0 держит весь холст и кладёт длинные
// ходы через несколько полос, остальные — свои полосы; на границе каждой стадии маляры сдают вид своих полос — снимок холста.
// Итог бит в бит тот же, что у одного маляра. Экспорт крупнее в новом режиме скрыт до шага 9 (запись = null).
// Смена 115 (жалоба Den 12.12): план считает свой поток — планировщик (planner.js); здесь только кладут пачки и снимают
// стадии. Пока маляры пишут стадию, планировщик уже считает следующую (холст ему нужен только на «просветы»), а его ход
// раздумья идёт на страницу. Не поднялся планировщик или включены «Опыты» — план считается здесь, как прежде.
let план_ = null;
function планировщик() {
  if (план_) return план_;
  const в = new Worker(new URL('./planner.js?v=' + V, import.meta.url), { type: 'module' });
  const п = { в, очередь: [], ждёт: null, беда: null, на: null };
  п.готов = new Promise((да, нет) => { п.да = да; п.нет = нет; }); п.готов.catch(() => {});
  const будить = () => { if (п.ждёт) { const f = п.ждёт; п.ждёт = null; f(); } };
  const упал = (e) => { п.беда = e; п.нет(e); будить(); };
  в.onmessage = (ev) => {
    const d = ev.data;
    if (d.type === 'ready') п.да();
    else if (d.type === 'think') { if (п.на) п.на(d); }
    else if (d.type === 'error') упал(new Error(d.message));
    else { п.очередь.push(d); будить(); }
  };
  в.onerror = (e) => упал(new Error('планировщик: ' + String(e.message || e)));
  п.взять = async () => { for (;;) { if (п.беда) throw п.беда; if (п.очередь.length) return п.очередь.shift(); await new Promise(r => { п.ждёт = r; }); } };
  план_ = п;
  return п;
}

async function писать_умно(m, K) {
  const К = py.globals.get('К'), ум = m.smart;
  const опыт = ум.opyt ? JSON.stringify(ум.opyt) : '';      // поиски: опыт под галочкой «Опыты» (py/поиски)
  const нач = JSON.parse(py.globals.get('_умно_начать')(ум.budget, m.seed, K, ум.passport || '', ум.stop || '', опыт));
  if (нач.K < 2) { К.умно_бросить(); return null; }           // холст в одну полосу — пишет один маляр здесь
  K = нач.K;
  const бр = []; for (let w = 0; w < K; w++) бр.push(маляр(w));
  // смена 115: планировщик — свой поток (опыты смотрят на холст запросом «взгляд» — им по-старому, здесь)
  const пл = опыт ? null : планировщик();
  if (пл) {
    пл.очередь.length = 0;
    пл.на = (d) => шлю({ type: 'think', job: m.job, stage: d.stage, probe: d.probe, try: d.try, k: d.k, N: d.N, n: d.n });
    const u = py.globals.get('_умно_отдать')(); const b = u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength);
    пл.в.postMessage({ cmd: 'plan', state: b }, [b]);
  }
  const следующий = пл ? async () => JSON.parse((await пл.взять()).step) : async () => JSON.parse(К.умно_шаг());
  let всего = нач['всего'], был = 0;
  const счёт = () => бр.reduce((s, м) => s + м.n, 0);
  for (const м of бр) {
    м.n = 0;
    м.на = (d) => {
      if (d.type === 'tile') шлю({ type: 'tile', job: m.job, rgba: d.rgba, tw: d.tw, th: d.th, at: d.at, n: счёт(), total: Math.max(всего, счёт()) }, [d.rgba]);
      else if (performance.now() - был > 500) { был = performance.now(); шлю({ type: 'prog', job: m.job, n: счёт(), total: Math.max(всего, счёт()) }); }
    };
  }
  let шаг = await следующий();
  await Promise.all(бр.map(м => м.готов));
  const полосы = нач['полосы'], окна = нач['окна'], весь = [0, 0, нач.шапка.W, нач.шапка.H];
  // каналы: соседи (поля у границ полос, малые швы) и каждый с маляром 0 (большие швы, пачка «один»)
  const порты = бр.map(() => []), пара = (a, b) => { const к = new MessageChannel(); порты[a].push([b, к.port1]); порты[b].push([a, к.port2]); };
  for (let j = 0; j < K - 1; j++) пара(j, j + 1);
  for (let w = 2; w < K; w++) пара(0, w);
  const кадр_шаг = Math.max(1, Math.ceil(Math.max(нач.шапка.W, нач.шапка.H) / 900));
  await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'init', w, head: JSON.stringify({ ...нач.шапка, 'окно': окна[w] }), band: полосы[w], frameStep: кадр_шаг, ports: порты[w] }, порты[w].map(p => p[1]))));
  const пустить = (сц, кисти, один) => Promise.all(бр.map((м, w) => (сц[w] && сц[w].length) ? м.спросить({ cmd: 'run', steps: сц[w], brushes: кисти, band: (один && w === 0) ? весь : null }) : null));
  for (;;) {
    const кисти = JSON.stringify(шаг['кисти']);
    if (шаг['сценарии']) await пустить(шаг['сценарии'], кисти, шаг['способ'] === 'один');
    if (шаг['запрос'] && шаг['обмен']) await пустить(шаг['обмен'], null, false);
    if (шаг['запрос'] === 'просветы') {
      const отв = await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'gaps', zones: шаг['зоны'][w], args: шаг['просветы'] })));
      if (пл) пл.в.postMessage({ cmd: 'answer', parts: отв.map(d => d.json) });
      else отв.forEach((d, w) => К.умно_ответ(w, d.json));
    } else if (шаг['запрос'] === 'взгляд') {            // поиски и стадия «лицо» (шаг 7б): смотрят на настоящий холст — полосы без света
      const пл_ = await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'flat', rect: полосы[w] })));
      if (пл) { const б = пл_.map(d => d.buf); пл.в.postMessage({ cmd: 'answer', flats: б }, б); }
      else пл_.forEach((d, w) => py.globals.get('_умно_взгляд')(w, new Uint8Array(d.buf)));
    } else if (шаг['запрос'] === 'стадия') {
      const виды = await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'view', rect: полосы[w], surface: 'полуматовое' })));
      виды.forEach((d, w) => py.globals.get('_умно_вид')(w, new Uint8Array(d.lit), new Uint8Array(d.flat)));
      const [png, плоско] = py.globals.get('_умно_снимок')();
      const a = png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength), b = плоско.buffer.slice(плоско.byteOffset, плоско.byteOffset + плоско.byteLength);
      шлю({ type: 'stagepng', job: m.job, name: шаг['стадия'], index: шаг['номер'], png: a, flat: b }, [a, b]);
    }
    if (шаг['конец']) break;
    шаг = await следующий();
  }
  if (пл) {                                              // план со сведениями стадий — назад, для итога
    const д = await пл.взять(); if (д.type !== 'end') throw new Error('планировщик: нет конца плана');
    py.globals.get('_умно_вернули')(new Uint8Array(д.state)); пл.на = null;
  }
  let вышло = 0;
  const св = await Promise.all(бр.map(м => м.спросить({ cmd: 'info' })));
  св.forEach(d => { вышло += JSON.parse(d.info)['вышло'] || 0; });
  for (const м of бр) м.на = null;
  // холсты малярам больше не нужны (маляр 0 держал весь холст) — отпустить память
  await Promise.all(бр.map((м, w) => м.спросить({ cmd: 'init', w, head: JSON.stringify({ ...нач.шапка, 'окно': [0, 0, 8, 8] }), band: null, ports: [] })));
  return py.globals.get('_умно_итог')(вышло);
}

// сколько маляров брать: по ядрам и памяти устройства (m.workers > 0 — сколько просил человек)
function сколько_маляров(m) {
  if (m.workers > 0) return Math.min(8, m.workers);
  const ядер = m.cores || 2, память = m.mem || 0;
  // телефоны и планшеты: Safari на iOS сбрасывает страницу уже на двух малярах (память вкладки), Android — по памяти
  if (m.mobile === 'ios') return 1;
  if (m.mobile === 'android') return память >= 8 && ядер >= 6 ? 2 : 1;
  let K = Math.max(1, Math.min(8, ядер - 1));
  if (ядер <= 2) K = 1;
  if (память && память <= 4) K = Math.min(K, 2);
  if (!память) K = Math.min(K, 4);                               // браузер памяти не говорит — осторожно
  return K;
}

const готов = старт().catch(e => { шлю({ type: 'error', where: 'init', message: String(e && e.message || e) }); throw e; });

self.onmessage = async (ev) => {
  const m = ev.data;
  if (m.cmd === 'export') {
    try {
      await готов;
      const [итог, png, плоско] = запись ? await крупно_маслом(m) : py.globals.get('_экспорт')(m.k);
      const b = png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength);
      const b2 = плоско.buffer.slice(плоско.byteOffset, плоско.byteOffset + плоско.byteLength);
      шлю({ type: 'xdone', job: m.job, info: итог, png: b, flat: b2 }, [b, b2]);
    } catch (e) {
      шлю({ type: 'error', where: 'export', job: m.job, message: String(e && e.message || e) });
    }
    return;
  }
  if (m.cmd === 'blend') {                                       // «Скачать PNG» при свете между 0 и 100 %: та же смесь, что на экране
    try {
      await готов;
      const u = py.globals.get('_смесь')(new Uint8Array(m.lit), new Uint8Array(m.flat), m.k);
      const b = u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength);
      шлю({ type: 'blend', job: m.job, k: m.k, png: b }, [b]);
    } catch (e) { шлю({ type: 'error', where: 'blend', job: m.job, message: String(e && e.message || e) }); }
    return;
  }
  if (m.cmd === 'suggest') {                                     // шаг 7б, «Предложить»: что можно не писать (убрать.предложить) — только по кнопке
    try {
      await готов;
      if (m.map) { py.globals.get('_умно_карта')(new Uint8Array(m.map.npz), new Uint8Array(m.map.json)); карта_ид = m.mapId; }
      шлю({ type: 'suggested', imageId: m.imageId, items: JSON.parse(py.globals.get('К').умно_предложить()) });
    } catch (e) { шлю({ type: 'suggested', imageId: m.imageId, items: [], message: String(e && e.message || e).slice(0, 300) }); }
    return;
  }
  if (m.cmd === 'ground') {                                      // смена 144: где в месте «оставить грунт» он и правда годится — показать на фото до письма
    try {
      await готов;
      if (m.map) { py.globals.get('_умно_карта')(new Uint8Array(m.map.npz), new Uint8Array(m.map.json)); карта_ид = m.mapId; }
      шлю({ type: 'ground', imageId: m.imageId, key: m.key, items: JSON.parse(py.globals.get('К').умно_грунт(m.budget, m.passport)) });
    } catch (e) { шлю({ type: 'ground', imageId: m.imageId, key: m.key, items: null, message: String(e && e.message || e).slice(0, 300) }); }
    return;
  }
  if (m.cmd !== 'run') return;
  try {
    await готов;
    const G = +m.G || 0;
    const кл = m.imageId + '|' + m.N + '|' + G + '|' + (m.paints || 0) + '|' + (m.side || 0);
    if (кл !== ключ) {
      if (m.image) py.FS.writeFile('/tmp/вход', new Uint8Array(m.image));
      шлю({ type: 'stage', stage: 'layout', job: m.job });
      const [инфо, png] = py.globals.get('_разложить')(m.N, G, m.imageId, m.paints || 0, m.side || 0);
      ключ = m.imageId + '|' + (m.N === 'авто' ? инфо.N : m.N) + '|' + G + '|' + (m.paints || 0) + '|' + (m.side || 0);
      сторона = инфо['сторона'];
      const b = png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength);
      шлю({ type: 'layout', job: m.job, info: инфо, png: b }, [b]);
    }
    // смена 55: при галочке «умный художник» страница просит «натуру» (фото на холсте письма) — один раз на раскладку
    if (m.natura && натура_ключ !== ключ) {
      натура_ключ = ключ;
      try {      // сбой шторки не должен ронять письмо (справочник смены 55, ekspert/otvet_1.md)
        const [w, h, u] = py.globals.get('_натура')();
        const b = u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength);
        шлю({ type: 'natura', key: m.imageId, w, h, rgba: b }, [b]);
      } catch (e) { шлю({ type: 'note', job: m.job, message: 'натура: ' + String(e && e.message || e).slice(0, 300) }); }
    }
    if (!m.paint) return;
    шлю({ type: 'stage', stage: 'paint', job: m.job });
    const сторона_ = сторона || m.side || 1280;
    let ответ = null; const K = сколько_маляров(m); запись = null; работа = m.job;
    if (m.smart) {                                               // галочка «Умный художник»: новое письмо по карте областей
      if (m.smart.map) { py.globals.get('_умно_карта')(new Uint8Array(m.smart.map.npz), new Uint8Array(m.smart.map.json)); карта_ид = m.smart.mapId; }
      else if (карта_ид !== m.smart.mapId) throw new Error('умный художник: нет карты областей');
      let отв = null;
      if (K > 1) {
        try { отв = await писать_умно(m, K); }
        catch (e) {
          if (!/маляр|планировщик/.test(String(e && e.message))) throw e;
          шлю({ type: 'note', job: m.job, message: String(e && e.message || e) });
          for (const м of маляры) if (м) м.в.terminate(); маляры.length = 0; py.globals.get('К').умно_бросить();
          if (план_) { план_.в.terminate(); план_ = null; }      // смена 115: планировщик тоже заново
        }
      }
      const [итог, png, плоско] = отв || py.globals.get('_умно_писать')(m.smart.budget, m.seed, m.every || 10, m.smart.passport || '', m.smart.stop || '', m.smart.opyt ? JSON.stringify(m.smart.opyt) : '');
      const b = png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength);
      const b2 = плоско.buffer.slice(плоско.byteOffset, плоско.byteOffset + плоско.byteLength);
      шлю({ type: 'done', job: m.job, info: JSON.parse(итог), png: b, flat: b2 }, [b, b2]);
      return;
    }
    if (K > 1 && py.globals.get('К').режим_письма(сторона_, m.d || 0) === 'масло') {
      try { ответ = await писать_маслом(m, K, сторона_); }
      catch (e) {
        if (!/маляр/.test(String(e && e.message))) throw e;
        шлю({ type: 'note', job: m.job, message: String(e && e.message || e) });
        запись = null;      // маляры не поднялись — пишем одним, здесь
        for (const м of маляры) if (м) м.в.terminate(); маляры.length = 0;
      }
    }
    const [итог, png, плоско] = ответ || py.globals.get('_писать')(m.t, m.seed, сторона_, m.every || 10, m.p == null ? 0.6 : m.p, m.d || 0, m.big !== false, m.pa == null ? null : m.pa);
    const b = png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength);
    const b2 = плоско.buffer.slice(плоско.byteOffset, плоско.byteOffset + плоско.byteLength);
    шлю({ type: 'done', job: m.job, info: итог, png: b, flat: b2 }, [b, b2]);
  } catch (e) {
    шлю({ type: 'error', where: 'run', job: m.job, message: String(e && e.message || e) });
  }
};
