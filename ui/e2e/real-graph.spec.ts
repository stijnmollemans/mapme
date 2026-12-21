import { expect, test } from "@playwright/test";

const real = (name: string) =>
  new URL(`../../tests/fixtures/internals/real/${name}`, import.meta.url).pathname;

test("a real Qwen3-0.6B graph stays usable", async ({ page }) => {
  await page.goto("/");
  const start = Date.now();
  await page.getByLabel(/Attributiegraaf laden/).setInputFiles(real("qwen3_0.6b_nl_hoofdstad.json"));
  await expect(page.getByRole("img", { name: "Intern" })).toBeVisible();
  await expect(page.getByText(/knopen · /)).toBeVisible();
  expect(Date.now() - start).toBeLessThan(10_000);
  await expect(page.getByRole("note")).toContainText("mwhanna/qwen3-0.6b-transcoders-lowl0");
  await page.screenshot({ path: "e2e-results/real-graph.png", fullPage: true });
  await page.getByRole("slider").fill("0.5");
  await page.getByLabel("Als tabel").check();
  await expect(page.getByRole("table", { name: "Intern" }).getByRole("row").nth(1)).toBeVisible();
});
