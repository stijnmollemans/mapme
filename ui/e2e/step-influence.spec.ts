import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const trace = readFileSync(new URL("../../tests/fixtures/deepseek_r1_tags.txt", import.meta.url), "utf-8");

test("a step offers internal influence, behind consent and the extension", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel(/Plak modeluitvoer/).fill(trace);
  await page.getByRole("button", { name: "Inlezen", exact: true }).click();

  const details = page.getByRole("complementary");
  const section = details.getByRole("region", { name: "Interne invloed" });
  await section.getByRole("button", { name: "Interne invloed berekenen" }).click();
  await expect(section).toContainText('pip install "mapme[internals]"');
  await expect(section.getByRole("combobox")).toHaveValue("qwen3-0.6b");
  await expect(section.getByRole("button", { name: "Berekenen" })).toBeDisabled();
  await page.screenshot({ path: "e2e-results/step-influence.png", fullPage: true });
});
