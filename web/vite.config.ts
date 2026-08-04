import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Absolute base so deep client-side routes (e.g. /projects/import) load
  // their assets correctly: a relative "./assets/..." would resolve against
  // the current URL and 404 on direct navigation to a nested route.
  base: "/",
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
  },
  test: {
    environment: "node",
    globals: true,
  },
});
