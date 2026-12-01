# Hand-off prompt: Kimi 3D Make (K3.1 Pro) — finish the 3D globe

Use in Kimi 3D Make with mode **3D Web** and model **K3.1 Pro · High**. Attach the files listed at the
end (or the repo zip) with "Choose project". Never paste the Cesium ion token into Kimi.

---

You are finishing the 3D globe view of the **Atlas of Canadian Innovation**, a free public map that
shows where Canadian ideas become companies and where they stall. Public repo:
https://github.com/MartinMontero/canada-innovation-atlas (branch `main`). Live site:
https://atlas-canadian-innovation.these3remain.workers.dev/?view=globe

## Stack (do not change it)

- `web/`: Vite 8.3.8 + React 19.1.10 + TypeScript 7.0.2, static site, no backend. Deployed as an
  assets-only Cloudflare Worker (each file must stay under 25 MiB).
- 3D: **CesiumJS 1.147.0, pinned exactly**. Use only APIs that exist in 1.147.0. No new runtime
  dependency unless it is pinned to an exact version and justified.
- `web/src/components/GlobeView.tsx` is loaded with `React.lazy` only when the globe opens; the main
  bundle must stay about 300 kB. Cesium's static files are copied to `web/public/cesium/` by
  `web/scripts/copy-cesium-assets.mjs`.
- Token: `import.meta.env.VITE_CESIUM_ION_TOKEN` via `web/src/cesium/config.ts`, imported only from
  the lazy globe chunk. Without a token the globe must still work (Natural Earth II texture, zero
  requests to Cesium ion). Never hard-code, log or print a token.

## Data (read-only: never edit `web/public/data/`)

Bundle loaded by `web/src/data.ts`, types in `web/src/types.ts`:
`hex20.json` (28,388 hexes, 20 km pointy-top axial grid in Canada Albers metres, columns q, r,
biome, pr, er, cd, cma), `hex10_{qc_windsor,bc_coast,ab_corridor}.json` (10 km corridor grids),
`regions.json` (152 CMAs/CAs, 76 economic regions, 13 provinces; every metric is
`{value, status: ok|estimated|na|blocked, year, source, is_estimated, note}`), `scores.json`,
`map_features.json` (cities with 4 yields, 25 University Wonders, cluster beacons, BC AI compute
sites), `layers.json` (display gating and reasons), `findings.json`, `provenance.json`,
`science_context.json`.

Geometry: `web/src/hex.ts` (x = d(q + r/2), y = 1.5·(d/√3)·r, y up) and `web/src/geo.ts`
(`toLonLat`, `toAlbers` for ESRI:102001; verified against pyproj to < 1 mm by
`npm run check:geo`). Lens colours and classes: `web/src/lens.ts` (quantile classes, `RAMP`, legend).

## Non-negotiable rules

1. Never invent, hard-code or estimate a statistic. Every number on screen comes from the bundle.
2. Missing data is N/A, never zero. `blocked` shows "Not available"; `estimated` carries "≈".
   Heights encode the **legend class only** (class k of 5 → k/5 × 250 km); unranked places stay at
   4 km grey. No height may imply a value that is not on the legend.
3. Respect `layers.json`: anything with `display: false` stays hidden (today: innovation_chain,
   federal_reach, patents_ip, ai_talent). Cluster beacons and AI compute show only while their layer
   is displayed.
4. English and French for every new string (`web/src/i18n.ts`, `web/src/guide.ts` style); keep
   official French names (Montréal, Québec) unchanged.
5. Accessibility: keyboard reachable, `prefers-reduced-motion` honoured (no camera animation),
   text contrast ≥ 4.5:1 on the dark UI (`web/src/shell.css` tokens: parchment `#efe7d2` on
   `#0f222d`, gold `#e3c06a`).
6. 0 console errors or warnings, no failed network requests, with and without a token.

## What already works (keep it)

Third map mode "3D globe · BETA" in the top bar (`?view=globe`); world terrain and imagery with a
token; extruded hexes per lens in legend colours; Wonders, beacons and AI sites as points; city
labels fading by population; hover tooltip (place, province, lens value); click opens the shared
inspector and turns the place gold; place buttons and city search fly a tilted camera (steeper on
portrait phones). Details: `docs/CESIUM.md`.

## Tasks, in priority order

1. **Frame inside the free area.** Fly-to and the start view centre on the whole screen, so places
   hide behind the left rail (210 px), legend card (300 px, bottom-left) and right pane (400 px when
   open); e.g. the Atlantic view puts Halifax behind the legend. Use the same `safe` insets App
   already passes to the 2D map (`App.tsx`, `safe`) to offset the camera so the target sits in the
   visible centre. Recompute on resize and when the pane opens or closes.
2. **10 km corridor detail on the globe.** When a corridor place is chosen (Windsor–Québec, BC coast,
   Calgary–Edmonton), load `hex10_<id>.json` via `loadInset` and draw those hexes (same lens,
   classes and heights) in place of the 20 km hexes they overlap; drop back to 20 km when leaving.
3. **One mesh, fast builds.** Replace per-hex `PolygonGeometry` instances with a single batched
   prism geometry per lens (top faces + side walls, per-vertex colour), keeping picking (hex row id)
   and the gold selection. Target: any lens ready in < 1.5 s on a mid-range laptop, including
   venture capital (whole provinces, ~28k hexes).
4. **3D markers instead of dots.** Small low-poly glTF/GLB models, instanced, each < 60 KB, shipped in
   `web/public/models/`: University Wonder (a columned temple, purple `#7b3fa0` with gold trim),
   cluster beacon (a faceted blue diamond `#1f78b4` on a short plinth), AI compute site (an orange
   `#e66101` server block). Constant screen size with distance scaling; keep gating; click selects
   the place like a hex click. Provide the models (made with 3D Modeling if useful) and their
   licence (your own work, CC0 or CC BY).
5. **Height scale in the legend.** In globe mode, a small SVG under the legend showing the five class
   steps as columns with their legend ranges (from `lens.legend`), so height is readable.
6. **Findings tours.** A "Tour" button in the legend card that flies through the places named in
   `findings.json` (`highlight.ids`), one step per finding with its title and text in a caption, next
   / previous / stop controls, instant jumps under reduced motion.
7. **Phones.** On screens under 900 px, cap device pixel ratio for the globe, keep 30 fps or better,
   and fall back to the 2D map with a short message if WebGL2 is unavailable.

## Acceptance checks (show evidence for each)

- `cd web; npm ci; npm run build` passes; `npm run check:geo` passes; the main bundle has no Cesium
  code and no token (search `dist/assets/index-*.js`).
- `.venv\Scripts\python -m pytest pipeline/verify -q` still passes (98 tests; dependencies must stay
  exactly pinned).
- Browser run (Playwright) of `npm run preview` at 1440×900 and 390×844, with and without
  `VITE_CESIUM_ION_TOKEN`: every lens, every place button, search, hover, click, the tour, switching
  2D ⇄ globe; 0 console errors or warnings; 0 failed requests; screenshots saved to
  `qa/screenshots/globe_*.png`.
- Spot-check three places against `regions.json`: tooltip values and inspector match the bundle,
  heights match the legend class, N/A places stay grey and low.

## What to hand back

1. A unified diff against `main` (or complete replacement files), with every touched path.
2. The GLB models and a `web/public/models/LICENSE.txt`.
3. A short report: what changed, measured build times per lens, bundle sizes before and after, the
   acceptance evidence, and anything you could not verify. Say plainly where you were unsure of a
   Cesium 1.147.0 API instead of guessing.

## Files to read first

`docs/CESIUM.md`, `CLAUDE.md`, `web/src/components/GlobeView.tsx`, `web/src/App.tsx`,
`web/src/components/Shell.tsx`, `web/src/shell.css`, `web/src/cesium/config.ts`, `web/src/geo.ts`,
`web/src/hex.ts`, `web/src/lens.ts`, `web/src/colors.ts`, `web/src/types.ts`, `web/src/data.ts`,
`web/src/i18n.ts`, `web/package.json`, `web/vite.config.ts`, `web/public/data/layers.json`,
`web/public/data/map_features.json`, `web/public/data/findings.json`.
