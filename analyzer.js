// pixoil.art — «Умный художник (эксперимент)», шаг 2: анализ картинки в своём потоке. Картинка не покидает браузер.
// Сети считает onnxruntime-web (wasm, один поток); вход сетей и сборку карты делает Python в Pyodide тем же кодом,
// что и стенд (py/анализ). Поток создаётся только при включённой галочке; веса сетей качаются по требованию
// и остаются в хранилище браузера (Cache Storage), второй заход их не качает.
import { loadPyodide } from './pyodide/pyodide.mjs';

const V = new URL(import.meta.url).searchParams.get('v') || '';
const КЭШ = 'pixoil-seti-1';                // сменить имя, если поменяются файлы сетей или исполнителя
// [имя сети, файл, байт] — байты нужны полосе хода до ответа сервера
const СЕТИ = [['глубина', 'da2s_h.onnx', 49610378], ['человек', 'selfie_h.onnx', 8347399], ['сцена', 'ade_mnv2.onnx', 9196091], ['предмет', 'u2netp_h.onnx', 2335825]];
const ИСПОЛНИТЕЛЬ = ['ort/ort-wasm-simd-threaded.wasm', 14848852];
const ВСЕГО = СЕТИ.reduce((s, c) => s + c[2], 0) + ИСПОЛНИТЕЛЬ[1];
const шлю = (m, t) => self.postMessage(m, t || []);
let py = null, ort = null, А = null, скачано = 0, из_сети = 0;

// большой файл: из хранилища браузера, иначе по сети с полосой хода — и в хранилище
async function файл(путь, байт, job) {
  const url = new URL('./' + путь, import.meta.url).href;
  let хран = null;
  try { хран = await caches.open(КЭШ); const r = await хран.match(url); if (r) { скачано += байт; return new Uint8Array(await r.arrayBuffer()); } } catch (e) { хран = null; }
  const r = await fetch(url);
  if (!r.ok) throw new Error('веса: ' + путь + ' ' + r.status);
  const всего = +r.headers.get('content-length') || байт, куски = []; let есть = 0;
  if (r.body && r.body.getReader) {
    const чит = r.body.getReader();
    for (;;) { const { done, value } = await чит.read(); if (done) break; куски.push(value); есть += value.length; шлю({ type: 'astage', job, stage: 'weights', frac: Math.min(1, (скачано + есть * байт / всего) / ВСЕГО), mb: Math.round(ВСЕГО / 1e6) }); }
  } else { const b = new Uint8Array(await r.arrayBuffer()); куски.push(b); есть = b.length; }
  const буф = new Uint8Array(есть); let к = 0; for (const c of куски) { буф.set(c, к); к += c.length; }
  скачано += байт; из_сети += есть;
  if (хран) { try { await хран.put(url, new Response(буф.slice(0), { headers: { 'content-type': 'application/octet-stream', 'content-length': String(есть) } })); } catch (e) { /* хранилище переполнено — работаем без него */ } }
  return буф;
}

async function старт(job) {
  шлю({ type: 'astage', job, stage: 'python' });
  py = await loadPyodide({ indexURL: new URL('./pyodide/', import.meta.url).href });
  const [, пакет] = await Promise.all([
    py.loadPackage(['numpy', 'scipy', 'pillow'], { messageCallback: () => {} }),
    fetch('./pack.zip?v=' + V).then(r => { if (!r.ok) throw new Error('pack.zip ' + r.status); return r.arrayBuffer(); }),
  ]);
  py.unpackArchive(new Uint8Array(пакет), 'zip', { extractDir: '/pix' });
  await py.runPythonAsync(`
import sys
sys.path.insert(0, '/pix/письмо'); sys.path.insert(0, '/pix/анализ'); sys.path.insert(0, '/pix/раскладка')
import анализ as А
from pyodide.ffi import to_js
import json as _json
def _открыть(данные, запас): return _json.dumps(А.открыть(данные.to_bytes(), None if запас is None else запас.to_bytes()), ensure_ascii=False)
def _открыть_точки(данные, w, h): return _json.dumps(А.открыть_точки(данные.to_bytes(), w, h), ensure_ascii=False)
def _вход(имя):
    б, размеры, вид = А.вход_сети(имя); return to_js([to_js(б), to_js(размеры), вид])
def _принять(имя, данные, размеры): А.принять(имя, данные.to_bytes(), размеры.to_py())
def _собрать(): return _json.dumps(А.собрать(), ensure_ascii=False)
def _слой(имя, ширина): return to_js(А.слой_png(имя, ширина))
def _малые(ширина):
    б, w, h = А.области_малые(ширина); return to_js([to_js(б), w, h])
def _карта():
    a, b = А.карта_байтами(); return to_js([to_js(a), to_js(b)])
def _сырьё(): return to_js(А.сырьё_байтами())
def _есть(): return А.есть()
def _плитка_нужна(имя): return to_js(А.плитки_нужны(имя))
def _плитка_вход(имя, i):
    б, размеры = А.плитка_вход(имя, i); return to_js([to_js(б), to_js(размеры)])
def _плитка_принять(имя, i, ответы, размеры): А.плитка_принять(имя, i, [a.to_bytes() for a in ответы], размеры.to_py())
def _предложить(npz, js, бюджет): return _json.dumps(А.предложить(None if npz is None else npz.to_bytes(), None if js is None else js.to_bytes(), бюджет), ensure_ascii=False)
`);
  А = (имя) => py.globals.get(имя);
}

async function исполнитель(job) {
  if (ort) return;
  const wasm = await файл(ИСПОЛНИТЕЛЬ[0], ИСПОЛНИТЕЛЬ[1], job);
  ort = await import('./ort/ort.wasm.min.mjs');
  ort.env.wasm.numThreads = 1; ort.env.wasm.proxy = false;
  ort.env.wasm.wasmPaths = new URL('./ort/', import.meta.url).href;
  ort.env.wasm.wasmBinary = wasm.buffer;
}

const копия = (u) => u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength);
const СЛОИ = ['области', 'крупные', 'план', 'массы', 'уверенность', 'направления', 'нейтрально'];      // смена 70: слоя «главное» на странице нет

function слои_и_карта(job, инфо, какие) {
  const слои = {}, передать = [];
  for (const имя of какие) { const b = копия(А('_слой')(имя, 1280)); слои[имя] = b; передать.push(b); }
  const [мб, mw, mh] = А('_малые')(640); const малые = копия(мб); передать.push(малые);
  const [npz, js] = А('_карта')(); const к1 = копия(npz), к2 = копия(js); передать.push(к1, к2);
  шлю({ type: 'amap', job, info: инфо, layers: слои, ids: { buf: малые, w: mw, h: mh }, map: { npz: к1, json: к2 } }, передать);
}

// картинка — в Python анализа
async function открыть(m) {
  try {                                        // файл раскодирует браузер (тот же раскодировщик, что у письма); уменьшает картинку PIL
    const bmp = await createImageBitmap(new Blob([m.image]));
    const k = Math.min(1, 8192 / Math.max(bmp.width, bmp.height)), w = Math.max(1, Math.round(bmp.width * k)), h = Math.max(1, Math.round(bmp.height * k));
    const cv = new OffscreenCanvas(w, h), cx = cv.getContext('2d', { willReadFrequently: true });
    cx.drawImage(bmp, 0, 0, w, h); bmp.close();
    const px = cx.getImageData(0, 0, w, h).data;
    return JSON.parse(А('_открыть_точки')(new Uint8Array(px.buffer, px.byteOffset, px.byteLength), w, h));
  } catch (e) {                                // нет OffscreenCanvas или файл не раскодировался: читает PIL (карта может слегка отличаться)
    return JSON.parse(А('_открыть')(new Uint8Array(m.image), m.fallback ? new Uint8Array(m.fallback) : null));
  }
}

let готов = null;
async function анализ(m) {
  const job = m.job, t0 = performance.now(), T = {};
  скачано = 0; из_сети = 0;
  if (!готов) готов = старт(job);
  await готов; T['python'] = performance.now() - t0;
  шлю({ type: 'astage', job, stage: 'open' });
  let t = performance.now();
  const откр = await открыть(m);
  T['open'] = performance.now() - t;
  t = performance.now(); await исполнитель(job);
  for (const [имя, путь, байт] of СЕТИ) {
    const веса = await файл('seti/' + путь, байт, job);
    шлю({ type: 'astage', job, stage: 'net', net: имя, frac: СЕТИ.findIndex(c => c[0] === имя) / СЕТИ.length });
    const t1 = performance.now();
    const [бвх, размеры, вид] = А('_вход')(имя);
    const вх = new Float32Array(копия(бвх));
    const с = await ort.InferenceSession.create(веса, { executionProviders: ['wasm'], graphOptimizationLevel: 'all' });
    const r = await с.run({ [с.inputNames[0]]: new ort.Tensor('float32', вх, Array.from(размеры)) });
    const y = r[с.outputNames[0]];
    А('_принять')(имя, new Uint8Array(y.data.buffer, y.data.byteOffset, y.data.byteLength), Array.from(y.dims));
    await с.release();                       // память сети отдаётся сразу: сети идут по очереди
    T['net_' + имя] = performance.now() - t1;
  }
  T['nets'] = performance.now() - t;
  шлю({ type: 'astage', job, stage: 'faces', frac: 1 });
  py.runPython('А.найти_лица()');
  шлю({ type: 'astage', job, stage: 'map' });
  t = performance.now(); const инфо = JSON.parse(А('_собрать')()); T['map'] = performance.now() - t;
  t = performance.now();
  инфо.T = T; инфо.net_bytes = из_сети; инфо.open = откр;
  if (m.debug) { const b = копия(А('_сырьё')()); шлю({ type: 'araw', job, raw: b }, [b]); }      // сверка со стендом: ответы сетей и картинка карты
  слои_и_карта(job, инфо, СЛОИ);
  T['layers'] = performance.now() - t; T['total'] = performance.now() - t0;
  try { T['heap_mb'] = Math.round(py._module.HEAPU8.length / 1e6) * 1000; } catch (e) { /* замер кучи Python: необязателен */ }
  шлю({ type: 'atime', job, T, net_bytes: из_сети });
}

// «Что не писать?» (шаг 7б): только по кнопке. Сети смотрят ещё раз, на четыре плитки кадра крупнее, а из сети глубины берётся и то,
// что у неё внутри, — вид каждого кусочка (DINOv2, выход slice_7). Веса те же: в файле onnx повторное поле graph сливается с
// первым, поэтому дописка в конец байтов просто называет ещё один выход. Анализ картинки этого не касается.
const ВИД = 'slice_7';
function дописатьВыход(веса, имя) {
  const с = new TextEncoder().encode(имя), выход = [10, с.length, ...с, 18, 4, 10, 2, 8, 1], граф = [98, выход.length, ...выход];      // всё короче 128 байт: длина — один байт
  const o = new Uint8Array(веса.length + граф.length + 2); o.set(веса); o.set([58, граф.length, ...граф], веса.length); return o;
}
async function предложить(m) {
  const t0 = performance.now(); if (!готов) готов = старт(-1); await готов;
  if (!А('_есть')()) await открыть(m);                                    // после письма поток анализа новый: картинку открыть заново
  await исполнитель(-1);
  const план = СЕТИ.map(([имя, путь, байт]) => [имя, путь, байт, Array.from(А('_плитка_нужна')(имя))]).filter(q => q[3].length);
  const ВЕС = { 'глубина': 10, 'сцена': 2, 'человек': 1, 'предмет': 1 }, всего = план.reduce((a, q) => a + q[3].length * ВЕС[q[0]], 0) + 12; let есть = 0;
  for (const [имя, путь, байт, плитки] of план) {
    let веса = await файл('seti/' + путь, байт, -1); if (имя === 'глубина') веса = дописатьВыход(веса, ВИД);
    const с = await ort.InferenceSession.create(веса, { executionProviders: ['wasm'], graphOptimizationLevel: 'all' });
    for (const i of плитки) {
      const [бвх, размеры] = А('_плитка_вход')(имя, i), r = await с.run({ [с.inputNames[0]]: new ort.Tensor('float32', new Float32Array(копия(бвх)), Array.from(размеры)) });
      const ys = [r[с.outputNames[0]]]; if (имя === 'глубина') ys.push(r[ВИД]);
      А('_плитка_принять')(имя, i, ys.map(y => new Uint8Array(y.data.buffer, y.data.byteOffset, y.data.byteLength)), ys.map(y => Array.from(y.dims)));
      есть += ВЕС[имя]; шлю({ type: 'sstage', imageId: m.imageId, frac: есть / всего });
    }
    await с.release();
  }
  const t1 = performance.now(), items = JSON.parse(А('_предложить')(m.map ? new Uint8Array(m.map.npz) : null, m.map ? new Uint8Array(m.map.json) : null, m.budget || 300));
  шлю({ type: 'suggested', imageId: m.imageId, items, T: { nets: t1 - t0, find: performance.now() - t1 } });
}

let очередь = Promise.resolve();
self.onmessage = (ev) => {
  const m = ev.data;
  очередь = очередь.then(async () => {
    try {
      if (m.cmd === 'analyze') await анализ(m);
      if (m.cmd === 'suggest') await предложить(m);
    } catch (e) {
      if (m.cmd === 'suggest') { шлю({ type: 'suggested', imageId: m.imageId, items: [], message: String(e && e.message || e).slice(0, 300) }); return; }
      шлю({ type: 'aerror', job: m.job, message: String(e && e.message || e) });
    }
  });
};
