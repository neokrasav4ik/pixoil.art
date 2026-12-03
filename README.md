# pixoil.art

**English** · [Русский](README.ru.md)

**Pixel art, painted in oil.** A converter site: give it a picture and get it back as *pixoil art* — a pixel grid where every cell is laid down by a real oil-paint brush stroke (the [aibrush](https://github.com/neokrasav4ik/aibrush) engine), with the brush loaded with several paints at once.

Everything runs **in your browser** (Python via [Pyodide](https://pyodide.org), a single thread in a Web Worker). Your picture is never uploaded: there is no server, just a static page on GitHub Pages.

## How to use
1. Open https://pixoil.art and drop in a picture (or pick a file, paste with Ctrl+V, or press "пример" for a sample).
2. The site lays the picture out on a grid and starts painting — you watch the painting happen stroke by stroke.
3. Sliders: **Stroke: by cells ↔ by form** (*t*: strokes keep to their cells, or follow the shapes across cell borders), **Paint: smooth ↔ impasto** (thin fluid paint with closed brush marks, or thick paint with bristle ridges, raised edges and blobs where the brush stops) and **клеток** (cells along the long side; defaults to the layout's suggestion). **🎲 Another seed** (Другой сид) — same picture, a different hand (new seed). **скачать PNG** downloads the result.

The first visit downloads about 35 MB (Python, numpy, scipy, pillow, the engine); after that everything comes from the browser cache. Painting one picture takes 1–3 minutes.

## How it works
```
picture ─▶ layout (py/раскладка/) ─▶ grid plan: paints, 1–3 tones per cell, directions, importance
                                     └─▶ painting (py/письмо/письмо4.py) ─▶ aibrush strokes ─▶ canvas
```
- `index.html`, `app.js`, `style.css` — the page.
- `worker.js` — Web Worker: loads Pyodide from `pyodide/`, unpacks `pack.zip`, calls `py/конвейер.py`.
- `painter.js` — painter workers for big grids: the canvas is split into bands, each band is painted by its own worker (own Pyodide, same engine), neighbours swap border strips. The result is bit-for-bit the same as with one painter. The number of painters follows the device cores and memory (slider “Painters at once” in More settings).
- `py/конвейер.py` — the glue: `разложить(path, N)` (layout) and `писать(t, seed, frame)` (paint) with live canvas frames.
- `py/раскладка/` — lays a picture out on a grid (face detection: YuNet, MIT, in pure numpy).
- `py/письмо/письмо4.py` — painting in "ribbons": a brush wider than a cell carries the paints of neighbouring cells.
- `py/письмо/письмо_масло.py` — painting for big grids (up to 400 cells, canvas up to 2560 px): a cell only carries colour and place, the picture is painted by strokes that run along the form across many cells, wet-in-wet, with the stroke colour mixed from the cells under it. Used when a cell is smaller than 16 px on the canvas. It always starts with a solid underpainting in local colours (a gap between strokes shows a related colour, never the ground), then paints; found faces get an extra pass at half-cell detail (eyes, mouth).
- `py/письмо/манеры.py` — how a stroke starts and ends: six ways to set the brush down and eight ways to lift it, picked per stroke so that neighbours look alike but never identical.
- `aibrush/` — a copy of the [aibrush](https://github.com/neokrasav4ik/aibrush) oil-painting engine (version in `aibrush/ВЕРСИЯ`), unmodified.
- `pyodide/` — the Pyodide 314.0.8 files we need (core, numpy, scipy, pillow, openblas).
- `pack.zip` — the bundled Python for the browser. **After changing `py/` or `aibrush/`, rebuild it:** `python3 tools/build_pack.py` (and bump `V` in `app.js` and `?v=` in `index.html` so browsers don't keep a cached copy).

Without a browser: `pip install numpy scipy pillow`, then `python3 py/конвейер.py picture.png 0.5 [N] [seed]` (frames and the result go to `проверка/`).

Locally: run `python3 -m http.server` in the repo root and open http://localhost:8000.

## License
AGPL-3.0 (see `LICENSE`), same as the aibrush engine. Pyodide is MPL-2.0; YuNet is MIT. Pictures you make on the site are yours.
