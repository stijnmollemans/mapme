import { expect, test } from "@playwright/test";

const TRACE = `<think>${Array.from({ length: 60 }, (_, i) => `Eerst tel ik regel ${i} op.`).join("\n\n")}</think>Klaar`;

test("a chosen step of a long trace is brought close enough to read", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel(/Plak modeluitvoer/).fill(TRACE);
  await page.getByRole("button", { name: "Inlezen" }).click();
  const graph = page.getByRole("img", { name: "Graaf" });
  await expect(graph).toBeVisible();
  const zoom = () => graph.evaluate((el) =>
    (el as unknown as { _cyreg: { cy: { zoom(): number } } })._cyreg.cy.zoom());
  expect(await zoom()).toBeLessThan(0.5); // opens as an overview

  await page.getByRole("button", { name: "Volgende stap" }).click();
  await expect.poll(zoom).toBeCloseTo(0.8, 2);

  // A note redraws the graph; the view stays where the user left it.
  await page.getByLabel("Notitie", { exact: true }).fill("nakijken");
  await page.getByRole("button", { name: "Notitie toevoegen" }).click();
  await expect(page.locator(".annotations")).toContainText("nakijken");
  expect(await zoom()).toBeCloseTo(0.8, 2);

  await page.getByRole("button", { name: "Passend maken" }).click();
  expect(await zoom()).toBeLessThan(0.5);
});
