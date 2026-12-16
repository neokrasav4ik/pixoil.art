// pixoil.art — «Участки» умного художника (шаг 7б: Ф12 маска приёма, Ф7 убрать предмет). Человек выделяет место поверх фото —
// кистью, ластиком или щелчком по области анализа — и говорит, КАК оно написано: край, фактура, ход мазка, «оставить
// грунт», «убрать». Сколько мазков и какой кистью, участок не решает: это от формы (план v3, правило 9). Здесь только
// выделение и список; письмо начинается лишь по «Писать», участки уходят ему вместе с рецептом (smart.js, spPassport).
// Маска — сетка в долях кадра фото, длинная сторона 512; письму — длинами серий 0/1 построчно, начиная с нулей.
const $ = (id) => document.getElementById(id);
const СТОРОНА = 512, ЦВЕТА = ['#ff8a3d', '#35b6ff', '#ffd23d', '#7be06a', '#d58bff', '#ff6f91', '#4fe0c8'];
// приёмы и их положения: значение → [ru, en]; среднее положение края и фактуры — «как у художника» (участок ничего не меняет)
const ПРИЁМЫ = {
  'край': [[-1, 'мягкий', 'soft'], [-0.5, 'помягче', 'softer'], [0, 'как у художника', 'artist’s own'], [0.5, 'порезче', 'crisper'], [1, 'резкий', 'crisp']],
  'фактура': [[-1, 'гладко', 'smooth'], [-0.5, 'поглаже', 'smoother'], [0, 'как у художника', 'artist’s own'], [0.5, 'погуще', 'thicker'], [1, 'пастозно', 'impasto']],
  'ход': [[null, 'по форме', 'along the form'], [0, 'лёжа', 'level'], [-45, 'вверх вправо', 'rising'], [90, 'стоя', 'upright'], [45, 'вниз вправо', 'falling']],
  'грунт': [[0.2, 'чуть', 'a touch'], [0.4, 'немного', 'some'], [0.6, 'заметно', 'more'], [0.8, 'много', 'a lot'], [1, 'сколько можно', 'all it can']],
  'убрать': null,
};
const НАЧАТЬ = { 'край': 1, 'фактура': 1, 'ход': 0, 'грунт': 0.6 };          // что стоит, когда приём только выбран
let св = null;          // что даёт страница: { V, L, язык, sp, st, изменилось, предложить }
const у = { список: [], тек: -1, вкл: false, чем: 'кисть', w: 0, h: 0, фото: null, номер: 0, ждёт: false, слова: null };

export function подключитьУчастки(о) { св = о; рисуй(); }
const ru = () => св.язык() === 'ru';
const текущий = () => у.список[у.тек] || null;

// ---------- данные ----------
function сетка() {          // размер маски — по фото
  const i = $('areaimg'); if (!i.naturalWidth) return false;
  const k = СТОРОНА / Math.max(i.naturalWidth, i.naturalHeight); у.w = Math.max(1, Math.round(i.naturalWidth * k)); у.h = Math.max(1, Math.round(i.naturalHeight * k)); return true;
}
function серии(a) { const r = []; let v = 0, n = 0; for (const x of a) { if (x === v) n++; else { r.push(n); v = x; n = 1; } } r.push(n); return r; }
function изСерий(ряд, w, h) { const a = new Uint8Array(w * h); let i = 0, v = 0; for (const n of ряд) { if (v) a.fill(1, i, i + n); i += n; v ^= 1; } return a; }
function вСетку(a, w, h) {          // маска другой сетки → сетка этого фото (ближайшая клетка)
  if (w === у.w && h === у.h) return a;
  const b = new Uint8Array(у.w * у.h); for (let y = 0; y < у.h; y++) for (let x = 0; x < у.w; x++) b[y * у.w + x] = a[Math.min(h - 1, Math.floor((y + 0.5) * h / у.h)) * w + Math.min(w - 1, Math.floor((x + 0.5) * w / у.w))]; return b;
}
const пусто = (q) => !q.a.some(v => v);
const действует = (q) => !q.выкл && q.приём && !пусто(q) && (q.приём === 'убрать' || (q.приём === 'ход' ? q.значение != null : q.приём === 'грунт' || q.значение !== 0));
// письму и в файл рецепта; нет участков — null, и сообщение письму то же, что без них
export function участкиПисьму() { const о = у.список.filter(действует).map(q => ({ 'приём': q.приём, 'значение': q.значение, w: у.w, h: у.h, 'ряд': серии(q.a) })); return о.length ? о : null; }
export function участкиИзФайла(сп) {
  новоеФото(); if (!сп || !сп.length) return true;
  if (!у.w && !сетка()) return false;
  if (сп.some(q => !(q['приём'] in ПРИЁМЫ) || Math.abs(Math.log((q.w / q.h) / (у.w / у.h))) > 0.03)) return false;          // рецепт другого кадра: маски чужие
  for (const q of сп) добавить(вСетку(изСерий(q['ряд'], q.w, q.h), q.w, q.h), q['приём'], q['значение']);
  рисуй(); return true;
}
function добавить(a, приём = null, значение = null) { у.список.push({ id: ++у.номер, a: a || new Uint8Array(у.w * у.h), приём, значение, цвет: ЦВЕТА[(у.номер - 1) % ЦВЕТА.length] }); у.тек = у.список.length - 1; return текущий(); }
// смена 144: «оставить грунт» — где он годится, считает художник (воркер письма) и показывает штриховкой до письма; письма не запускает
let спрошено = '', таймер = 0;
function проГрунт() {
  const г = у.список.filter(q => q.приём === 'грунт' && !пусто(q)); if (!у.вкл || !г.length || ведёт) return;
  const ключ = св.ключГрунта(); if (ключ === спрошено) return;
  clearTimeout(таймер); таймер = setTimeout(() => {
    if (!у.вкл || ведёт) return; const к = св.ключГрунта(); if (к === спрошено) return; спрошено = к;
    for (const q of у.список) if (q.приём === 'грунт') q.видно = null;
    if (!св.спроситьГрунт(к)) спрошено = ''; рисуй(); }, 500);
}
export function грунтОтвет(ключ, сп) {
  if (ключ !== спрошено) return; const г = у.список.filter(q => q.приём === 'грунт' && !пусто(q));
  г.forEach((q, i) => {
    const о = сп && сп[i]; if (!о || о.w !== у.w || о.h !== у.h) { q.видно = { слова: null }; return; }
    const a = new Uint8Array(о.w * о.h); let k = 0; for (let j = 0; j < о['ряд'].length; j += 2) { if (о['ряд'][j]) a.fill(о['ряд'][j], k, k + о['ряд'][j + 1]); k += о['ряд'][j + 1]; }
    q.видно = { a, доля: о['доля'], ступени: о['ступени'], цвет: о['цвет'], слова: [о['слова'], о['слова_en']] };
  });
  холст(); рисуй();
}
export function новоеФото() { спрошено = ''; у.список = []; у.тек = -1; у.номер = 0; у.w = у.h = 0; у.ждёт = false; у.слова = null; показать(false); рисуй(); }
export function участкиФото(url) { const i = $('areaimg'); i.onload = () => { сетка(); рисуй(); }; i.src = url; }

// ---------- поле: фото, маски, кисть ----------
export function показать(on) {
  on = !!on && !св?.st.busy && у.w > 0; у.вкл = on; document.body.classList.toggle('area-on', on);
  if (on) { св.закрытьСлои(); if (!у.список.length) добавить(null); холст(); const п = $('areawrap'), r = п.getBoundingClientRect(); if (r.top < 0 || r.top > innerHeight * 0.5) п.scrollIntoView({ block: 'start', behavior: 'smooth' }); }          // телефон: фото выше экрана
  if (св) рисуй();
}
function холст() {
  const c = $('areacv'); if (!у.w) return; if (c.width !== у.w || c.height !== у.h) { c.width = у.w; c.height = у.h; }
  const g = c.getContext('2d'), d = g.createImageData(у.w, у.h), p = d.data;
  у.список.forEach((q, n) => {
    const v = parseInt(q.цвет.slice(1), 16), к = [v >> 16, (v >> 8) & 255, v & 255], тут = n === у.тек, a = q.a, w = у.w;
    for (let i = 0; i < a.length; i++) if (a[i]) {
      const x = i % w, край = x === 0 || x === w - 1 || i < w || i >= a.length - w || !a[i - 1] || !a[i + 1] || !a[i - w] || !a[i + w], о = край ? 255 : q.выкл ? 0 : тут ? 105 : 60;
      if (q.приём === 'грунт' && q.видно && q.видно.a && !край) {          // что останется открытым: цветом грунта, светлой штриховкой
        const v = q.видно.a[i], с = 1 + ПРИЁМЫ['грунт'].findIndex(z => z[0] === q.значение); if (v && v <= с) { const ш = (x + Math.floor(i / w)) % 9 < 2; [p[4 * i], p[4 * i + 1], p[4 * i + 2]] = ш ? [255, 255, 255] : q.видно.цвет; p[4 * i + 3] = 255; } else if (p[4 * i + 3] < 40) { p[4 * i] = к[0]; p[4 * i + 1] = к[1]; p[4 * i + 2] = к[2]; p[4 * i + 3] = 40; }
        continue;
      }
      if (о >= p[4 * i + 3]) { p[4 * i] = к[0]; p[4 * i + 1] = к[1]; p[4 * i + 2] = к[2]; p[4 * i + 3] = о; }
    }
  });
  g.putImageData(d, 0, 0);
}
const место = (e) => { const b = $('areacv').getBoundingClientRect(); return [(e.clientX - b.left) / b.width * у.w, (e.clientY - b.top) / b.height * у.h]; };
const радиус = () => +$('areaSize').value / 200 * Math.max(у.w, у.h);
function круг(q, x, y, r, v) {
  for (let j = Math.max(0, Math.floor(y - r)); j <= Math.min(у.h - 1, Math.ceil(y + r)); j++) { const s = r * r - (j + 0.5 - y) ** 2; if (s <= 0) continue; const d = Math.sqrt(s), a = Math.max(0, Math.round(x - d)), b = Math.min(у.w, Math.round(x + d)); if (b > a) q.a.fill(v, j * у.w + a, j * у.w + b); }
}
function мазок(q, A, B) { const r = Math.max(1, радиус()), n = Math.max(1, Math.ceil(Math.hypot(B[0] - A[0], B[1] - A[1]) / (r / 2))); for (let k = 0; k <= n; k++) круг(q, A[0] + (B[0] - A[0]) * k / n, A[1] + (B[1] - A[1]) * k / n, r, у.чем === 'ластик' ? 0 : 1); холст(); }
function область(q, P) {          // щелчок: область анализа целиком; щелчок по уже взятой — снять
  const ids = св.sp.ids; if (!ids) return; const в = (x, y) => ids.a[Math.min(ids.h - 1, Math.floor(y / у.h * ids.h)) * ids.w + Math.min(ids.w - 1, Math.floor(x / у.w * ids.w))];
  const id = в(P[0], P[1]), v = q.a[Math.floor(P[1]) * у.w + Math.floor(P[0])] ? 0 : 1;
  for (let y = 0; y < у.h; y++) for (let x = 0; x < у.w; x++) if (в(x + 0.5, y + 0.5) === id) q.a[y * у.w + x] = v;
  холст();
}
let ведёт = null;
$('areacv').addEventListener('pointerdown', (e) => {
  if (e.button || !у.вкл) return; e.preventDefault(); const q = текущий() || добавить(null), P = место(e);
  if (у.чем === 'область') { область(q, P); готово(); return; }
  $('areacv').setPointerCapture(e.pointerId); ведёт = P; мазок(q, P, P);
});
$('areacv').addEventListener('pointermove', (e) => {
  const к = $('areacur'), b = $('areacv').getBoundingClientRect(), r = радиус() / у.w * b.width; к.hidden = у.чем === 'область' || e.pointerType === 'touch'; к.style.width = к.style.height = 2 * r + 'px'; к.style.left = e.clientX - b.left - r + 'px'; к.style.top = e.clientY - b.top - r + 'px';
  if (!ведёт) return; const P = место(e); мазок(текущий(), ведёт, P); ведёт = P;
});
for (const и of ['pointerup', 'pointercancel']) $('areacv').addEventListener(и, () => { if (ведёт) { ведёт = null; готово(); } });
$('areacv').addEventListener('pointerleave', () => { $('areacur').hidden = true; });
function готово() { рисуй(); if (действует(текущий())) св.изменилось(); }

// ---------- список ----------
function кнопка(текст, класс, f) { const b = document.createElement('button'); b.type = 'button'; b.textContent = текст; if (класс) b.className = класс; b.addEventListener('click', f); return b; }
function рисуй() {
  if (!св) return; const L = св.L, box = $('areaList'); $('areaBox').hidden = !(у.w > 0 && св.sp.state === 'ready');
  $('areaTools').hidden = !у.вкл; $('areaOpen').textContent = L(у.вкл ? 'ar_close' : у.список.length ? 'ar_edit' : 'ar_open');
  document.querySelectorAll('#areaMode button').forEach(b => { b.classList.toggle('on', b.dataset.m === у.чем); b.setAttribute('aria-pressed', b.dataset.m === у.чем); });
  $('areaSizeBox').hidden = у.чем === 'область'; $('areaSuggest').disabled = у.ждёт; $('areaNote').textContent = у.слова ? L(...у.слова) : '';
  box.innerHTML = '';
  у.список.forEach((q, n) => {
    const d = document.createElement('div'); d.className = 'area' + (n === у.тек ? ' on' : ''); d.dataset.n = n;
    const h = document.createElement('div'); h.className = 'areah'; const c = document.createElement('i'); c.style.background = q.цвет; h.appendChild(c);
    const п = q.приём && ПРИЁМЫ[q.приём] && ПРИЁМЫ[q.приём].find(p => p[0] === q.значение);
    h.appendChild(кнопка((q.имя ? q.имя[ru() ? 0 : 1] + ' · ' : '') + (q.приём ? L('ar_' + q.приём) + (п ? ': ' + п[ru() ? 1 : 2] : '') : L('ar_new', n + 1)), 'arean', () => { у.тек = n; if (!у.вкл) показать(true); else { холст(); рисуй(); } }));
    if (q.имя) { const к = document.createElement('input'); к.type = 'checkbox'; к.checked = !q.выкл; к.title = L('ar_takeT'); к.setAttribute('aria-label', L('ar_takeT') + ': ' + q.имя[ru() ? 0 : 1]); к.addEventListener('change', () => { q.выкл = !к.checked; у.тек = n; холст(); рисуй(); св.изменилось(); }); h.insertBefore(к, h.firstChild); }
    h.appendChild(кнопка('×', 'areax', () => { const был = действует(q); у.список.splice(n, 1); у.тек = Math.min(у.тек, у.список.length - 1); холст(); рисуй(); if (был) св.изменилось(); })); h.lastChild.title = L('ar_del'); h.lastChild.setAttribute('aria-label', L('ar_del')); d.appendChild(h);
    if (n === у.тек && у.вкл) {
      if (пусто(q)) { const p = document.createElement('p'); p.className = 'small'; p.textContent = L('ar_hint'); d.appendChild(p); } else {
        const r = document.createElement('div'); r.className = 'chips'; for (const k of Object.keys(ПРИЁМЫ)) { const b = кнопка(L('ar_' + k), k === q.приём ? 'on' : '', () => { q.приём = k; q.значение = k in НАЧАТЬ ? НАЧАТЬ[k] : null; холст(); рисуй(); св.изменилось(); }); b.dataset.p = k; r.appendChild(b); } d.appendChild(r);
        if (q.приём) { const p = document.createElement('p'); p.className = 'small'; p.textContent = L('ar_t_' + q.приём); d.appendChild(p); }
        if (q.приём && ПРИЁМЫ[q.приём]) {          // Ф29: пять положений картинками, подписи словами
          const v = document.createElement('div'); v.className = 'pv'; v.setAttribute('role', 'radiogroup'); v.setAttribute('aria-label', L('ar_' + q.приём));
          ПРИЁМЫ[q.приём].forEach((p, i) => {
            const b = document.createElement('button'), im = document.createElement('img'), t = document.createElement('span'); b.type = 'button'; b.className = p[0] === q.значение ? 'on' : ''; b.setAttribute('role', 'radio'); b.setAttribute('aria-checked', p[0] === q.значение);
            im.alt = ''; im.loading = 'lazy'; im.onerror = () => im.remove(); im.src = `img/ручки/участок_${q.приём}_${i + 1}.jpg?v=${св.V}`; t.textContent = p[ru() ? 1 : 2]; b.appendChild(im); b.appendChild(t);
            b.addEventListener('click', () => { q.значение = p[0]; холст(); рисуй(); св.изменилось(); }); v.appendChild(b);
          });
          d.appendChild(v);
        }
        if (q.приём === 'грунт') { const p = document.createElement('p'), в = q.видно; p.className = 'small areaw'; p.setAttribute('aria-live', 'polite'); p.textContent = !в ? L('ar_gthink') : в.слова ? в.слова[ru() ? 0 : 1] : L('ar_gfail'); d.appendChild(p); }
      }
    }
    box.appendChild(d);
  });
  $('areaAdd').hidden = !у.вкл || !текущий() || у.список.some(пусто); проГрунт();
}
export function участкиЯзык() { рисуй(); }
export function участкиОбновить() { if (св && св.st.busy && у.вкл) показать(false); else рисуй(); }
$('areaOpen').addEventListener('click', () => показать(!у.вкл));
$('areaAdd').addEventListener('click', () => { добавить(null); холст(); рисуй(); });
$('areaSize').addEventListener('input', () => { $('areacur').hidden = true; });
document.querySelectorAll('#areaMode button').forEach(b => b.addEventListener('click', () => { у.чем = b.dataset.m; рисуй(); }));
// «Предложить» (Ф7): художник показывает, что можно было бы не писать, — только по кнопке; лишнее человек снимает сам
$('areaSuggest').addEventListener('click', () => { if (у.ждёт || св.st.busy) return; у.ждёт = true; у.слова = ['ar_think']; рисуй(); св.предложить(); });
// после письма: приём, который не тронул ни одного мазка (место мельче мазка, №164), — сказать, а не молчать
const СЧЁТ = { 'край': ['край', 'к_краю', 'приведено'], 'фактура': ['фактура'], 'ход': ['повёрнуто'], 'грунт': ['на_грунте', 'разрезано'] };
export function участкиИтог(инфо) {
  const с = инфо && инфо['участки']; if (!с) { if (у.слова && у.слова[0] === 'ar_idle') у.слова = null; return; }
  const пусто_ = [...new Set(у.список.filter(q => действует(q) && СЧЁТ[q.приём]).map(q => q.приём))].filter(k => !СЧЁТ[k].some(v => с[v] > 0));
  у.слова = пусто_.length ? ['ar_idle', пусто_] : null; рисуй();
}
export function предложеноХод(доля) { if (у.ждёт) { у.слова = ['ar_think', Math.round(100 * доля)]; $('areaNote').textContent = св.L(...у.слова); } }
export function предложено(сп, беда) {          // сп = null — поиск прервали (началось письмо, выключили художника)
  if (!у.ждёт) return; у.ждёт = false;
  if (!сп) { у.слова = null; рисуй(); return; }
  if (беда) { у.слова = ['ar_fail']; рисуй(); return; }
  у.список = у.список.filter(q => !пусто(q)); const было = у.список.length;
  for (const q of сп) { const a = вСетку(изСерий(q['ряд'], q.w, q.h), q.w, q.h); if (a.some(v => v)) Object.assign(добавить(a, 'убрать'), { имя: [q['слова'], q['слова_en']], выкл: true }); }
  const n = у.список.length - было; у.слова = n ? ['ar_found', n] : ['ar_none']; у.тек = n ? было : у.список.length - 1; показать(true);
}
