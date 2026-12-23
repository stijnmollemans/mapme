import { expect, test } from "@playwright/test";

test.use({ locale: "fr-BE" });

for (const width of [320, 1440]) {
  test(`the French example works on a screen of ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await page.getByRole("button", { name: "Voir un exemple" }).click();
    await expect(page.getByRole("heading", { name: /Combien coûtent/ })).toBeVisible();
    await expect(page.getByRole("region", { name: "Signaux" })).toContainText("Calcul incorrect : 16 × 15 = 250");
    await expect(page.getByRole("note")).toContainText("Le raisonnement est une sortie du modèle");
    for (const tab of ["Graphe", "Liste", "Interne"]) {
      await page.getByRole("tab", { name: tab }).click();
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, tab).toBeLessThanOrEqual(0);
    }
    await page.getByRole("tab", { name: "Graphe" }).click();
    await page.waitForTimeout(400);
    await page.screenshot({ path: `e2e-results/french-${width}.png`, fullPage: width === 320 });
  });
}
