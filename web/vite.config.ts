/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

// Le backend FastAPI tourne sur le port 8000 : le proxy évite tout souci de CORS.
const BACKEND = process.env.PLATICAME_BACKEND ?? "http://127.0.0.1:8000";
// Écoute sur la machine seule par défaut. Pour ouvrir le front (et l'API relayée) au réseau
// local, il faut le demander : PLATICAME_WEB_HOST=0.0.0.0 npm run dev.
const HOST = process.env.PLATICAME_WEB_HOST || "127.0.0.1";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    host: HOST,
    port: 5173,
    proxy: { "/api": { target: BACKEND, changeOrigin: true } },
  },
  preview: {
    host: HOST,
    port: 4173,
    proxy: { "/api": { target: BACKEND, changeOrigin: true } },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
