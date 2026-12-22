// Uses the app with NVDA, the free screen reader for Windows, and checks what it says out loud.
// Runs in CI (workflow "Screen reader"). Locally, on Windows, after `npm run build`:
//   npm install --no-save @guidepup/guidepup@0.41.1 && npx @guidepup/setup@0.30.0 setup
//   npx @guidepup/setup@0.30.0 install nvda && node screenreader/nvda.mjs
import { spawn } from "node:child_process";
import { chromium } from "@playwright/test";
import { nvda } from "@guidepup/guidepup";

const PORT = 8767;
const server = spawn("uv", ["run", "--project", "..", "mapme", "serve", "--port", String(PORT)],
  { stdio: "inherit" });
process.on("exit", () => server.kill());
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

const failed = [];
const ALL = { capture: true }; // until NVDA falls silent, not only its first phrase
/** Do something and return all that NVDA says. A command of NVDA itself gets ALL as its option. */
async function hear(what, command) {
  await command();
  const said = await nvda.lastSpokenPhrase();
  console.log(`\n# ${what}\n  ${said || "(nothing)"}`);
  return said;
}
function expect(what, said, ...patterns) {
  const missing = patterns.filter((p) => !p.test(said));
  console.log(missing.length ? `  FAIL ${what}: ${missing.join(", ")}` : `  ok   ${what}`);
  if (missing.length) failed.push(what);
}
const press = (key) => () => nvda.press(key, ALL);

async function main() {
  for (let i = 0; ; i++) {
    if (await fetch(`http://127.0.0.1:${PORT}/api/health`).then((r) => r.ok, () => false)) break;
    if (i > 120) throw new Error("the server does not start");
    await sleep(500);
  }
  const browser = await chromium.launch({ channel: "chrome", headless: false });
  const page = await browser.newPage({ locale: "nl-BE" });
  await nvda.start();
  await page.goto(`http://127.0.0.1:${PORT}/`);
  await page.bringToFront();
  await page.locator("body").click({ position: { x: 5, y: 5 } });
  const focus = (role, name) => () =>
    nvda.capture(() => page.getByRole(role, { name, exact: true }).first().focus(), ALL);

  let said = await hear("example button", focus("button", "Voorbeeld bekijken"));
  expect("the example button has a name", said, /Voorbeeld bekijken/, /button/i);
  said = await hear("open the example", press("Enter"));
  expect("the question is read after opening", said, /40\.000 API-aanroepen/, /heading/i);

  said = "";
  for (let i = 1; i <= 5; i++) said += await hear(`next heading ${i}`, () => nvda.nextHeading(ALL));
  expect("the parts are headings", said, /Antwoord/, /Signalen/, /Herkomst/);

  await hear("list tab", focus("tab", "Lijst"));
  said = await hear("open the list", press("Enter"));
  expect("the chosen tab is announced", said, /selected/i);
  said = await hear("the list", focus("listbox", "Lijst"));
  expect("the list says what it is", said, /Lijst/, /list/i);
  said = await hear("arrow down", press("ArrowDown"));
  expect("a step is read with its type and place", said, /Afleiding/, /2 of 6/);
  expect("only the step is read, not all details", said, /^(?!.*(Interne invloed|Samenvatting door))/);
  said = await hear("arrow down again", press("ArrowDown"));
  expect("a step with a signal says so", said, /warning/i);

  await hear("graph tab", focus("tab", "Graaf"));
  await hear("open the graph", press("Enter"));
  await hear("before the graph", focus("button", "Alles uitklappen"));
  said = "";
  for (let i = 1; i <= 4; i++) said += await hear(`next item ${i}`, () => nvda.next(ALL));
  expect("the graph points to the list", said, /Graaf/, /Lijst/);

  await hear("next step button", focus("button", "Volgende stap"));
  said = await hear("next step", press("Enter"));
  expect("the chosen step is read", said, /Stap 4 van 6, Conclusie/, /430 euro/, /later herzien/);
  expect("only the step is read, not all details", said, /^(?!.*(Interne invloed|Samenvatting door))/);

  said = await hear("export button", focus("button", "Exporteren"));
  expect("the menu says it is closed", said, /Exporteren/, /collapsed/i);
  said = await hear("open the menu", press("Enter"));
  expect("the menu says it is open", said, /expanded/i);
  said = await hear("first export", press("Tab"));
  expect("an export says what it is for", said, /JSON voor code en AI/, /link/i, /signalen/);

  await nvda.stop();
  await browser.close();
}

main().then(
  () => {
    console.log(failed.length ? `\n${failed.length} failed: ${failed.join("; ")}` : "\nall ok");
    process.exit(failed.length ? 1 : 0);
  },
  async (e) => {
    console.error(e);
    await nvda.stop().catch(() => {});
    process.exit(1);
  },
);
