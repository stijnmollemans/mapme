import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Static demo without a server; run through scripts/build_demo.py, which adds data.json.
export default defineConfig({
  root: "demo",
  plugins: [react()],
  build: { outDir: "../demo-dist", emptyOutDir: true, assetsInlineLimit: 1_000_000, chunkSizeWarningLimit: 10_000 },
});
