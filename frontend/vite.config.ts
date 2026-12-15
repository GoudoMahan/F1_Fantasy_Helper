import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const decisions = "../docs/research/2026/decision_policy.csv";

export default defineConfig({
  plugins: [react()],
  server: {
    // Vite checks the raw module id as well as the underlying file.
    fs: { allow: [".", decisions, decisions + "?raw"] },
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
  },
});

