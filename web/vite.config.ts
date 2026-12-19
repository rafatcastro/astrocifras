import { alphaTab } from "@coderline/alphatab-vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  // O plugin do alphaTab copia a fonte das notas e o soundfont para public/ e empacota o worker do player.
  plugins: [react(), alphaTab()],
  build: { chunkSizeWarningLimit: 2500 },
  server: { port: 5175, proxy: { "/api": "http://127.0.0.1:7788" } },
});
