// Prepares web/dist for Cloudflare Workers static assets, which cap each file at 25 MiB.
// The Godot 4X export's index.wasm (~39 MB) is gzipped to index.wasm-gz (an extension Cloudflare
// serves as plain bytes, so the browser does not auto-decompress it) and the original is removed
// from dist/. The loader patch in godot/export_presets.cfg (html/head_include) unpacks it in the
// browser with DecompressionStream. Then every file in dist/ is checked against the limit.
import { createReadStream, createWriteStream, existsSync, readdirSync, statSync, unlinkSync } from "node:fs";
import { join, relative } from "node:path";
import { pipeline } from "node:stream/promises";
import { constants, createGzip } from "node:zlib";

const DIST = new URL("../dist/", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
const LIMIT = 25 * 1024 * 1024;
const wasm = join(DIST, "godot", "index.wasm");
const packed = `${wasm}-gz`;

if (existsSync(wasm)) {
  await pipeline(createReadStream(wasm), createGzip({ level: constants.Z_BEST_COMPRESSION }), createWriteStream(packed));
  const before = statSync(wasm).size;
  unlinkSync(wasm);
  console.log(`godot/index.wasm ${(before / 1048576).toFixed(1)} MiB -> index.wasm-gz ${(statSync(packed).size / 1048576).toFixed(1)} MiB`);
} else if (!existsSync(packed)) {
  console.error("dist/godot/index.wasm not found: run `npm run build` first (and the Godot Web export).");
  process.exit(1);
}

const tooBig = [];
let files = 0;
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    const st = statSync(p);
    if (st.isDirectory()) walk(p);
    else {
      files++;
      if (st.size > LIMIT) tooBig.push(`${relative(DIST, p)} (${(st.size / 1048576).toFixed(1)} MiB)`);
    }
  }
};
walk(DIST);
if (tooBig.length) {
  console.error(`Files over the 25 MiB Workers static asset limit:\n  ${tooBig.join("\n  ")}`);
  process.exit(1);
}
console.log(`dist/ ready for Workers: ${files} files, all under 25 MiB.`);
