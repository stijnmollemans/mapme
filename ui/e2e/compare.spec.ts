import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const fixture = (name: string) =>
  readFileSync(new URL(`../../tests/fixtures/${name}`, import.meta.url), "utf-8");

test("compare two traces of the same question", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Taal").selectOption("en");
  for (const name of ["deepseek_r1_tags.txt", "qwen3_open_template.txt"]) {
    if (name.startsWith("qwen3")) await page.getByRole("button", { name: "New analysis" }).click();
    await page.getByLabel("Question").last().fill("What is 17 + 25?");
    await page.getByLabel(/Paste model output/).fill(fixture(name));
    await page.getByRole("button", { name: "Read" }).click();
    await expect(page.getByLabel(/Paste model output/)).toHaveValue("");
  }

  await page.getByRole("tab", { name: "Compare" }).click();
  const table = page.getByRole("table", { name: "Steps per type" });
  await expect(table).toBeVisible();
  await expect(page.getByRole("region", { name: "Trace A" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Trace B" })).toBeVisible();
  await expect(page.getByText(/different questions/)).toHaveCount(0);
  await page.screenshot({ path: "e2e-results/compare.png", fullPage: true });
});
