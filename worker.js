// pixoil.art — счёт в отдельном потоке: Pyodide + раскладка + письмо + движок aibrush. Картинка не покидает браузер.
import { loadPyodide } from './pyodide/pyodide.mjs';

const V = new URL(import.meta.url).searchParams.get('v') || '';
let py = null, ключ = null, сторона = 0;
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
def _писать(t, сид, сторона, каждые):
    инфо, png, плоско = К.писать(t, сид, _кадр, каждые=каждые, сторона=сторона)
    return to_js([to_js(инфо, dict_converter=__import__('js').Object.fromEntries), to_js(png), to_js(плоско)])
`);
  шлю({ type: 'ready' });
}

const готов = старт().catch(e => { шлю({ type: 'error', where: 'init', message: String(e && e.message || e) }); throw e; });

self.onmessage = async (ev) => {
  const m = ev.data;
  if (m.cmd === 'export') {
    try {
      await готов;
      const [итог, png, плоско] = py.globals.get('_экспорт')(m.k);
      const b = png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength);
      const b2 = плоско.buffer.slice(плоско.byteOffset, плоско.byteOffset + плоско.byteLength);
      шлю({ type: 'xdone', job: m.job, info: итог, png: b, flat: b2 }, [b, b2]);
    } catch (e) {
      шлю({ type: 'error', where: 'export', job: m.job, message: String(e && e.message || e) });
    }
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
    if (!m.paint) return;
    шлю({ type: 'stage', stage: 'paint', job: m.job });
    const [итог, png, плоско] = py.globals.get('_писать')(m.t, m.seed, сторона || m.side || 1280, m.every || 10);
    const b = png.buffer.slice(png.byteOffset, png.byteOffset + png.byteLength);
    const b2 = плоско.buffer.slice(плоско.byteOffset, плоско.byteOffset + плоско.byteLength);
    шлю({ type: 'done', job: m.job, info: итог, png: b, flat: b2 }, [b, b2]);
  } catch (e) {
    шлю({ type: 'error', where: 'run', job: m.job, message: String(e && e.message || e) });
  }
};
