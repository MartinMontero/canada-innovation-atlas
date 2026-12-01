// Checks web/src/geo.ts (Canada Albers <-> lon/lat) against pyproj on real hex20 centres:
//   node scripts/check-geo.mjs      (Node 22.18+ runs the .ts import directly)
// Reference points: [x, y, lon, lat], made with pyproj Transformer ESRI:102001 -> EPSG:4326.
import { toAlbers, toLonLat } from "../src/geo.ts";

const REF = [[1090000.0, 329089.653, -83.047876051, 42.06823298], [1420000.0, 1143153.533, -76.559352165, 48.561925937], [560000.0, 1350999.63, -87.793418633, 51.98086446], [-1380000.0, 1558845.727, -116.621793011, 52.236686895], [-1370000.0, 1749371.316, -117.358215416, 53.882768705], [-1440000.0, 1939896.904, -119.362623823, 55.282238191], [1420000.0, 2147743.001, -71.768542535, 57.074697418], [1960000.0, 2390230.114, -61.885696384, 57.010407592], [-30000.0, 2684678.752, -96.624403635, 64.112964539], [-230000.0, 2961806.881, -101.226339314, 66.488946186], [1310000.0, 3238935.01, -65.390664187, 66.332383844], [-1570000.0, 3585345.172, -135.874471613, 67.842232115], [560000.0, 4780460.229, -65.130967087, 82.594914965], [630000.0, 4797780.737, -61.433586522, 82.392098735]];
const R = 6371008.8;
let worstInv = 0;
let worstFwd = 0;
for (const [x, y, lon, lat] of REF) {
  const [lo, la] = toLonLat(x, y);
  const dLat = (la - lat) * Math.PI / 180;
  const dLon = (lo - lon) * Math.PI / 180 * Math.cos(lat * Math.PI / 180);
  worstInv = Math.max(worstInv, Math.hypot(dLat, dLon) * R);
  const [fx, fy] = toAlbers(lon, lat);
  worstFwd = Math.max(worstFwd, Math.hypot(fx - x, fy - y));
}
console.log(`${REF.length} hex centres: inverse max error ${worstInv.toFixed(4)} m, forward max error ${worstFwd.toFixed(4)} m`);
if (worstInv > 1 || worstFwd > 1) {
  console.error("geo.ts disagrees with pyproj by more than 1 m");
  process.exit(1);
}
