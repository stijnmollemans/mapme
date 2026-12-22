import { createServer, type Server } from "node:http";
import { expect, test } from "@playwright/test";

/** Stands in for the local Ollama: the first variant is right, later ones repeat the error. */
let ollama: Server;
test.beforeEach(async () => {
  let calls = 0;
  ollama = createServer((req, res) => {
    if (req.url === "/api/tags") return res.end(JSON.stringify({ models: [{ name: "qwen3:8b" }] }));
    if (req.url === "/api/show") return res.end(JSON.stringify({ template: "<|im_start|><think>" }));
    calls += 1;
    const n = calls === 1 ? 42 : 41;
    res.end(`${JSON.stringify({ response: `Dus het is ${n}.</think>Het is ${n}.` })}\n`);
  });
  await new Promise<void>((ok) => ollama.listen(11434, "127.0.0.1", ok));
});
test.afterEach(() => { ollama.close(); ollama.closeAllConnections(); });

test("correct a step, see that the answer changes and open the variant", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Vraag").last().fill("Hoeveel is 17 + 25?");
  await page.getByLabel(/Plak modeluitvoer/).fill("<think>Eerst 17 + 25 = 41.\n\nDus het is 41.</think>Het is 41.");
  await page.getByRole("button", { name: "Inlezen" }).click();
  const details = page.getByRole("complementary");
  await details.getByText("Wat als deze stap anders was?").click();
  await expect(details.getByLabel("Model")).toHaveValue("qwen3:8b");
  await details.getByLabel("Vervang deze stap door").fill("Eerst 17 + 25 = 42.");
  await details.getByRole("button", { name: "Variant starten" }).click();
  const results = details.getByRole("region", { name: "Varianten van deze stap" });
  await expect(results).toContainText("variant 1 (eigen tekst): 42 · andere uitkomst");

  await details.getByLabel("Vervang deze stap door").fill("");
  await details.getByLabel("Aantal keer").selectOption("2");
  await details.getByRole("button", { name: "Variant starten" }).click();
  await expect(results).toContainText("variant 3 (opnieuw): 41 · zelfde uitkomst");
  await results.scrollIntoViewIfNeeded();
  await details.screenshot({ path: "e2e-results/what-if.png" });

  await results.getByRole("button", { name: "variant 1" }).click();
  await expect(page.getByText("variant vanaf stap 1")).toBeVisible();
  await expect(page.getByRole("region", { name: "Antwoord", exact: true })).toContainText("Het is 42.");
  await page.getByRole("button", { name: "Naar het origineel" }).click();
  await expect(page.getByRole("region", { name: "Antwoord", exact: true })).toContainText("Het is 41.");
});
