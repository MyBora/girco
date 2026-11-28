import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// The build goes to dashboard/static, which dashboard/server.py serves. It is committed so the
// team can run the dashboard with Python only (no Node needed on demo day).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { outDir: "../static", emptyOutDir: true },
  server: { proxy: { "/api": "http://127.0.0.1:8100" } },
});
