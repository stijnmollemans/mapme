import { expect, test } from "@playwright/test";

const TEXT = [
  "<think>De gebruiker vraagt de btw op een boek in België.",
  "Ik denk dat het 21 procent is.",
  "Wacht, dat klopt niet: boeken hebben een verlaagd tarief.",
  "Dus het tarief is 6 procent.</think>De btw op een boek is 6 procent.",
].join("\n\n");

// The model run itself needs the extension, so its outcome is added to the imported trace.
for (const width of [320, 1024, 1440]) {
  test(`the effect of each step is readable at ${width} px (spec-fase6 L2)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.route("**/api/import", async (route) => {
      const response = await route.fetch();
      const trace = await response.json();
      const [a, b, c, last] = trace.nodes.map((n: { id: string }) => n.id);
      trace.internals = {
        graphs: [],
        step_influence: {
          [last]: [
            { step: "prompt", share: 0.2 }, { step: a, share: 0.35 },
            { step: b, share: 0.43 }, { step: c, share: 0.02 },
          ],
        },
        step_effects: { [last]: { probability: 0.15, without: { [a]: 0.94, [b]: 0.0003, [c]: 0.18 } } },
      };
      await route.fulfill({ response, json: trace });
    });
    await page.goto("/");
    await page.getByLabel(/Plak modeluitvoer/).fill(TEXT);
    await page.getByRole("button", { name: "Inlezen", exact: true }).click();
    await page.getByRole("tab", { name: "Lijst" }).click();
    await page.getByRole("listbox").getByRole("option").last().click();

    const section = page.getByRole("region", { name: "Interne invloed" });
    await expect(section.getByRole("row").nth(2)).toContainText("werkt tegen 15% → 94%");
    await expect(section.getByRole("row").nth(3)).toContainText("helpt 15% → 0%");
    await expect(section.getByRole("row").nth(4)).toContainText("weinig effect 15% → 18%");

    // No word may be broken over two lines, and the table stays inside its panel.
    const broken = await section.locator("table").evaluate((table) => {
      const words: string[] = [];
      const walker = document.createTreeWalker(table, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const node = walker.currentNode;
        for (const m of (node.textContent ?? "").matchAll(/\S+/g)) {
          const range = document.createRange();
          range.setStart(node, m.index);
          range.setEnd(node, m.index + m[0].length);
          if (new Set([...range.getClientRects()].map((r) => Math.round(r.top))).size > 1) words.push(m[0]);
        }
      }
      return words;
    });
    expect(broken).toEqual([]);
    expect(await section.evaluate((s) => s.scrollWidth <= s.clientWidth)).toBe(true);
    await page.screenshot({ path: `e2e-results/step-effects-${width}.png`, fullPage: true });
  });
}
