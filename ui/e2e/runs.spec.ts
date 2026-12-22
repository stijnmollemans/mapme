import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { expect, test } from "@playwright/test";

test("one question, three runs: the odd answer stands out", async ({ page }) => {
  let calls = 0;
  const model = createServer((_req, res) => {
    calls += 1;
    const n = calls === 2 ? 41 : 42;
    res.end(`${JSON.stringify({ message: { thinking: `17 + 25, dus ${n}.`, content: `Het is ${n}.` }, done: true })}\n`);
  });
  await new Promise<void>((ok) => model.listen(0, "127.0.0.1", ok));
  try {
    await page.goto("/");
    const form = page.locator("form").filter({ hasText: "Model draaien" });
    await form.getByText("Meer opties").click();
    await form.getByLabel(/Server-URL/).fill(`http://127.0.0.1:${(model.address() as AddressInfo).port}`);
    await form.getByLabel("Vraag").fill("17 + 25?");
    await form.getByLabel("Aantal keer").selectOption("3");
    await form.getByRole("button", { name: "Start" }).click();
    const runs = page.getByRole("region", { name: "Zelfde vraag, meerdere runs" });
    await expect(runs).toContainText("(3)");
    await expect(runs).toContainText("2× 42");
    await expect(runs).toContainText("1× 41");
    await runs.getByRole("button", { name: "run 2" }).click();
    await expect(page.locator("#answer")).toContainText("Het is 41.");
    expect(calls).toBe(3);
  } finally {
    model.close();
    model.closeAllConnections();
  }
});
