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

  // Annotate the step and check it survives in the list label.
  const details = page.getByRole("complementary");
  await details.getByLabel("Note").fill("check of the carry");
  await details.getByLabel("Label").selectOption("doubtful");
  await details.getByRole("button", { name: "Add note" }).click();
  await expect(options.nth(1)).toContainText("[doubtful]");

  // Raw text only after the warning has been confirmed.
  await details.getByRole("button", { name: "Show raw text" }).click();
  await expect(details.getByRole("alertdialog")).toBeVisible();
  await details.getByRole("button", { name: /I understand/ }).click();
  await expect(details.getByText("let me double-check", { exact: false })).toBeVisible();
  await page.screenshot({ path: "e2e-results/raw-optin.png", fullPage: true });
  await details.getByRole("button", { name: "Hide raw text" }).click();

  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("link", { name: "GraphML" }).click();
  expect((await download).suggestedFilename()).toMatch(/\.graphml$/);
});
