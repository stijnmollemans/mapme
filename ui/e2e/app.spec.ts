import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const trace = readFileSync(new URL("../../tests/fixtures/deepseek_r1_tags.txt", import.meta.url), "utf-8");

test("import a DeepSeek-R1 trace and explore it", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Taal").selectOption("en");
  await page.getByLabel(/Paste model output/).fill(trace);
  await page.getByRole("button", { name: "Read" }).click();

  await expect(page.getByRole("note")).toContainText("not a proven account");
  await expect(page.getByRole("img", { name: "Graph" })).toBeVisible();
  await expect(page.getByText("The answer is **42**.", { exact: true })).toBeVisible();
  await expect(page.getByLabel(/Paste model output/)).toHaveValue("");
  await page.screenshot({ path: "e2e-results/graph.png", fullPage: true });

  await page.getByRole("tab", { name: "List" }).click();
  const list = page.getByRole("listbox", { name: "List" });
  const options = list.getByRole("option");
  await expect(options).toHaveCount(2);
  await list.focus();
  await page.keyboard.press("ArrowDown");
  await expect(options.nth(1)).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("complementary")).toContainText("Correction");

  // Raw reasoning must not appear anywhere in the page (spec N3).
  await expect(page.getByText("let me double-check", { exact: false })).toHaveCount(0);

  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "GRAPHML" }).click();
  expect((await download).suggestedFilename()).toMatch(/\.graphml$/);
});
