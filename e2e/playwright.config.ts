import { defineConfig } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";

const databasePath = join(tmpdir(), `f1fh-e2e-${randomUUID()}.db`);
const databaseUrl = `sqlite+pysqlite:///${databasePath.replaceAll("\\", "/")}`;
const cleanupToken = randomUUID();
process.env.F1FH_E2E_DATABASE_PATH = databasePath;
process.env.F1FH_E2E_CLEANUP_TOKEN = cleanupToken;

export default defineConfig({
  testDir: ".",
  globalTeardown: "./global-teardown.ts",
  timeout: 30_000,
  use: {
    baseURL: "http://127.0.0.1:5173",
    channel: "msedge",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: [
        "..\\.venv\\Scripts\\python.exe -m app.e2e_server",
        `--database "${databasePath}"`,
        "--now 2026-09-08T12:00:00Z",
      ].join(" "),
      cwd: "../backend",
      env: {
        F1FH_DATABASE_URL: databaseUrl,
        F1FH_E2E_CLEANUP_TOKEN: cleanupToken,
      },
      url: "http://127.0.0.1:8000/api/health",
      reuseExistingServer: false,
    },
    {
      command: "npm run dev -- --port 5173",
      cwd: "../frontend",
      url: "http://127.0.0.1:5173",
      reuseExistingServer: false,
    },
  ],
});
