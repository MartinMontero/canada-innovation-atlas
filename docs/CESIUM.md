# 3D globe view (Cesium): plan and groundwork

Status: groundwork done, view not built. The top bar shows "3D globe · NEXT" (disabled).

## What it adds

The same hex grid and lenses on a 3D globe: each hex raised by its lens value (class height, never
a made-up number: N/A and blocked hexes stay flat and grey), real terrain under it, and camera
"stories" that fly between places (Windsor–Québec corridor, BC coast, Calgary–Edmonton). It is a
third mode beside Innovation analysis (2D) and Economy map (Godot 4X), reading the same bundle in
`web/public/data/`; no new data and no backend.

## Groundwork in place

| Piece | Where | Checked by |
| --- | --- | --- |
| Canada Albers (ESRI:102001) ⇄ longitude/latitude, so hex centres and corners can be placed on a globe | `web/src/geo.ts` | `npm run check:geo`: agrees with pyproj on 14 real hex centres to under 1 mm |
| Token type and settings (camera start, extrusion scale) | `web/src/vite-env.d.ts`, `web/src/cesium/config.ts` | `tsc` in `npm run build` |
| Token present and well-formed, never printed | `web/.env.local` (git-ignored) | `npm run check:cesium-token` |
| Mode slot in the top bar | `web/src/components/Shell.tsx` | browser check at 390–1920 px |

`web/src/cesium/config.ts` is not imported yet, so the build tree-shakes it and the token is not in
`dist/` (checked by searching the build output for it).

## Token rule

`CLAUDE.md` says "no runtime API keys". The owner accepted one exception: a Cesium ion token with
read-only scope, restricted in the ion dashboard to the site's URLs. It ships inside the page by
design, as ion requires for browser apps. Never commit it, never log it, and load it only from the
lazily loaded globe chunk. Without the token the globe still works with open terrain and imagery.

## Build steps (next)

1. Add `cesium` pinned to an exact version (the pytest gate requires exact pins), loaded only by a
   lazily imported `GlobeView` so the 2D map's download size does not change.
2. Copy Cesium's static assets (Workers, Assets, Widgets) into `dist/` at build time and set
   `CESIUM_BASE_URL`; check every file stays under the 25 MiB Workers asset limit.
3. Build one `Primitive` of extruded hex polygons per lens (≈28,000 hexes; corners from `geo.ts`),
   with per-instance colours from `lens.ts` so classes and legend match the 2D map exactly.
4. Markers: University Wonders, cluster beacons and AI compute sites as billboards, gated by
   `layers.json` like the other views.
5. Inspector and legend reuse the 2D components; clicking a hex selects its CMA or region.
6. Verify in a browser (0 console errors, frame rate, phone fallback to the 2D map), then deploy.
