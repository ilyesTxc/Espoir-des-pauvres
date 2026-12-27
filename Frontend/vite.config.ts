import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig(({ command }) => ({
  // Built files are served by Django under /static/spa/ (config/settings.py, FRONTEND_DIST).
  base: command === "build" ? "/static/spa/" : "/",
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    // Same origin for the browser: the session and CSRF cookies work as in production.
    proxy: { "/api": { target: "http://localhost:8000", changeOrigin: false } },
  },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    include: ["src/**/*.test.{ts,tsx}"],
  },
}));
