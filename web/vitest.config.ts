import { defineConfig } from "vitest/config";

// Unit tests for the site helpers and the Ask Worker. Worker code is tested with stubbed bindings
// (Vectorize has no local simulation), so a plain Node environment is enough.
export default defineConfig({
  test: { include: ["src/**/*.test.ts", "worker/**/*.test.ts"], environment: "node" },
});
