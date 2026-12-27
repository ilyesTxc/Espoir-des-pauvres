import { defineConfig, devices } from "@playwright/test";
import { randomBytes } from "node:crypto";
import { tmpdir } from "node:os";
import path from "node:path";

/**
 * The whole application, built and served by Django with the demo data and 10,000 items
 * (Backend/run_demo.sh), on a database of its own. The demo password is drawn for each run and
 * shared with the tests through the environment: none is written here.
 */
const port = 8123;
process.env.DEMO_PASSWORD ??= `e2e-${randomBytes(12).toString("hex")}`;
process.env.SQLITE_PATH ??= path.join(tmpdir(), "espoir-e2e.sqlite3");
process.env.CONFIRMATION_LINK_BASE_URL = `http://localhost:${port}/confirm/`;
// The variables of the server, also used by the shell helper of the tests (e2e/django.ts).
Object.assign(process.env, { DEBUG: "1", DB_ENGINE: "sqlite", PORT: String(port) });

export default defineConfig({
  testDir: "./e2e",
  workers: 1, // one shared database
  reporter: [["list"], ["html", { open: "never" }]],
  use: { baseURL: `http://localhost:${port}`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "../Backend/run_demo.sh --reset --items 10000",
    url: `http://localhost:${port}/app/`,
    timeout: 180_000,
    reuseExistingServer: false,
  },
});
