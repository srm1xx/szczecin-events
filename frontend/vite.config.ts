import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "VITE_");
  return {
    plugins: [react()],
    server: {
      host: true,
      port: 5173,
      // file events from a Windows bind mount do not reach the container
      watch: env.VITE_POLL ? { usePolling: true, interval: 300 } : undefined,
      proxy: {
        "/api": env.VITE_API_PROXY ?? "http://localhost:8000",
      },
    },
  };
});
