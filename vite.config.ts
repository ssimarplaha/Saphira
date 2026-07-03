import { defineConfig } from "vite";

export default defineConfig({
  root: "frontend",
  build: {
    outDir: "../src/athena/dashboard/static",
    emptyOutDir: false,
  },
  test: {
    environment: "node",
  },
});
