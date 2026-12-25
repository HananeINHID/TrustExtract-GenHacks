import { defineConfig } from "vite";

// Distribution builds never load developer .env files.
export default defineConfig({
  envDir: false,
  base: "/",
  build: { outDir: "dist", emptyOutDir: true },
});
