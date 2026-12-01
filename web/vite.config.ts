import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Static site: data is read from /data/*.json at runtime (web/public/data), no backend.
export default defineConfig({
  plugins: [react()],
  base: "./",
  build: { target: "es2022", sourcemap: false, // GlobeView (Cesium, ~4.2 MB) is a lazy chunk loaded only by the 3D globe; the main bundle stays ~300 kB.
  chunkSizeWarningLimit: 4500 },
});
