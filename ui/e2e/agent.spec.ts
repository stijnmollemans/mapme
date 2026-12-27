import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const RUN = readFileSync("../docs/examples/agent-run.json", "utf-8");

test("an agent run shows turns, tools and what went wrong", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel(/Plak modeluitvoer/).fill(RUN);
  await page.getByRole("button", { name: "Inlezen" }).click();

  await expect(page.getByRole("heading", { name: /nightly export of project 4412/ })).toBeVisible();
  const signals = page.getByRole("region", { name: "Signalen" });
  await expect(signals).toContainText("De tool gaf een fout terug");
  await expect(signals).toContainText("Herhaalt stap 4 (1×)");
  await expect(signals).toContainText("Het getal 35 staat niet in de vraag of de redenering");
  await expect(page.getByRole("region", { name: "Herkomst van de cijfers" })).toContainText("Uit een toolresultaat");
  await page.waitForTimeout(400);
  await page.screenshot({ path: "e2e-results/agent-graph.png", fullPage: true });

  const turns = page.getByRole("group", { name: "Beurten" });
  await expect(turns.getByRole("button", { name: /^Beurt \d/ })).toHaveCount(4);
  await turns.getByRole("button", { name: "Beurt 2 (3)" }).click();
  await expect(turns.getByRole("button", { name: "Beurt 2 (3)" })).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("tab", { name: "Lijst" }).click();
  await page.getByRole("option", { name: /Toolresultaat · get_queue/ }).first().click();
  const details = page.getByRole("complementary");
  await expect(details).toContainText("get_queue");
  await expect(details).toContainText("resultaat van");
  await expect(details).not.toContainText("Wat als");
  await page.waitForTimeout(400);
  await page.screenshot({ path: "e2e-results/agent-list.png", fullPage: true });
});
