import { expect, test } from "@playwright/test";

test("the logo is a faint watermark behind the app", async ({ page }) => {
  const logo = page.waitForResponse(/logo-watermark.*\.webp/);
  await page.goto("/");
  expect((await logo).ok()).toBe(true);
  const style = await page.evaluate(() => {
    const s = getComputedStyle(document.body, "::before");
    return { opacity: Number(s.opacity), events: s.pointerEvents, layer: s.zIndex };
  });
  expect(style.opacity).toBeLessThanOrEqual(0.1);
  expect(style).toMatchObject({ events: "none", layer: "-1" });
});

test("the example fits one screen: question, answer, signals, graph and step", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(page.getByLabel(/Server-URL/)).toBeHidden();
  await page.screenshot({ path: "e2e-results/start.png" });
  await page.getByRole("button", { name: "Voorbeeld bekijken" }).click();

  const parts = [
    page.getByRole("heading", { name: /Wat is het totaal van deze kassabon/ }),
    page.locator("#answer"),
    page.getByRole("region", { name: "Signalen" }),
    page.getByRole("img", { name: "Graaf" }),
    page.getByRole("complementary"),
  ];
  for (const part of parts) await expect(part).toBeInViewport({ ratio: 0.99 });
  await expect(page.getByRole("button", { name: "Start" })).toBeHidden();
  await page.waitForTimeout(400);
  await page.screenshot({ path: "e2e-results/workspace.png" });

  await page.getByRole("button", { name: "Volgende stap" }).click();
  await expect(page.getByRole("complementary")).toContainText("Details: 2/6");

  for (const name of ["Inzoomen", "Uitzoomen", "Passend maken"])
    await page.getByRole("button", { name }).click();

  await page.getByRole("group", { name: "Staptypes" }).getByRole("button", { name: /Conclusie/ }).click();
  await expect(page.getByText("2 / 6 stappen")).toBeVisible();
});
