// Copies Cesium's static runtime files (web workers, third-party wasm, textures, widget CSS) into
// public/cesium/ so the dev server, vite preview and the build all serve them at ./cesium/.
// public/cesium/ is git-ignored; this runs before `npm run dev` and `npm run build`.
import { cpSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

const src = new URL("../node_modules/cesium/Build/Cesium/", import.meta.url);
const dst = new URL("../public/cesium/", import.meta.url);
const version = JSON.parse(readFileSync(new URL("../node_modules/cesium/package.json", import.meta.url), "utf8")).version;
const stamp = new URL("VERSION", dst);
if (existsSync(stamp) && readFileSync(stamp, "utf8").trim() === version) process.exit(0);
mkdirSync(dst, { recursive: true });
for (const dir of ["Workers", "ThirdParty", "Assets", "Widgets"]) {
  cpSync(new URL(`${dir}/`, src), new URL(`${dir}/`, dst), { recursive: true });
}
writeFileSync(stamp, version + "\n");
console.log(`Cesium ${version} static files copied to public/cesium/`);
