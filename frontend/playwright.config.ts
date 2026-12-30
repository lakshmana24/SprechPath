import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "..");
const e2eTmpDir = path.join(__dirname, "e2e", ".tmp");
fs.mkdirSync(e2eTmpDir, { recursive: true });
if (!process.env.RUMZHI_E2E_DB) {
  process.env.RUMZHI_E2E_DB = path.join(
    e2eTmpDir,
    `e2e-${Date.now()}-${process.pid}.db`,
  );
}
const e2eDbPath = process.env.RUMZHI_E2E_DB;

const sampleWav = path.join(__dirname, "e2e", "fixtures", "german_sample.wav");
const backendPython =
  process.platform === "win32"
    ? path.join(repoRoot, "backend", ".venv", "Scripts", "python.exe")
    : path.join(repoRoot, "backend", ".venv", "bin", "python");

const backendPort = 8001;
const frontendPort = 5174;
const dbUrl = `sqlite:///${e2eDbPath.replace(/\\/g, "/")}`;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 45_000,
  expect: {
    timeout: 10_000,
  },
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        launchOptions: {
          args: [
            "--use-fake-device-for-media-stream",
            "--use-fake-ui-for-media-stream",
            `--use-file-for-fake-audio-capture=${sampleWav}`,
          ],
        },
      },
    },
  ],
  webServer: [
    {
      command: `"${backendPython}" -m uvicorn app.main:app --host 127.0.0.1 --port ${backendPort}`,
      cwd: path.join(repoRoot, "backend"),
      url: `http://127.0.0.1:${backendPort}/api/health`,
      reuseExistingServer: false,
      timeout: 30_000,
      env: {
        ...process.env,
        APP_ENV: "test",
        FAKE_PROVIDERS: "true",
        ALLOW_UNAPPROVED_CONTENT: "true",
        INVITE_CODES: "e2e-code1,e2e-code2",
        REGISTRATION_CODES: "e2e-reg1,e2e-reg2",
        TERMS_VERSION: "1",
        SECRET_KEY: "e2e-secret-key",
        MAX_CONCURRENT_SESSIONS: "3",
        LOGIN_RATE_LIMIT_MAX_ATTEMPTS: "100",
        DATABASE_URL: dbUrl,
        AUDIO_CACHE_DIR: path.join(e2eTmpDir, "audio_cache").replace(/\\/g, "/"),
        CORS_ORIGINS: `http://127.0.0.1:${frontendPort},http://localhost:${frontendPort}`,
      },
    },
    {
      command:
        process.platform === "win32"
          ? `npm.cmd run dev -- --host 127.0.0.1 --port ${frontendPort}`
          : `npm run dev -- --host 127.0.0.1 --port ${frontendPort}`,
      cwd: __dirname,
      url: `http://127.0.0.1:${frontendPort}`,
      reuseExistingServer: false,
      timeout: 30_000,
      env: {
        ...process.env,
        VITE_PORT: String(frontendPort),
        VITE_API_PROXY_TARGET: `http://127.0.0.1:${backendPort}`,
        VITE_WS_PROXY_TARGET: `ws://127.0.0.1:${backendPort}`,
        VITE_DISABLE_SPLASH: "1",
      },
    },
  ],
});
