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
| 10 km corridor insets (Windsor–Québec, BC coast, Calgary–Edmonton) | `hex10_*.json`, loaded on demand |
| Inspector (CMA / CA / economic region) | `regions.json`, `scores.json`, mirrors `Inspector.tsx` |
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

The Web export (about 40 MB, mostly `index.wasm`) lands in `web/public/godot/`, which is
git-ignored: run the export before `npm run build` when the 4X view should ship. It so Vite copies it into `dist/godot/` and the
React header's **4X view** link (`godot/index.html?lang=…&lens=…`) opens it. The 4X page
loads the bundle from `../data/`, the same files the React app serves.

```powershell
cd web; npm run build; npm run preview   # then open http://localhost:4173/godot/index.html
```

Verified on 2026-11-30 with Godot 4.7.1: Web export served by `vite preview`, 0 console
errors or warnings, about 60 fps at the national view; the React "4X view" link opens it with the
current language and lens; `?lens=science` and `atlas4x.lens("patents_ip")` are refused while those
layers are hidden. Screenshots: `qa/screenshots/godot_national.png`,
`godot_corridor_qc_windsor.png`, `godot_city_inspector_toronto.png`.

Headless Chromium screenshot tip: a capture taken while the page is idle can return a stale
WebGL frame; await a few `requestAnimationFrame`s in the page first.

The web export does not use the browser's gzip negotiation inside Godot (`accept_gzip = false`):
the browser already decompresses the JSON, and asking Godot to decompress again fails.

On the web the page also accepts `?lang=fr|en`, `?lens=<id>`, `?preset=<id>` and
`?select=<cma or er id>`, and exposes `window.atlas4x.{preset,select,lens,lang}` plus
`window.atlas4xState` for browser tests.
