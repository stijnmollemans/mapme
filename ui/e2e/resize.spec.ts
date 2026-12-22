import { expect, test } from "@playwright/test";

// Zooming in to 400% resizes the page while the graph is already drawn (WCAG 1.4.10).
test("the page still fits after the window becomes narrow", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");
  await page.getByLabel(/Plak modeluitvoer/).fill("<think>Eerst dit.\n\nWacht, nee.\n\nDus 5.</think>5");
  await page.getByRole("button", { name: "Inlezen" }).click();
  await expect(page.getByRole("img", { name: "Graaf" })).toBeVisible();
  await page.setViewportSize({ width: 320, height: 900 });
  await expect.poll(() => page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  )).toBeLessThanOrEqual(0);
  await expect.poll(async () => (await page.locator(".graph canvas").first().boundingBox())!.width)
    .toBeLessThanOrEqual(320);
});
