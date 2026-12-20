import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const trace = readFileSync(new URL("../../tests/fixtures/deepseek_r1_tags.txt", import.meta.url), "utf-8");

test("collapse and expand a phase of the spider diagram", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page.getByLabel("Taal").selectOption("en");
  await page.getByLabel(/Paste model output/).fill(trace);
  await page.getByRole("button", { name: "Read" }).click();

  const bar = page.getByRole("group", { name: "Phases" });
  const phase2 = bar.getByRole("button", { name: /Phase 2 · Correction/ });
  await expect(phase2).toHaveAttribute("aria-pressed", "false");
  await phase2.click();
  await expect(phase2).toHaveAttribute("aria-pressed", "true");
  await bar.getByRole("button", { name: "Collapse all" }).click();
  await expect(bar.getByRole("button", { name: /Phase 1/ })).toHaveAttribute("aria-pressed", "true");
  await bar.getByRole("button", { name: "Expand all" }).click();
  await expect(phase2).toHaveAttribute("aria-pressed", "false");
  await expect(page.getByRole("img", { name: "Graph" })).toBeVisible();
  expect(errors).toEqual([]);
});
