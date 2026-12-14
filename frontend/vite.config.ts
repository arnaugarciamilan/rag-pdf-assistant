import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
  },
  build: {
    // pdf.js (visor) ronda los 650 kB, pero se carga bajo demanda en su propio chunk.
    chunkSizeWarningLimit: 700,
  },
});
