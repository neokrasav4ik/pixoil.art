// pixoil.art — маляр: воркер со своим Pyodide и движком aibrush, кладёт готовые команды мазков на свою полосу холста.
// Маляров несколько (по числу ядер): план и расклад делает worker.js, соседние маляры обмениваются полями слоёв у границы
// полос напрямую (MessagePort). Итог — бит в бит как у одного маляра (py/письмо/ядра_веб.py).
import { loadPyodide } from './pyodide/pyodide.mjs';

const V = new URL(import.meta.url).searchParams.get('v') || '';
let py = null, я = -1, полоса = null, шаг_кадра = 2, мазков = 0, был_кадр = 0;
const порты = {};                 // номер соседа → MessagePort
const запас = new Map();          // метка → поля слоёв от соседа (Uint8Array)
let разбудить = null;             // ждущий сообщения от соседа
const шлю = (m, t) => self.postMessage(m, t || []);
const ф = {};                     // функции Python

async function старт() {
  py = await loadPyodide({ indexURL: new URL('./pyodide/', import.meta.url).href });
  const [, пакет] = await Promise.all([
    py.loadPackage(['numpy', 'scipy', 'pillow'], { messageCallback: () => {} }),
    fetch('./pack.zip?v=' + V).then(r => { if (!r.ok) throw new Error('pack.zip ' + r.status); return r.arrayBuffer(); }),
  ]);
  py.unpackArchive(new Uint8Array(пакет), 'zip', { extractDir: '/pix' });
  await py.runPythonAsync(`
import sys, os
os.environ['AIBRUSH'] = '/pix/aibrush/движок'
sys.path.insert(0, '/pix/письмо')
import маляр as М
from pyodide.ffi import to_js
def _взять(x0, y0, x1, y1): return to_js(М.в_взять(x0, y0, x1, y1))
def _вписать(б): М.в_вписать(б.to_bytes())
def _клетки(a, b, c, d): return to_js(М.в_клетки(a, b, c, d))
def _вид(a, b, c, d, п): return to_js(М.в_вид(a, b, c, d, п))
def _плоско(a, b, c, d): return to_js(М.в_плоско(a, b, c, d))
def _карта(б, h, w): М.в_карта(б.to_bytes(), h, w)
def _кадр(a, b, c, d, шаг):
    б, w, h = М.в_кадр(a, b, c, d, шаг); return to_js([to_js(б), w, h])
`);
  for (const имя of ['_взять', '_вписать', '_клетки', '_вид', '_плоско', '_кадр', '_карта', 'М']) ф[имя] = py.globals.get(имя);
}
const готов = старт().then(() => шлю({ type: 'ready' })).catch(e => { шлю({ type: 'error', message: 'маляр: ' + String(e && e.message || e) }); throw e; });

const буфер = (u) => u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength);
function сосед(w, порт) {
  порты[w] = порт;
  порт.onmessage = (ev) => { запас.set(ev.data.tag, new Uint8Array(ev.data.buf)); if (разбудить) { const f = разбудить; разбудить = null; f(); } };
}
const сообщение = () => new Promise(r => { разбудить = r; });
const передышка = () => new Promise(r => setTimeout(r, 0));          // дать прийти сообщениям соседей

function дать(кому, R, метка) {
  const b = буфер(ф._взять(R[0], R[1], R[2], R[3]));
  порты[кому].postMessage({ tag: метка, buf: b }, [b]);
}
function вписать(метка) { ф._вписать(запас.get(метка)); запас.delete(метка); }
function положить(команды, кисти) {
  ф.М.в_положить(JSON.stringify(команды), кисти || undefined);
  мазков += команды.length;
  const t = performance.now();
  if (t - был_кадр > 1500 && полоса) {
    const [b, w, h] = ф._кадр(полоса[0], полоса[1], полоса[2], полоса[3], шаг_кадра);
    const buf = буфер(b);
    шлю({ type: 'tile', w: я, n: мазков, rgba: buf, tw: w, th: h, at: полоса }, [buf]);
    был_кадр = performance.now();
  } else шлю({ type: 'prog', w: я, n: мазков });
}

// сценарий: шаги ['м', команды] | ['дать', кому, R, метка] | ['ждать', метка] | ['шов', метка, команды, кому, R, обратно, до]
async function сценарий(шаги, кисти) {
  const отложено = [];
  const шов = (ш) => { вписать(ш[1]); положить(ш[2], кисти); дать(ш[3], ш[4], ш[5]); };
  const пока = async (условие) => {          // ждать сообщений соседей, по ходу класть отложенные швы, чьи поля пришли
    for (;;) {
      for (const ш of [...отложено]) if (запас.has(ш[1])) { отложено.splice(отложено.indexOf(ш), 1); шов(ш); }
      if (условие()) return;
      await сообщение();
    }
  };
  for (let i = 0; i < шаги.length; i++) {
    const ш = шаги[i];
    await передышка();
    await пока(() => !отложено.some(о => о[6] <= i));
    if (ш[0] === 'м') положить(ш[1], кисти);
    else if (ш[0] === 'дать') дать(ш[1], ш[2], ш[3]);
    else if (ш[0] === 'ждать') { await пока(() => запас.has(ш[1])); вписать(ш[1]); }
    else if (запас.has(ш[1])) шов(ш);
    else отложено.push(ш);
  }
  await пока(() => !отложено.length);
}

self.onmessage = async (ev) => {
  const m = ev.data;
  try {
    await готов;
    if (m.cmd === 'init') {
      я = m.w; полоса = m.band; шаг_кадра = m.frameStep || 2; мазков = 0; был_кадр = performance.now(); запас.clear();
      for (const [w, порт] of m.ports || []) сосед(w, порт);
      ф.М.в_начать(m.head);
      шлю({ type: 'inited', id: m.id });
    } else if (m.cmd === 'run') {
      const своя = полоса;
      if (m.band) полоса = m.band;              // умный художник, пачка «один»: маляр 0 пишет по всему холсту — кадры во весь холст
      try { await сценарий(m.steps, m.brushes); } finally { полоса = своя; }
      шлю({ type: 'ran', id: m.id, n: мазков });
    } else if (m.cmd === 'info') {
      шлю({ type: 'info', id: m.id, info: ф.М.в_сведения() });
    } else if (m.cmd === 'cells') {
      const r = m.rect, b = буфер(ф._клетки(r[0], r[1], r[2], r[3]));
      шлю({ type: 'cells', id: m.id, rect: r, buf: b }, [b]);
    } else if (m.cmd === 'flat') {
      const r = m.rect, b = буфер(ф._плоско(r[0], r[1], r[2], r[3]));
      шлю({ type: 'flat', id: m.id, rect: r, buf: b }, [b]);
    } else if (m.cmd === 'map') {
      ф._карта(new Uint8Array(m.buf), m.h, m.w);
      шлю({ type: 'mapped', id: m.id });
    } else if (m.cmd === 'holes') {
      шлю({ type: 'holes', id: m.id, json: ф.М.в_дыры(JSON.stringify(m.zones), m.args[0], m.args[1], m.args[2]) });
    } else if (m.cmd === 'gaps') {            // умный художник: просветы до грунта по ячейкам холста
      шлю({ type: 'gaps', id: m.id, json: ф.М.в_просветы(JSON.stringify(m.zones), m.args[0], m.args[1], m.args[2]) });
    } else if (m.cmd === 'view') {
      const r = m.rect;
      const a = буфер(ф._вид(r[0], r[1], r[2], r[3], m.surface || undefined));
      const b = буфер(ф._плоско(r[0], r[1], r[2], r[3]));
      шлю({ type: 'view', id: m.id, lit: a, flat: b, info: ф.М.в_сведения() }, [a, b]);
    }
  } catch (e) {
    шлю({ type: 'error', id: m.id, message: 'маляр ' + я + ': ' + String(e && e.message || e) });
  }
};
