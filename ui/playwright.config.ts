import { defineConfig } from "@playwright/test";

// End-to-end tests against the real Python server serving the built UI.
// Uses the system Chrome (no browser download needed); run `npm run build` first.
export default defineConfig({
  testDir: "e2e",
  use: { baseURL: "http://127.0.0.1:8766", channel: "chrome", locale: "nl-BE" },
  webServer: {
    command: "uv run --project .. mapme serve --port 8766",
    url: "http://127.0.0.1:8766/api/health",
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
