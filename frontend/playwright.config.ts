import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

const frontendRoot = process.cwd();
const pythonPath = process.env.SILICONIQ_PYTHON || path.resolve(frontendRoot, process.platform === "win32" ? "../.venv/Scripts/python.exe" : "../.venv/bin/python");
const python = process.env.SILICONIQ_PYTHON ? pythonPath : `"${pythonPath}"`;
const node = `"${process.execPath}"`;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 2 : undefined,
  reporter: [["list"], ["html", { outputFolder: "playwright-report", open: "never" }]],
  outputDir: "test-results",
  use: { baseURL: "http://127.0.0.1:3000", trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [
    { name: "Desktop Chrome", use: { ...devices["Desktop Chrome"] } },
    { name: "Mobile Chrome", use: { ...devices["Pixel 7"] } },
  ],
  webServer: [
    { command: `${python} -m uvicorn siliconiq.app:app --host 127.0.0.1 --port 8000`, cwd: path.resolve(frontendRoot, "../backend"), url: "http://127.0.0.1:8000/api/readyz", reuseExistingServer: !process.env.CI, timeout: 120_000, env: { CORS_ORIGINS: "http://127.0.0.1:3000", SILICONIQ_DATA_DIR: path.resolve(frontendRoot, "../.data"), SILICONIQ_DB_PATH: path.resolve(frontendRoot, "../.data/siliconiq.db"), SILICONIQ_SIGNING_KEY: path.resolve(frontendRoot, "../.data/passport-ed25519.pem") } },
    { command: `${node} node_modules/next/dist/bin/next start`, cwd: frontendRoot, url: "http://127.0.0.1:3000", reuseExistingServer: !process.env.CI, timeout: 120_000, env: { NEXT_PUBLIC_API_URL: "http://127.0.0.1:8000/api" } },
  ],
});
