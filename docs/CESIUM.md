# 3D globe view (Cesium)

Status: live as **3D globe · BETA** in the top bar (or `?view=globe`), using CesiumJS 1.147.0.
The globe reads the same immutable bundle in `web/public/data/` as the 2D map; it adds no data and no
backend.

## Camera and layout

`GlobeView.tsx` frames every start, place, search and tour fit inside the free screen rectangle that
App passes as `safe` (`globeSafe` in `App.tsx`): the top bar, the left rail and the legend card (so the
left inset is at least 524 px on screens 900 px and wider), the right pane while it is open, and the
tour caption while a tour runs (on phones the caption above and the legend below).

A resize, or the pane opening or closing, re-frames the last target only if the camera is still where
that fit left it (or still flying there). Once the reader has dragged or zoomed, the camera stays put,
so clicking a place never throws away their view. Reduced motion makes every fit instant.

## Grids and prisms

- The base layer uses the existing 20 km axial grid. Choosing Windsor–Québec, BC coast or
  Calgary–Edmonton loads its existing 10 km JSON through `loadInset`; overlapping base cells are omitted
  and the fine cells use offset picking IDs. Leaving the corridor restores the base-only grid.
- Each lens uses one synchronous Cesium `Primitive` containing custom batched prism `Geometry`: six ground
  vertices, six top vertices, top and bottom fans, and six side walls. `PolygonGeometry` is no longer used
  by the globe renderer. Per-instance colours preserve picking and reversible gold selection.
- Column height encodes legend class only: class k of five is k/5 × 250 km. Unranked grey cells remain
  4 km high. Missing values stay N/A, blocked values say Not available, and estimated values retain ≈.
  The terrain lens draws imagery without a metric height scale.
- The globe legend adds a five-column SVG height scale. Its labels come from the active lens legend; no
  scale is invented for terrain.

## Markers

Original low-poly GLBs live in `web/public/models/`:

| Marker | File | Licence |
| --- | --- | --- |
| University Wonder: purple columned temple with gold trim | `university-wonder.glb` | CC0 1.0 |
| Cluster beacon: blue faceted diamond on a plinth | `cluster-beacon.glb` | CC0 1.0 |
| AI compute: orange server block | `ai-compute.glb` | CC0 1.0 |

`scripts/generate-globe-models.py` regenerates them with Python's standard library. Wonders always render;
beacons and AI compute follow their `layers.json` display flags. Distance scaling in `scene.preRender`
keeps them approximately constant in screen size, and picking opens the shared place inspector.

Each marker is its own `Model` (`Model.fromGltfAsync`) loading one of the three shared GLBs; there is no
GPU instancing (see Known limits).

## Findings tour and phones

The legend's Tour control steps through `findings.json` in order, selecting each finding's displayed lens
and highlighted places. English and French captions come from the bundle. Previous, next and stop are
native buttons and work by keyboard; reduced-motion tours jump without camera animation.

Below 900 px, browser-recommended resolution is disabled and Cesium's drawing buffer is capped at 1.5×
CSS size. A WebGL2 probe runs before Viewer construction; if WebGL2 or Viewer creation fails, App returns
to the ordinary 2D canvas map and shows a short bilingual message.

## Token and lazy loading

Read `import.meta.env.VITE_CESIUM_ION_TOKEN` only through `web/src/cesium/config.ts`, imported by the lazy
globe chunk. Never commit, request, log or print a token. With a token, the existing configuration selects
Cesium World Terrain and ion world imagery. Without one, the globe uses Cesium's local Natural Earth II
texture and makes no ion requests.

Cesium's workers, WASM, textures and widget CSS are copied to `web/public/cesium/` before development and
builds. `CESIUM_BASE_URL` points there. The main bundle does not import Cesium or the token configuration.

## Checks (2026-11-30)

Kimi 3D Make (K3.1 Pro) wrote the prisms, corridors, markers, height scale, tour and phone handling;
Claude Code reviewed, fixed and verified them against `vite preview` in Chromium, with the ion token
and with `VITE_CESIUM_ION_TOKEN=""`, at 1440×900 and 390×844.

- `npm run build`, `npm run check:geo` (14 centres, 0.0005 m) and `pytest pipeline/verify -q`
  (98 passed) pass. Main JS 297.9 kB, GlobeView chunk 4.19 MB (1.12 MB gzip). The main bundle holds
  no Cesium code and no token. The three GLBs regenerate byte-for-byte from
  `scripts/generate-globe-models.py`.
- Lens ready times with the token: Terrain 1.0 s, GDP per person 0.4 s, Business density 0.4 s,
  Venture capital 0.9 s, Science 0.4 s (2–6 s with the old per-hex `PolygonGeometry`).
- Every place button, the three 10 km corridors, search (Halifax), hover on hexes and markers, clicks
  on hexes and on a Wonder marker, the tour (4 findings, previous / next / stop), 2D ⇄ globe and the
  phone layout ran with 0 console errors or warnings and 0 failed requests. Without the token: Natural
  Earth II and 0 requests to Cesium ion.
- Spot checks against `regions.json`: Halifax GDP per person 60,826 (2022) sits in the 57,729 – 60,826
  class; Calgary 81,851 (2022) in the top class with the tallest column; Kingston-Pembroke shows
  "Not available" for the stages it lacks.

Fixed in review: markers were about 1.6× too large on wide screens (Cesium's `fov` spans the wider side;
scaling now uses `fovy`) and are smaller so the hex colours stay readable; the camera no longer snaps
back to the last fit after the reader moves it; places no longer land under the legend card or the tour
caption.

## Known limits

- Markers are separate `Model` instances sharing three small GLBs, not GPU instancing. With 25 Wonders,
  the beacons and the AI sites this is fast enough; revisit if marker counts grow.
- Phone frame rate was measured only in desktop Chromium at phone size (60 fps); not yet on a real phone.
- With the About or place pane open on a 900–1100 px wide screen, the free rectangle is too narrow and
  fits fall back to the whole screen.
