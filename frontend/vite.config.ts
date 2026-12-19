import { defineConfig } from "vitest/config";
import { fileURLToPath } from "node:url";

export default defineConfig({
  // Keep .env.local resolution stable whether Vite is launched from this
  // package directory or from the repository root.
  envDir: fileURLToPath(new URL(".", import.meta.url)),
  server: {
    port: 5173,
    host: "127.0.0.1",
    proxy: {
      "/ui": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/health": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/ready": { target: "http://127.0.0.1:8000", changeOrigin: false },
    },
  },
  test: {
    environment: "jsdom",
    environmentOptions: { jsdom: { url: "http://localhost/" } },
    // Let jsdom provide its in-memory Storage instead of Node 26's global.
    execArgv: Number(process.versions.node.split(".")[0]) >= 26 ? ["--no-experimental-webstorage"] : [],
  },
});
