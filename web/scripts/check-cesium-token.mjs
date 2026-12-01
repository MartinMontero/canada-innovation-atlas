// Says whether web/.env.local holds a Cesium ion token, without ever printing it:
//   node scripts/check-cesium-token.mjs
import { existsSync, readFileSync } from "node:fs";

const path = new URL("../.env.local", import.meta.url);
if (!existsSync(path)) {
  console.log("No web/.env.local: the 3D globe view will run without Cesium ion (open terrain and imagery only).");
  process.exit(0);
}
const line = readFileSync(path, "utf8").split(/\r?\n/).find((l) => l.startsWith("VITE_CESIUM_ION_TOKEN="));
const value = line ? line.slice("VITE_CESIUM_ION_TOKEN=".length).trim() : "";
if (!value) {
  console.log("web/.env.local has no VITE_CESIUM_ION_TOKEN value.");
  process.exit(1);
}
// Cesium ion tokens are JWTs: three base64url parts.
const looksLikeJwt = /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(value);
console.log(`Cesium ion token present (${value.length} characters, ${looksLikeJwt ? "JWT format" : "NOT in JWT format: check it"}).`);
process.exit(looksLikeJwt ? 0 : 1);
