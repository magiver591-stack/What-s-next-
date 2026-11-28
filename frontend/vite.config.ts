import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev: `npm run dev` on :5173 proxies /api to the FastAPI backend on :8000.
// Build: `npm run build` writes dist/, which FastAPI serves at /app.
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": { target: process.env.WHATSNEXT_API ?? "http://127.0.0.1:8000", changeOrigin: true } },
  },
});
