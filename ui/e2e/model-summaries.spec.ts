import { createServer, type Server } from "node:http";
import { expect, test } from "@playwright/test";

/** Stands in for the local Ollama; the second step waits until the test lets it go. */
let ollama: Server;
let release: () => void;
let held: Promise<void>;

test.beforeEach(async () => {
  held = new Promise((ok) => { release = ok; });
  let calls = 0;
  ollama = createServer((req, res) => {
    if (req.url === "/api/tags") return res.end(JSON.stringify({ models: [{ name: "qwen3:8b" }] }));
    calls += 1;
    const answer = () => res.end(JSON.stringify({ response: "Telt de getallen op." }));
    if (calls === 2) void held.then(answer);
    else answer();
  });
  await new Promise<void>((ok) => ollama.listen(11434, "127.0.0.1", ok));
});
test.afterEach(() => { release(); ollama.close(); ollama.closeAllConnections(); });

test("a local model rewrites the summaries; stopping keeps the old ones", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel(/Plak modeluitvoer/).fill("<think>Eerst 17 + 25.\n\nDus het is 42.</think>42");
  await page.getByRole("button", { name: "Inlezen" }).click();
  await page.getByText("Samenvattingen", { exact: true }).click();
  const rewrite = page.getByRole("button", { name: "Herschrijven met model" });
  await rewrite.click();
  await expect(page.getByText("Bezig met stap 2/2")).toBeVisible();
  await page.getByRole("button", { name: "Stoppen" }).click();
  release();
  await expect(page.getByText("Bezig met stap")).toHaveCount(0);
  await expect(page.getByRole("complementary")).toContainText("Eerst 17 + 25.");

  await rewrite.click();
  await expect(page.getByRole("complementary")).toContainText("Telt de getallen op.");
  await expect(page.getByText("(2/2 samenvattingen door het model)")).toBeVisible();
  await page.getByRole("button", { name: "Standaard terugzetten" }).click();
  await expect(page.getByRole("complementary")).toContainText("Eerst 17 + 25.");
});
