# Atlas of Canadian Innovation — 4X view (Godot 4)

A Civilization-style hex client for the atlas. It reads the **same static bundle** as the
React app (`web/public/data/*.json`) and applies the **same rules**:

- every number comes from the bundle (nothing is copied, hardcoded or derived beyond formatting);
- blocked values show "Not available", missing values "N/A", never 0; estimates carry `≈`;
- lenses whose layer has `display: false` in `layers.json` are listed but disabled, with the
  layer's reason as tooltip, and the lens cannot be switched to even by URL or script;
- city yields follow the gating of the layer behind them (science stays "… pending
  verification" while `layers.science.display` is false).

## What it renders

| Feature | Source |
| --- | --- |
| Terrain tiles (bevelled hexes with biome glyphs: conifers, canopies, fields, frost, reeds, peaks, city blocks, ripples) | `hex20.json` `biome` + `biome_order`, colours from `web/src/colors.ts` |
| Lenses: Terrain, GDP per person, Business density, Venture capital | `lens.gd`, a one-for-one port of `web/src/lens.ts` (same quantile breaks and legend) |
| Province, CMA borders and coastline | neighbour tests from `HexMap.tsx`, drawn as constant-width GPU lines (`border.gdshader`) |
| City markers and banners with gold / science / industry / growth yields | `map_features.json` `cities[].yields`; banner badge is CMA population from `regions.json` |
| University Wonders | `map_features.json` `wonders.items` (rank, citations received 2021–2025) |
| Global Innovation Cluster head offices (blue diamonds) | `map_features.json` `beacons.items`, only while `layers.cluster_beacons.display` |
| AI compute & infrastructure sites, BC only (orange squares, CC BY credit) | `map_features.json` `ai_compute.items`, only while `layers.ai_compute.display` |
| Science lens and science disclosures (government HQ, coverage) | `regions.json` metrics + `science_context.json`, only while `layers.science.display` |
| 10 km corridor insets (Windsor–Québec, BC coast, Calgary–Edmonton) | `hex10_*.json`, loaded on demand |
| Inspector (CMA / CA / economic region) | `regions.json`, `scores.json`, mirrors `Inspector.tsx` |
| "+ source" on every figure: publisher, table, vintage, fetch date, SHA-256, link | the metric's `source`, resolved against `provenance.json` (`scripts/provenance.gd`) |
| Sources & known gaps panel (top bar) | `provenance.json` inputs grouped by publisher; hidden layers, reasons and conditions, and caveats from `layers.json` |
| Compared with CMAs of similar size (median, n) | `regions.json`; population bands < 250k, 250k–500k, 500k–1M, > 1M; only `ok` values, estimates and N/A excluded (`scripts/peers.gd`) |
| Data vintage and source under each data lens's legend | most common `year` and `source` of the published values the lens colours |
| Compare two cities: "Compare with another city", then click a second one (or `?compare=535,537`) | `regions.json` values side by side, outlined in two colours; per figure: comparable, with care (estimate, different years or sources, older GDP boundaries) or cannot compare (N/A, Not available); `scripts/compare.gd` |
| Coverage grid in the Sources panel | counts of published, ≈, N/A and not-available values per figure and kind of place |
| Less motion (top bar; follows the system setting; `?motion=reduced`, `--less-motion`) | stops water, swells, the selection pulse and camera easing |
| Kiosk mode (`?kiosk=1`, `--kiosk`) | hides the 2D link, stores nothing, returns to the opening view after a quiet minute |
| EN / FR | `i18n.gd`, ported from `web/src/i18n.ts`; shares the `atlas-lang` preference with the React app on the web |

Hex geometry (`hex_geo.gd`) is the pointy-top axial layout of `web/src/hex.ts`:
x = d(q + r/2), y = 1.5·(d/√3)·r in Canada Albers metres. The scene works in kilometres with
y pointing down so float32 vertices stay precise.

## Layout

```
godot/
  project.godot          Godot 4.7, GL Compatibility renderer (required for Web)
  main.tscn              single root node; the scene is built in scripts/main.gd
  export_presets.cfg     "Web" -> ../web/public/godot/index.html, "Windows Desktop" -> build/windows/
  scripts/
    main.gd              scene, UI, selection, presets, URL params, window.atlas4x API, QA shots
    atlas_data.gd        bundle loader (fetch on Web, file read on desktop)
    hex_geo.gd hex_grid.gd mesh_build.gd   geometry, grid columns, GPU meshes
    lens.gd i18n.gd      ports of lens.ts / colors.ts / i18n.ts
    overlay.gd           cities, yield icons, Wonders, hover and selection outlines
    inspector.gd         region inspector panel
    map_camera.gd        smooth zoom-to-cursor, inertial drag, keys, trackpad gestures
  shaders/               terrain.gdshader, border.gdshader, sea.gdshader
```

## Open and run

Godot 4.7.1 (standard build, not .NET). On this machine it is at
`C:\Users\User\dev\tools\godot\Godot_v4.7.1-stable_win64.exe`.

```powershell
# open in the editor
& "C:\Users\User\dev\tools\godot\Godot_v4.7.1-stable_win64.exe" --path godot -e
# run directly (reads ../web/public/data)
& "C:\Users\User\dev\tools\godot\Godot_v4.7.1-stable_win64.exe" --path godot
```

User arguments after `--`: `--lang=fr`, `--lens=economy_gdp`, `--preset=qc_windsor`,
`--data-dir=<folder with hex20.json>`, `--qa-shots=<folder>` (saves national, corridor and
city screenshots, then quits).

Controls: drag to pan (with inertia), wheel / pinch to zoom toward the cursor, arrows or WASD
to pan, `+` / `-` to zoom, click a hex, city banner or Wonder to inspect.

## Offline checks

```powershell
& "C:\Users\User\dev\tools\godot\Godot_v4.7.1-stable_win64_console.exe" --headless --path godot --script res://tests/run_checks.gd
```

`tests/run_checks.gd` runs 91 checks against the real bundle with no network, browser or GPU and
exits 1 on any failure: bundle shape and hex geometry round trip; referential integrity (every
hex, city, Wonder, beacon, AI compute site, inset and score points at a region that exists);
display rules (blocked shows Not available, N/A never shows a number, estimates carry ≈, EN/FR
number formats, hidden layers keep yields pending); layer gating (every hidden layer has an English
and a French reason); provenance coverage (every published figure's source resolves to an input
with a SHA-256, URL and fetch time); the derived figures (lens classes, peer medians); comparison verdicts; and WCAG contrast of the palette and city banners. Pass
`-- --data-dir=<folder>` to check another bundle. Exports exclude `tests/`.

## Ideas adopted from Archive Argues With Itself

[archive-argues-with-itself](https://github.com/agentjakey/archive-argues-with-itself) (MIT) lets
people ask Canada's scanned public record a question and ties every sentence to its page; it puts two
records years apart side by side and says whether they can be compared. From it:

- comparison with an explicit verdict, never an implied one ("Compare with another city": comparable,
  with care, or cannot compare, per figure, with the reason; missing values are never compared with
  zero);
- its accessible design tokens: parchment text, dark gold, near-black ground, two comparison colours,
  Cinzel for headings and labels, Crimson Text with lining tabular figures for reading and numbers.
  The two font families ship in `fonts/` under the SIL Open Font License 1.1 (`fonts/OFL-*.txt`);
  colour values are from its MIT-licensed `design/tokens.css`. `tests/run_checks.gd` checks the WCAG
  contrast ratios (body text 7:1, other text 4.5:1), which caught 8 city-banner colours below 4.5:1;
  they were darkened;
- "less motion" and a kiosk mode that stores nothing and resets after a quiet minute;
- a coverage statement ("answers can draw on N of M documents"): here the coverage grid.

## Ideas adopted from qipu-pipeline

[qipu-pipeline](https://github.com/AbstractsMachine/qipu-pipeline) (AGPL-3.0, the pipeline behind
qipu.org) publishes municipal finance figures so anyone can rebuild and check them. No code was
copied; these ideas were reimplemented here:

- every published figure is traceable to its public source (their marts plus REPRODUCE.md; here the
  per-figure "+ source" chain and the Sources panel, built from `provenance.json`, nothing typed in);
- a sources page generated from the catalog, and an explicit list of known gaps (their
  `mart_*_sources` and `seed_*_known_gaps`; here the Sources & known gaps panel from `layers.json`);
- comparison with places of the same size by population band (their `mart_br_municipio_pares`;
  here "Compared with CMAs of similar size");
- layered, offline checks with pinned tools (their dbt test categories and offline CI; here
  `tests/run_checks.gd` with Godot 4.7.1).

## Export

Export templates for 4.7.1 must be installed once (Editor → Manage Export Templates, or the
official `Godot_v4.7.1-stable_export_templates.tpz` unpacked into
`%APPDATA%\Godot\export_templates\4.7.1.stable\`).

```powershell
# Web (single-threaded build, so no cross-origin isolation headers are needed)
& "C:\Users\User\dev\tools\godot\Godot_v4.7.1-stable_win64_console.exe" --headless --path godot --export-release "Web"
# Windows desktop; copy the bundle beside the exe so it can find it
& "C:\Users\User\dev\tools\godot\Godot_v4.7.1-stable_win64_console.exe" --headless --path godot --export-release "Windows Desktop"
Copy-Item -Recurse web\public\data godot\build\windows\data
```

The Web export (about 40 MB, mostly `index.wasm`) lands in `web/public/godot/` and is committed,
so a fresh clone's `npm run build` ships a working 4X view. Re-run the Web export and commit it
whenever `godot/` changes. It so Vite copies it into `dist/godot/` and the
React header's **4X view** link (`godot/index.html?lang=…&lens=…`) opens it. The 4X page
loads the bundle from `../data/`, the same files the React app serves.

```powershell
cd web; npm run build; npm run preview   # then open http://localhost:4173/godot/index.html
```

Exports exclude `godot/build/` (`exclude_filter="build/*"`), so the Windows build's data copy never
ends up inside the web pack.

Verified on 2026-11-30 with Godot 4.7.1 (re-run after merging main's science, beacon and AI compute
layers): 38 Playwright checks against `vite preview` pass with 0 console errors or warnings,
covering the React link, all six presets, every lens including refusal of hidden ones by URL and
script, all 5 cluster beacons and all visible AI compute sites (draw, hover tooltip, click
selects the right city or region, inspector line), the beacon gating-off case (Windows build with a
copy of the data where `cluster_beacons.display` is false), zoom buttons, wheel, drag, arrow/WASD
keys, the legend toggle, the inspector close button, EN/FR and the back link. Earlier run: Web export served by `vite preview`, 0 console
errors or warnings, about 60 fps at the national view; the React "4X view" link opens it with the
current language and lens; `?lens=science` and `atlas4x.lens("patents_ip")` are refused while those
layers are hidden. Screenshots in `qa/screenshots/`: `godot_national.png`, `godot_corridor_qc_windsor.png`,
`godot_city_inspector_toronto.png`, `godot_beacon_inspector_montreal.png`,
`godot_lens_science_corridor.png`, `godot_ai_compute_bc_coast.png`.

Headless Chromium screenshot tip: a capture taken while the page is idle can return a stale
WebGL frame; await a few `requestAnimationFrame`s in the page first.

The web export does not use the browser's gzip negotiation inside Godot (`accept_gzip = false`):
the browser already decompresses the JSON, and asking Godot to decompress again fails.

On the web the page also accepts `?lang=fr|en`, `?lens=<id>`, `?preset=<id>` and
`?select=<cma or er id>`, and exposes `window.atlas4x.{preset,select,lens,lang}` plus
`window.atlas4xState` for browser tests. `window.atlas4x.debug()` writes the camera, the on-screen
hit rectangles of beacons, compute sites, Wonders and banners, the tooltip, inspector, legend and
lens-menu text to `window.atlas4xDebug` (CSS pixels), so tests can click exact markers.

## Deploy to Cloudflare Workers

The whole site (2D atlas, 4X view and the data bundle) is served as an assets-only Worker named
`atlas-canadian-innovation` (the `name` in `web/package.json`). First deployed 2026-11-30 to
`https://atlas-canadian-innovation.these3remain.workers.dev` with the `cf` CLI (1.0.0-beta.29,
signed in with `cf auth login`; there is no Wrangler config in this repo).

```powershell
cd web; npm run deploy:workers     # npm run build, pack the 4X wasm, then: cf deploy ./dist
```

Workers static assets cap each file at 25 MiB, and `index.wasm` is about 38 MiB.
`web/scripts/pack-godot-for-workers.mjs` therefore gzips it in `dist/` to `godot/index.wasm-gz`
(about 9.7 MiB), removes the original from `dist/` and fails if any file is still over the limit.
The loader patch in `export_presets.cfg` (`html/head_include`) fetches `index.wasm-gz` and unpacks it
with the browser's `DecompressionStream`; where that file does not exist (local `npm run preview`)
it falls back to the plain `index.wasm`. `npm run build` itself is unchanged.

Custom domain: once the domain's zone is on Cloudflare, add it to the Worker (dashboard: Workers &
Pages, atlas-canadian-innovation, Settings, Domains & Routes, Add, Custom domain), or manage it in a
`cloudflare.config.ts` (`worker.domains`) so every deploy keeps it. The 4X view uses relative paths
(`../data/`), so it works unchanged on any host or path.
