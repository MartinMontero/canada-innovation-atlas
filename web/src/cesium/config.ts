// Settings for the planned Cesium 3D globe view (docs/CESIUM.md).
//
// NOT imported by the app yet, so the build tree-shakes it and the token never ships until the
// globe view uses it. When that view lands, import this module only from the lazily loaded globe
// chunk, so visitors who never open the globe never download Cesium or the token.

/** Public, read-only, URL-restricted Cesium ion token (web/.env.local), or null when absent. */
export const CESIUM_ION_TOKEN: string | null = import.meta.env.VITE_CESIUM_ION_TOKEN?.trim() || null;

/** Camera start: Canada seen from above, centred near the population-weighted middle. */
export const CANADA_VIEW = { lon: -96, lat: 56, heightM: 6_500_000 } as const;

/** Extrusion scale for hexes raised by a lens value: tallest class height, in metres. */
export const MAX_EXTRUSION_M = 250_000;
