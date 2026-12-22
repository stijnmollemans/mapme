import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { expect, test } from "@playwright/test";

const RECEIPT = `<think>
De gebruiker vraagt het totaal van een kassabon met 6% en 21% btw.

Eerst de voeding: 3 × 2,50 = 7,50 euro. De btw daarop is 7,50 × 0,06 = 0,45 euro.

Dan de frisdrank: 12 × 1,20 = 14,40 euro. De btw is 14,40 * 0,21 = 3,24 euro.

Dus het totaal is 21,90 + 0,45 + 3,24 = 25,59 euro.

Wacht, ik moet de btw op frisdrank nakijken. 14,40 × 0,21 = 3,02 euro.

Dus het totaal is 21,90 + 0,45 + 3,02 = 25,37 euro.
</think>
Het totaal is 25,59 euro.`;

test("signals point to the wrong step, survive a reload and can be filtered", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Vraag").last().fill("Totaal van de kassabon?");
  await page.getByLabel(/Plak modeluitvoer/).fill(RECEIPT);
  await page.getByRole("button", { name: "Inlezen" }).click();

  const signals = page.getByRole("region", { name: "Signalen" });
  await expect(signals).toContainText("14,40 × 0,21 = 3,24 (verwacht 3,024)");
  await expect(signals).toContainText("Uitkomst 25,37 van deze conclusie staat niet in het antwoord");
  await signals.getByRole("button", { name: "Stap 3" }).click();
  const details = page.getByRole("complementary");
  await expect(details).toContainText("Details: 3/6");
  await expect(details).toContainText("van de redenering");
  await page.waitForTimeout(400);
  await page.screenshot({ path: "e2e-results/signals.png", fullPage: true });

  await page.getByLabel(/^Alleen/).selectOption("signals");
  await expect(page.getByText("3 / 6 stappen")).toBeVisible();
  await page.waitForTimeout(400);
  await page.screenshot({ path: "e2e-results/filter-graph.png", fullPage: true });
  await page.getByRole("tab", { name: "Lijst" }).click();
  await expect(page.getByRole("listbox").getByRole("option")).toHaveCount(3);
  await page.getByLabel("Zoeken").fill("frisdrank");
  await expect(page.getByRole("listbox").getByRole("option")).toHaveCount(1);
  await page.getByRole("button", { name: "Filter wissen" }).click();
  await expect(page.getByRole("listbox").getByRole("option")).toHaveCount(6);

  // A reload used to lose everything.
  await page.reload();
  await page.getByRole("button", { name: "Eerdere traces" }).click();
  await page.getByRole("button", { name: "Totaal van de kassabon?", exact: true }).first().click();
  await expect(signals).toContainText("Signalen (3)");
  await page.getByRole("button", { name: "Eerdere traces" }).click();
  await page.getByRole("button", { name: "Wissen: Totaal van de kassabon?" }).first().click();
  await expect(signals).toHaveCount(0);
});

test("stopping a run closes the connection to the model", async ({ page }) => {
  let closed = false;
  const ollama = createServer((_req, res) => {
    res.writeHead(200, { "Content-Type": "application/x-ndjson" });
    const timer = setInterval(() => res.write(
      `${JSON.stringify({ model: "m", message: { thinking: "denk ", content: "" }, done: false })}\n`), 50);
    res.on("close", () => { closed = true; clearInterval(timer); });
  });
  await new Promise<void>((ok) => ollama.listen(0, "127.0.0.1", ok));
  try {
    await page.goto("/");
    await page.getByText("Meer opties").click();
    await page.getByLabel(/Server-URL/).fill(`http://127.0.0.1:${(ollama.address() as AddressInfo).port}`);
    await page.getByLabel("Vraag").first().fill("Oneindig?");
    await page.getByRole("button", { name: "Start" }).click();
    await expect(page.getByText(/[1-9]\d* tekens redenering/)).toBeVisible();
    await page.getByRole("button", { name: "Stoppen" }).click();
    await expect(page.getByRole("button", { name: "Start" })).toBeEnabled();
    await expect(page.getByRole("alert")).toHaveCount(0);
    await expect.poll(() => closed, { timeout: 5000 }).toBe(true);
  } finally {
    ollama.closeAllConnections();
    ollama.close();
  }
});

test("a wrong intermediate result is followed to the answer", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Vraag").last().fill("3 broden van 2,50 (6%) en 12 blikjes van 1,20 (21%), plus 5 zakjes?");
  await page.getByLabel(/Plak modeluitvoer/).fill(RECEIPT);
  await page.getByRole("button", { name: "Inlezen" }).click();
  const figures = page.getByRole("region", { name: "Herkomst van de cijfers" });
  await expect(figures).toContainText("Berekend met een foute tussenuitkomst25,59");
  await expect(figures).toContainText("Uit de vraag, maar niet gebruikt5");
  await figures.getByRole("button", { name: "stap 4" }).click();
  await expect(page.getByRole("complementary")).toContainText("Details: 4/6");
  await page.screenshot({ path: "e2e-results/figures.png", fullPage: true });
});
