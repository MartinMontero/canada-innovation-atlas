# 3D globe view (Cesium)

Status: live as "3D globe · BETA" in the top bar (or `?view=globe`), Cesium 1.147.0.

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

## How it is built

- `web/src/components/GlobeView.tsx`, loaded with `React.lazy` only when the globe opens. The main
  bundle stays about 300 kB; the globe chunk is about 4.2 MB (1.1 MB gzipped) and holds Cesium and
  the token.
- Cesium's static files (workers, wasm, textures, widget CSS, about 8 MB) are copied from
  `node_modules` to `web/public/cesium/` by `scripts/copy-cesium-assets.mjs` before `dev` and
  `build` (git-ignored); `CESIUM_BASE_URL` points there.
- With a token: Cesium World Terrain and ion world imagery. Without one (empty
  `VITE_CESIUM_ION_TOKEN`): the Natural Earth II texture shipped with Cesium and no ion requests.
- Hexes: one `Primitive` of extruded `PolygonGeometry` per lens, corners from `geo.ts`. Height is the
  legend class (class 1 to 5 of 5 rises to 250 km in equal steps); grey "no ranked value" hexes stay
  4 km high; the terrain lens draws no hexes (the imagery is the terrain). Venture capital is
  provincial, so whole provinces rise.
- Markers: University Wonders, cluster beacons and AI compute sites as points, gated by `layers.json`;
  CMA names as labels that fade in by population as the camera comes closer.
- Hover shows the place, province and lens value; a click opens the same inspector as the 2D map
  and turns the place's hexes gold. Places and search fly the camera (tilted view from the south;
  steeper and further back on portrait screens; no animation under reduced motion).

## Checks (2026-11-30)

Browser runs against `vite preview`: with the token, every lens builds in 2–6 s, hover and click
select the right place, places fly correctly, switching 2D ⇄ globe keeps `?view=`, 0 console errors
and no failed requests; with the token blanked, the globe renders on Natural Earth II with 0 ion
requests; phone (390 px) fits. The token is only in the GlobeView chunk.

## Known limits

- Cameras centre on the whole screen, so a region can sit behind the legend or the right-hand panel
  (drag or close the panel).
- The 10 km corridor grids are 2D only; on the globe the corridor buttons just move the camera.
