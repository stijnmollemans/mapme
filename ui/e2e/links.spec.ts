import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const trace = JSON.parse(
  readFileSync(new URL("../../tests/fixtures/live/deepseek_r1_1.5b_receipt.json", import.meta.url), "utf-8"),
);

test("the total builds on both subtotals, and the diagram can show it (spec-verbanden)", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page.getByLabel(/Plak modeluitvoer/).fill(`<think>\n${trace.thinking}\n</think>\n${trace.answer}`);
  await page.getByRole("button", { name: "Inlezen" }).click();

  const view = page.getByRole("group", { name: "Weergave" });
  await expect(view.getByRole("button", { name: "Volgorde" })).toHaveAttribute("aria-pressed", "true");
  await view.getByRole("button", { name: "Verbanden" }).click();
  await expect(view.getByRole("button", { name: "Verbanden" })).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("tab", { name: "Lijst" }).click();
  await page.locator("#step-n9").click();
  const details = page.getByRole("complementary");
  await expect(details).toContainText("volgt uit #8 (cijfer 17.424)");
  await expect(details).toContainText("volgt uit #4 (cijfer 7.95)");
  await page.locator("#step-n5").click();
  await expect(details).toContainText("komt na #4 (geen verband gevonden)");

  await page.getByRole("tab", { name: "Graaf" }).click(); // the choice of view is kept
  await expect(view.getByRole("button", { name: "Verbanden" })).toHaveAttribute("aria-pressed", "true");
  await page.waitForTimeout(400);
  await page.screenshot({ path: "e2e-results/links.png", fullPage: true });
  expect(errors).toEqual([]);
});
