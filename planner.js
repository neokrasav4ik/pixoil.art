// pixoil.art — планировщик «умного художника» в своём потоке (смена 115, жалоба Den 12.12: после «масс» картина замирала на
// минуты). Прежде план следующей стадии считал worker.js, и маляры всё это время стояли: стадия «формы» считается целиком
// до первого мазка, с пробными подгонками кисти. Теперь worker.js строит План как прежде и отдаёт его сюда (pickle); здесь
// гонится тот же `конвейер.умно_шаг` — те же пачки в том же порядке, картина бит в бит та же. Ответа ждём только на
// «просветы» и «взгляд» (холст маляров; «взгляд» — шаг 7б, стадия «лицо»); на «стадию» план не ждёт и считает дальше, пока маляры пишут прошлую стадию. Ход раздумья
// (стадия, попытка, пятно k из N) уходит в worker.js, оттуда — на страницу.
import { loadPyodide } from './pyodide/pyodide.mjs';

const V = new URL(import.meta.url).searchParams.get('v') || '';
let py = null, ответ = null, ждёт = null;
const шлю = (m, t) => self.postMessage(m, t || []);

async function старт() {
  py = await loadPyodide({ indexURL: new URL('./pyodide/', import.meta.url).href });
  const [, пакет] = await Promise.all([
    py.loadPackage(['numpy', 'scipy', 'pillow'], { messageCallback: () => {} }),
    fetch('./pack.zip?v=' + V).then(r => { if (!r.ok) throw new Error('pack.zip ' + r.status); return r.arrayBuffer(); }),
  ]);
  py.unpackArchive(new Uint8Array(пакет), 'zip', { extractDir: '/pix' });
  py.globals.set('_мысль_js', (стадия, проба, попытка, k, N, ходов) => шлю({ type: 'think', stage: стадия, probe: проба, try: попытка, k, N, n: ходов }));
  await py.runPythonAsync(`
import sys, pickle
sys.path.insert(0, '/pix')
import конвейер as К
if '/pix/анализ' not in sys.path: sys.path.insert(0, '/pix/анализ')      # уровни.py берёт карта.py (справочник 115, otvet_1 В2)
import умный_план, умные_ядра      # noqa: F401 — классы плана для pickle
def _принять(б):
    с = pickle.loads(б.to_bytes()); с['г'] = с['п'].писать(); К._умно = с
    К.умно_мысль(_мысль_js)
def _взгляд(w, б):          # шаг 7б (смена 131): стадия «лицо» смотрит на настоящий холст — полоса маляра w без света
    К.умно_взгляд(w, б.to_bytes())
def _вернуть():
    from pyodide.ffi import to_js
    с = К._умно; б = pickle.dumps(dict(п=К.ИтогПлана(с['п']), расклад=с['расклад'], пачка=с['пачка']), protocol=pickle.HIGHEST_PROTOCOL); К._умно = None; К.умно_мысль(None)
    return to_js(б)      # назад — только сведения для итога (сам план ≈ 130 МБ)
`);
}
const готов = старт().then(() => шлю({ type: 'ready' })).catch(e => { шлю({ type: 'error', message: 'планировщик: ' + String(e && e.message || e) }); throw e; });

// ответ worker.js на «просветы»: части маляров по номерам
const дождаться = () => new Promise(r => { if (ответ) { const a = ответ; ответ = null; r(a); } else ждёт = r; });

self.onmessage = async (ev) => {
  const m = ev.data;
  if (m.cmd === 'answer') { if (ждёт) { const f = ждёт; ждёт = null; f(m); } else ответ = m; return; }
  if (m.cmd !== 'plan') return;
  try {
    await готов;
    const К = py.globals.get('К');
    py.globals.get('_принять')(new Uint8Array(m.state));
    for (;;) {
      const шаг = К.умно_шаг(), о = JSON.parse(шаг), конец = о['конец'], запрос = о['запрос'];      // строку JSON worker.js разбирает сам
      шлю({ type: 'batch', step: шаг });
      if (конец) break;
      if (запрос === 'просветы') {
        const a = await дождаться();
        a.parts.forEach((д, w) => К.умно_ответ(w, д));
      } else if (запрос === 'взгляд') {          // шаг 7б (смена 131): стадия смотрит на настоящий холст — ждём полосы маляров
        const a = await дождаться();
        a.flats.forEach((д, w) => py.globals.get('_взгляд')(w, new Uint8Array(д)));
      }
    }
    const u = py.globals.get('_вернуть')(); const b = u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength);
    шлю({ type: 'end', state: b }, [b]);
  } catch (e) {
    шлю({ type: 'error', message: 'планировщик: ' + String(e && e.message || e) });
  }
};
