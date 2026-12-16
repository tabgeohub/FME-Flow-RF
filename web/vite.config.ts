import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const env = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env ?? {};
const apiTarget = env.FME_API_TARGET || "http://127.0.0.1:8000";
const webPort = Number(env.FME_WEB_PORT || 5173);

export default defineConfig({
  plugins: [react()],
  server: {
    port: webPort,
    proxy: {
      "/api": {
        target: apiTarget,
        changeOrigin: true,
        timeout: 600000,
        configure(proxy) {
          proxy.on("error", (_err, _req, res) => {
            const socket = res as { writeHead?: (code: number, headers: Record<string, string>) => void; end?: (body: string) => void; headersSent?: boolean };
            if (socket.headersSent || typeof socket.writeHead !== "function") return;
            socket.writeHead(503, { "Content-Type": "application/json" });
            socket.end?.(
              JSON.stringify({
                ok: false,
                action_id: "",
                summary: `The local API at ${apiTarget} is not running.`,
                hint: "Start it with: py -m uvicorn app:app --app-dir server --reload --port 8000",
              }),
            );
          });
        },
      },
    },
  },
});
