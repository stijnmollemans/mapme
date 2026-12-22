import { expect, test } from "@playwright/test";

test("approve an analysis, change a step and see that the review is outdated", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Voorbeeld bekijken" }).click();
  const review = page.getByRole("region", { name: "Beoordeling" });
  await expect(review.getByRole("button", { name: "Afkeuren" })).toBeDisabled();
  await review.getByLabel("Naam").fill("An Peeters");
  await review.getByLabel(/^Opmerking/).fill("De btw op frisdrank klopt niet.");
  await review.getByRole("button", { name: "Afkeuren" }).click();
  await expect(review).toContainText("Afgekeurd door An Peeters");
  await expect(review).toContainText("De btw op frisdrank klopt niet.");
  await expect(page.locator(".badge", { hasText: "Afgekeurd" })).toBeVisible();
  await review.scrollIntoViewIfNeeded();
  await page.screenshot({ path: "e2e-results/review.png" });

  const details = page.getByRole("complementary");
  await details.getByLabel("Notitie", { exact: true }).fill("nakijken");
  await details.getByRole("button", { name: "Notitie toevoegen" }).click();
  await expect(review).toContainText("Beoordeel de analyse opnieuw");
  await expect(review.getByLabel("Naam")).toHaveValue("An Peeters");
  await review.getByRole("button", { name: "Goedkeuren" }).click();
  await expect(review).toContainText("Goedgekeurd door An Peeters");
  await review.getByRole("button", { name: "Intrekken" }).click();
  await expect(review).not.toContainText("Goedgekeurd");
});
