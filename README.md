# pixoil.art

**English** · [Русский](README.ru.md)

**Any picture, painted in oil.** A converter site: give it any picture (a photo, a drawing, a logo, pixel art) and get it back as an oil painting made of real brush strokes of the [aibrush](https://github.com/neokrasav4ik/aibrush) engine, with a rich palette and a brush loaded with several paints at once. The idea was born from pixel art: the picture is first laid out on a grid of cells, and the grid is what the painter works from.

Everything runs **in your browser** (Python via [Pyodide](https://pyodide.org) in Web Workers; big grids are painted by several workers at once, one per CPU core). Your picture is never uploaded: there is no server, just a static page on GitHub Pages.

## How to use
1. Open https://pixoil.art and drop in a picture (or choose a file, paste with Ctrl+V or right-click → Paste, or try the sample). Big photos are welcome; they are scaled to 2048 px on the long side.
2. The site lays the picture out on a grid and shows it as the **pixel grid**. Nothing is painted yet.
3. Set the sliders, then press **🖌 Paint**. Painting starts **only** by this button (or by 🎲 Another seed); you watch it stroke by stroke, and **■ Stop** stops it.
   - **Stroke: By cells ↔ By form** (*t*): strokes keep to their cells and the grid shows, or they get longer and follow the shapes across cell borders. Changes only the painting.
   - **Paint: Ragged ↔ smooth ↔ Impasto**: left — ragged strokes (the brush runs dry, dry and scruffy bristles, the underpainting shows through); middle — a thin, even, opaque layer with strokes blended into each other, like controlled gouache; right — thick paint, the brush reloaded for every stroke. Changes only the painting. With strokes "By cells" and with big cells the left half stays smooth.
   - **Bigger strokes** (checkbox, strokes from 0.30 to the right): a brush wider than a cell, longer strokes and fewer tiny corrections — fewer small patches, less fine detail.
   - **Detail: As is ↔ Every blade of grass**: how fine the shapes get on top of the usual painting. Each cell is split into smaller parts, down to a single canvas pixel at the far right; shapes of that size are taken from the picture (about 24 paints) and painted with a wide brush through a stencil of masking tape, paint by paint. The **Stroke** slider sets their language: "By cells" gives steps on a finer grid inside the cells (small pixels in real paint), "By form" gives smooth shapes. With coarse cells the base stays pixel painting and the detail goes on top. Flat areas are left as painted. 0 is painting as before. Adds time (up to about as long again at full).
   - **Grid size**: cells along the long side (up to 400; starts at the value suggested for the picture).
   - **Smart cells**: merges similar neighbouring cells into bigger ones (flat areas get big strokes, details small brushes); 0 is an even grid.
   - **More settings**: **Canvas size**, **Paints on the palette** (up to 128), **Painters at once** (workers; auto by your device), and the seed.
   - Every slider has a **?** with a short explanation.
   - **Smart painter (experiment)** (checkbox, off by default): the picture is analysed right in the browser by four small neural networks (about 80 MB, downloaded once when you first turn it on and kept by the browser). The site builds a map of areas: what is where, depth, masses of light and shade, the main subject, confidence, directions. The maps are shown as layers over the picture; on the "Main" layer you can click to point at the main subject yourself. With the checkbox on the screen splits in three (step 4): on the left the simple controls, in the middle the canvas with the strip of stages, on the right the expert panel (folded). With the map ready, **Paint uses the new painter**: the planner lays strokes in canvas pixels, without cells, in stages, as a painter does. The underpainting closes the background with long wide strokes laid side by side, through the whole canvas where it can; the main subject is left for later. Then the masses of light and shade of the background, then of the main subject, with a smaller brush and until it is fully closed; patches follow the objects (a patch never spills over the edge of an object or of the main subject), lights are laid with a flat brush in thick clean paint and never over the dark forms, shadows thinner. With many strokes a pass over the areas is added. **Style** cards pick a recipe of the painting: Tight (to realism), Loose (to impressionism), Bold (to expression). **How far to paint** (sketch 60, study 300, painting 1000, detailed 3000, or any number from 10 in **Strokes**) sets about how many strokes to lay. The strip under the canvas shows every stage as it is painted: click to view, download each. The **expert panel** opens the recipe of the style by stages (ground, underpainting, background masses, main subject masses): each slider starts where the style put it, a moved one is highlighted; **Save recipe** / **Load recipe** keep your sliders in a file (the same seed paints the same picture). **Paint up to** stops after a stage. The old sliders are hidden while the checkbox is on (Grid size and Canvas size stay: they set the canvas); ×2 / ×3 are hidden in the new mode. While the analysis is running, Paint waits for the map; if the analysis failed, the usual painting is used. With large cells and the stroke "By cells" (a pixel-like picture) the checkbox is unavailable. Without the checkbox the site never requests any network file.
4. Moving a slider after a painting is done does **not** repaint: the grid thumbnail updates at once, the finished painting stays with a note that it is out of date, and **Paint** is highlighted. Click the pixel grid thumbnail to compare the new grid with the painting.
5. **🎲 Another seed**: the same picture painted by a different hand. **Download PNG** (with relief light on the paint ridges), **PNG without relief light**, and **×2 / ×3**: the same strokes painted again at a larger size (×2 takes about 5–10 min, ×3 about 15–20 min).

The first visit downloads about 35 MB (Python, numpy, scipy, pillow, the engine); after that everything comes from the browser cache. Painting takes from about a minute to several minutes, depending on the grid, canvas size and number of CPU cores.

## How it works
```
picture ─▶ layout (py/раскладка/) ─▶ grid plan: paints, 1–3 tones per cell, directions, importance
                                     └─▶ painting (py/письмо/письмо4.py or письмо_масло.py) ─▶ aibrush strokes ─▶ canvas
```
- `index.html`, `app.js`, `style.css` — the page.
- `worker.js` — Web Worker: loads Pyodide from `pyodide/`, unpacks `pack.zip`, calls `py/конвейер.py`.
- `painter.js` — painter workers for big grids: the canvas is split into bands, each band is painted by its own worker (own Pyodide, same engine), neighbours swap border strips. The result is bit-for-bit the same as with one painter. The number of painters follows the device cores and memory (slider “Painters at once” in More settings).
- `py/конвейер.py` — the glue: `разложить(path, N, smart, id, paints, side)` (layout), `писать(t, seed, frame)` (paint) with live canvas frames, `масло_*` (painting by several painters), `экспорт(k)` (the same strokes ×k larger, replayed from the stroke journal).
- `py/раскладка/` — lays a picture out on a grid (face detection: YuNet, MIT, in pure numpy); `дерево.py` — smart cells (merging cells into leaves of different sizes).
- `py/письмо/маляр.py`, `py/письмо/ядра_веб.py` — the painter that lays planned strokes with the engine, and the split of a plan into canvas bands for several painters.
- `py/письмо/письмо4.py` — painting in "ribbons": a brush wider than a cell carries the paints of neighbouring cells.
- `py/письмо/письмо_дин.py` — painting over smart cells (leaves of different sizes: big brushes on flat areas, small on details).
- `py/письмо/письмо_масло.py` — painting for big grids (up to 400 cells, canvas up to 2560 px): a cell only carries colour and place, the picture is painted by strokes that run along the form across many cells, wet-in-wet, with the stroke colour mixed from the cells under it. Used when a cell is smaller than 16 px on the canvas. It always starts with a solid underpainting in local colours (a gap between strokes shows a related colour, never the ground); found faces get an extra pass at half-cell detail (eyes, mouth).
- `py/письмо/письмо_деталь.py` — the detail pass (slider **Detail**) on top of any painting: `письмо_масло.py` on fine grids, `письмо4.py` and `письмо_дин.py` on coarse ones. The picture at canvas resolution is generalised to a part of a cell (stepped on a sub-grid or smooth, by the **Stroke** slider), split into a palette, and for each paint wide strokes run through engine masking tape that leaves only that paint's places open. The stroke colour is mixed from the picture under the stroke.
- `py/письмо/манеры.py` — how a stroke starts and ends: six ways to set the brush down and eight ways to lift it, picked per stroke so that neighbours look alike but never identical.
- `analyzer.js` — the analysis worker of the smart painter: its own Pyodide and onnxruntime-web (`ort/`), network weights from `seti/` on demand (kept in the browser's Cache Storage). It is created only when the checkbox is on and is released before painting.
- `py/анализ/` — the analyser: `сети.py` (network inputs and outputs, prepared with PIL), `карта.py` (builds the map of areas; the same file builds the maps on the test bench), `показ.py` (layers for viewing), `анализ.py` (glue). `конвейер.кадр_раскладки()` returns the "frame" record: how the picture landed on the painting canvas (crop, grid phase, cell size).
- `py/письмо/умный_план.py` — the planner of the new "smart painter" brushwork (steps 3a and 3b: the frame, the stages "underpainting" and "masses", patches of light and shade, hand manners, the budget as a ladder of stages): map of areas in canvas pixels + picture + manner passport + stroke budget → a stream of commands by stages. A stroke path follows the direction field of the map in steps of a fraction of the brush width (no cell grid), a stroke overlaps past the edge of its area (no clipping by mask), coverage is counted in canvas pixels, and the number of strokes is fitted to the budget.
- `py/письмо/паспорт.py`, `py/письмо/рецепт.py`, `py/письмо/ручки.json`, `py/письмо/паспорта/собранный.json`, `свободный.json`, `резкий.json` — the recipe of the painting, version 2 (`РЕЦЕПТ_КАРТИНЫ_v2.md`, step 4): sliders in plain words by stages + the numbers of the style; one table (`ручки.json`) turns slider moves into numbers. All the numbers of the brushwork (stages, brush, mass patches, budget, direction, hand manners `рука_рецепт.py`, colour, gap patching, ground) are in the recipe; the planner code holds none. Version 1 (`ПАСПОРТ_МАНЕРЫ_v1.md`, step 3b) is still read and paints bit for bit as before.
- `py/письмо/поток.py` — the command stream, version 1: every command carries a stage and an area label; besides the old stroke commands there are paint kinds (glaze, semi-opaque), a stroke without paint, drying a place, lifting and pressing. It also holds what the planner needs to know about the engine without a canvas: the stroke bounding box, where the mark really starts and ends, the memory limit on stroke area.
- `py/письмо/умные_ядра.py` — splits the command stream between several painters for the new brushwork: painter 0 holds the whole canvas and lays long strokes that cross several strips, the others hold their strips; a batch of wide strokes is laid by one painter. Batches follow stages: a canvas snapshot is taken at every stage boundary. The result is bit-for-bit the same as with one painter. `конвейер.умно_*` is the glue.
- `seti/` — the weights of the four networks (licences and sources in `seti/README.md`), `ort/` — onnxruntime-web 1.31.1 (MIT).
- `aibrush/` — a copy of the [aibrush](https://github.com/neokrasav4ik/aibrush) oil-painting engine (version in `aibrush/ВЕРСИЯ`), unmodified.
- `pyodide/` — the Pyodide 314.0.8 files we need (core, numpy, scipy, pillow, openblas).
- `pack.zip` — the bundled Python for the browser. **After changing `py/` or `aibrush/`, rebuild it:** `python3 tools/build_pack.py` (and bump `V` in `app.js` and `?v=` in `index.html` so browsers don't keep a cached copy).

Without a browser: `pip install numpy scipy pillow`, then `python3 py/конвейер.py picture.png 0.5 [N] [seed]` (frames and the result go to `проверка/`).

Locally: run `python3 -m http.server` in the repo root and open http://localhost:8000.

## License
AGPL-3.0 (see `LICENSE`), same as the aibrush engine. Pyodide is MPL-2.0; YuNet is MIT. Pictures you make on the site are yours. Style cards and control previews (`img/`) are painted from photos of the [HDR+ Burst Photography Dataset](https://hdrplusdata.org/) (Hasinoff et al., Google, 2016; CC BY-SA) and are shared under the same CC BY-SA licence.

## Support

If pixoil.art was useful, a few satoshi go here:

```
bc1qppqdavfnkffmdrsq9nypsa2w57jmmeeurv7xew
```
