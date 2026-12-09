import { defineConfig } from "@playwright/test";

const API_PORT = process.env.API_PORT ?? "8765";
const WEB_PORT = process.env.WEB_PORT ?? "5199";

// Starts the API (in-memory registry, rule parser: no database or API key needed) and the Vite dev server.
export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  use: { baseURL: `http://127.0.0.1:${WEB_PORT}` },
  webServer: [
    {
      command: `cd .. && CA_REGISTRY=memory CA_PARSER=rules PYTHONPATH=agent .venv/bin/uvicorn --factory api.app:create_app --port ${API_PORT}`,
      url: `http://127.0.0.1:${API_PORT}/api/health`,
      reuseExistingServer: !process.env.CI,
    },
    {
      command: `API_PORT=${API_PORT} WEB_PORT=${WEB_PORT} npm run dev -- --host 127.0.0.1 --strictPort`,
      url: `http://127.0.0.1:${WEB_PORT}`,
      reuseExistingServer: !process.env.CI,
    },
  ],
});
