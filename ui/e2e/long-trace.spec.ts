import { expect, test } from "@playwright/test";

// 300 steps with a correction and a tangent every 7 steps: about 86 phases.
const PIECES = [
  "First I add the invoice lines of branch {i}.",
  "Wait, that is wrong, the credit note must be subtracted first.",
  "Let me double-check: the subtotal stays the same.",
  "Alternatively we could net the amounts per supplier.",
  "That doesn't work, the suppliers differ.",
  "I assume all amounts are excluding VAT.",
  "So the total for branch {i} is correct.",
];
const TRACE = `<think>${Array.from({ length: 300 }, (_, i) => PIECES[i % 7].replace("{i}", String(i))).join("\n\n")}</think>OK`;

test("a long trace stays usable: few phase buttons, collapse all, list view", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page.getByLabel("Taal").selectOption("en");
  await page.getByLabel(/Paste model output/).fill(TRACE);
  await page.getByRole("button", { name: "Read" }).click();
  await expect(page.getByText("· 300 steps")).toBeVisible({ timeout: 30_000 });

  const bar = page.getByRole("group", { name: "Phases" });
  await expect(bar.getByRole("button", { name: /^Phase \d+/ })).toHaveCount(12);
  const more = bar.getByRole("button", { name: /more phases/ });
  await expect(more).toHaveAttribute("aria-expanded", "false");
  await more.click();
  expect(await bar.getByRole("button", { name: /^Phase \d+/ }).count()).toBeGreaterThan(80);
  await bar.getByRole("button", { name: "Show fewer phases" }).click();
  await expect(bar.getByRole("button", { name: /^Phase \d+/ })).toHaveCount(12);

  await bar.getByRole("button", { name: "Collapse all" }).click();
  await expect(bar.getByRole("button", { name: /^Phase 1 / })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("tab", { name: "List" }).click();
  await expect(page.getByRole("listbox", { name: "List" }).getByRole("option")).toHaveCount(300);
  expect(errors).toEqual([]);
});
