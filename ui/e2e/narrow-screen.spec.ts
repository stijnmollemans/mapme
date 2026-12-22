import { expect, test } from "@playwright/test";

const LONG = "Bedrijfsvoorheffingsberekeningsmethodiekbeschrijving_".repeat(3);
const TRACE = `<think>Eerst ${LONG} bekijken.\n\nWacht, dat klopt niet.\n\nDus 5.</think>${LONG} 5`;

// WCAG 2.1 AA, 1.4.10 (spec N5): no sideways scrolling at 320 px, which is also 400% zoom.
for (const width of [320, 390, 1024]) {
  test(`the page fits a screen of ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/");
    const overflow = () =>
      page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    for (let i = 0; i < 2; i++) {
      if (i > 0) await page.getByRole("button", { name: "Nieuwe analyse" }).click();
      await page.getByLabel(/Plak modeluitvoer/).fill(TRACE);
      await page.getByRole("button", { name: "Inlezen" }).click();
      await expect(page.getByLabel(/Plak modeluitvoer/)).toHaveValue("");
    }
    for (const tab of ["Graaf", "Lijst", "Vergelijken", "Intern"]) {
      await page.getByRole("tab", { name: tab }).click();
      expect(await overflow(), tab).toBeLessThanOrEqual(0);
    }
  });
}
