import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Static site: data is read from /data/*.json at runtime (web/public/data), no backend.
export default defineConfig({
  plugins: [react()],
  base: "./",
  build: { target: "es2022", sourcemap: false, chunkSizeWarningLimit: 600 },
});
