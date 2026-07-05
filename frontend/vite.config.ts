import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Proxy gateway API calls to the FastAPI backend during local development.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/v1": "http://localhost:8000",
      "/health": "http://localhost:8000",
    },
  },
});
