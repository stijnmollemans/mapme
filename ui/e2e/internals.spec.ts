import { expect, test } from "@playwright/test";

const fixture = (name: string) =>
  new URL(`../../tests/fixtures/internals/${name}`, import.meta.url).pathname;

test("read an attribution graph, filter it and inspect a node", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel(/Attributiegraaf laden/).setInputFiles(fixture("gptoss_vat.json"));

  await expect(page.getByRole("tab", { name: "Intern" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("note")).toContainText("vervangend model");
  await expect(page.getByRole("note")).toContainText("Niet verklaard");
  await expect(page.getByText(/Doel:/)).toContainText('"%"');
  await expect(page.getByRole("img", { name: "Intern" })).toBeVisible();
  await page.screenshot({ path: "e2e-results/internals.png", fullPage: true });

  const counts = page.getByText(/knopen · /);
  const before = await counts.textContent();
  await page.getByRole("slider").fill("0.6");
  await expect(counts).not.toHaveText(before ?? "");

  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "GraphML" }).click();
  expect((await download).suggestedFilename()).toMatch(/^mapme-graaf-.*\.graphml$/);

  await page.getByLabel("Als tabel").check();
  const table = page.getByRole("table", { name: "Intern" });
  await table.getByRole("row").nth(1).getByRole("button").last().click();
  await expect(page.getByRole("complementary")).toContainText("Sterkste invloed van");
});

test("a pickle file is refused and nothing is shown", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel(/Attributiegraaf laden/).setInputFiles({
    name: "graph.pt", mimeType: "application/octet-stream",
    buffer: Buffer.from([0x80, 0x04, 0x95, 0x00]),
  });
  await expect(page.getByRole("alert")).toContainText("geweigerd");
  await expect(page.getByRole("tab", { name: "Intern" })).toHaveCount(0);
});

test("local computation explains the missing extension and needs consent", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel(/Attributiegraaf laden/).setInputFiles(fixture("qwen3_capital.json"));
  const form = page.getByRole("form", { name: "Graaf berekenen (lokaal)" });
  await expect(form).toContainText('pip install "mapme[internals]"');
  await expect(form.getByRole("combobox")).toHaveValue("qwen3-0.6b");
  await expect(form).toContainText("mwhanna/qwen3-0.6b-transcoders-lowl0");
  await expect(form.getByRole("button", { name: "Berekenen" })).toBeDisabled();
  await page.screenshot({ path: "e2e-results/internals-compute.png", fullPage: true });
});
