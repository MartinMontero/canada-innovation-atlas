// Settings for the Cesium 3D globe view (docs/CESIUM.md).
//
// Imported only by components/GlobeView.tsx, which App loads lazily: the token and Cesium live in
// the GlobeView chunk, never in the main bundle, so visitors who stay on the 2D map download neither.

/** Public, read-only, URL-restricted Cesium ion token (web/.env.local), or null when absent. */
export const CESIUM_ION_TOKEN: string | null = import.meta.env.VITE_CESIUM_ION_TOKEN?.trim() || null;

/** Camera start: the southern half of Canada, where the measured places are, seen at an angle. */
export const CANADA_VIEW = { west: -128, south: 42, east: -60, north: 60 } as const;

/** Extrusion scale for hexes raised by a lens value: tallest class height, in metres. */
export const MAX_EXTRUSION_M = 250_000;
