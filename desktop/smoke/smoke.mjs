// Smoke test of the built desktop app: start, open the example, export every format, read a pasted
// trace, open a link in the browser, and stop the Python core on exit.
//
// Usage: node desktop/smoke/smoke.mjs <path to the app> [--offline]
//   Linux: drives WebKitGTK through WebKitWebDriver (package webkit2gtk-driver, needs a display).
//   Windows and macOS: the app must be built with `--features smoke-test`. macOS has no WebDriver
//   for apps, and WebView2 ignores a debugging port that is set from outside.
//   --offline: also prove that the app itself cannot reach the internet. The caller cuts it off.
import { spawn, spawnSync } from "node:child_process";
import {
  existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, renameSync, rmSync, statSync,
  writeFileSync,
} from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { connect } from "node:net";
import { fileURLToPath } from "node:url";

const app = resolve(process.argv[2] ?? "");
const offline = process.argv.includes("--offline");
const downloads = process.env.SMOKE_DOWNLOADS ?? join(homedir(), "Downloads");
const shots = resolve("smoke-results");
mkdirSync(shots, { recursive: true });
mkdirSync(downloads, { recursive: true });

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
async function until(what, check, seconds = 30) {
  const end = Date.now() + seconds * 1000;
  let last;
  while (Date.now() < end) {
    try {
      const value = await check();
      if (value) return value;
    } catch (e) {
      last = e;
    }
    await sleep(250);
  }
  throw new Error(`timeout: ${what}${last ? ` (${last.message})` : ""}`);
}
/** A value as JavaScript source, with every character that could end a string or script escaped. */
const quote = (value) => JSON.stringify(value).replace(/[<>/\u2028\u2029]/g, (c) =>
  `\\u${c.charCodeAt(0).toString(16).padStart(4, "0")}`);
const ok = (text) => console.log(`ok   ${text}`);

/** WebKitGTK: the WebDriver protocol, spoken directly. */
async function linuxDriver() {
  const driver = spawn("WebKitWebDriver", ["--port=4445"], {
    stdio: "inherit",
    env: { ...process.env, TAURI_AUTOMATION: "true", TAURI_WEBVIEW_AUTOMATION: "true" },
  });
  process.on("exit", () => driver.kill());
  const call = async (method, path, body) => {
    const r = await fetch(`http://127.0.0.1:4445${path}`, {
      method, body: body && JSON.stringify(body),
    });
    const { value } = await r.json();
    if (value?.error) throw new Error(`${value.error}: ${value.message}`);
    return value;
  };
  await until("WebKitWebDriver", () => call("GET", "/status"));
  const { sessionId } = await call("POST", "/session", {
    capabilities: { alwaysMatch: { "webkitgtk:browserOptions": { binary: app, args: [] } } },
  });
  const s = `/session/${sessionId}`;
  const el = async (value) =>
    Object.values(await call("POST", `${s}/element`, { using: "xpath", value }))[0];
  const run = (script) => call("POST", `${s}/execute/sync`, { script, args: [] });
  return {
    url: () => call("GET", `${s}/url`),
    click: (x) => until(x, async () => {
      await call("POST", `${s}/element/${await el(x)}/click`, {});
      return true;
    }, 15),
    fill: async (x, text) => call("POST", `${s}/element/${await el(x)}/value`, { text }),
    text: async (x) => call("GET", `${s}/element/${await el(x)}/text`),
    screenshot: async (file) =>
      writeFileSync(file, Buffer.from(await call("GET", `${s}/screenshot`), "base64")),
    goto: async (url) => {
      await call("POST", `${s}/url`, { url });
      // WebKit reports a failed load as an error page, not as an error.
      if (!(await run("return document.title")).includes("Example")) throw new Error("not loaded");
    },
    close: async () => {
      await call("DELETE", s);
      // The driver stops what it started. For an AppImage that is a wrapper, not the app itself.
      await sleep(1000);
      if (spawnSync("pkill", ["-x", "mapme-desktop"]).status === 0) console.log("     app closed");
    },
  };
}

/** WebView2 and WKWebView: JavaScript through the hook in desktop/src-tauri/src/smoke.rs. */
async function hookDriver() {
  const dir = mkdtempSync(join(tmpdir(), "mapme-smoke-"));
  const child = spawn(app, [], { stdio: "inherit", env: { ...process.env, MAPME_SMOKE_DIR: dir } });
  process.on("exit", () => child.kill());
  const result = join(dir, "result.json");
  const run = async (body) => {
    rmSync(result, { force: true });
    writeFileSync(join(dir, "part"), `(() => { try { return { value: (() => { ${body} })() }; }
      catch (e) { return { error: String(e) }; } })()`);
    renameSync(join(dir, "part"), join(dir, "command.js"));
    await until("answer from the app", () => existsSync(result), 10);
    const { value, error } = JSON.parse(readFileSync(result, "utf-8"));
    if (error) throw new Error(error);
    return value;
  };
  const el = (xpath) => `const el = document.evaluate(${quote(xpath)}, document, null,
    XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue; if (!el) throw new Error("not found");`;
  // WebView2 blocks a second download without a real key press or click, as Edge does.
  const pressEnter = async (x) => {
    await run(`${el(x)} el.focus(); window.smokeKey = false;
      addEventListener("keydown", () => { window.smokeKey = true; }, { once: true, capture: true });
      return true`);
    spawnSync("powershell", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
      fileURLToPath(new URL("press-enter.ps1", import.meta.url)), String(child.pid)],
      { stdio: "inherit" });
    await sleep(300);
    if (!(await run("return window.smokeKey"))) throw new Error("the key did not reach the app");
    return true;
  };
  return {
    url: () => run("return location.href"),
    click: (x) => until(x, () => process.platform === "win32" ? pressEnter(x)
      : run(`${el(x)} el.click(); return true`), 30),
    // React only notices a value that is set through the prototype.
    fill: (x, text) => run(`${el(x)} Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,
      "value").set.call(el, ${quote(text)});
      el.dispatchEvent(new Event("input", { bubbles: true })); return true`),
    text: (x) => run(`${el(x)} return el.innerText`),
    screenshot: async (file) => {
      if (process.platform === "darwin") spawnSync("screencapture", ["-x", file]);
    },
    goto: async (url) => {
      await run(`setTimeout(() => location.assign(${quote(url)}), 100); return true`);
      await sleep(8000);
      if (!(await run("return document.title")).includes("Example")) throw new Error("not loaded");
    },
    close: async () => {
      // Windows: ask the window to close, as a user does.
      if (process.platform === "win32") spawnSync("taskkill", ["/PID", String(child.pid)]);
      else child.kill();
    },
  };
}

const listening = (port) => new Promise((done) => {
  const socket = connect(port, "127.0.0.1", () => { socket.destroy(); done(true); });
  socket.on("error", () => done(false));
});

// One check per export: enough to see that the whole file arrived.
const json = (key) => (b) => key in JSON.parse(b.toString("utf-8"));
const EXPORTS = [
  [".analysis.json", json("signals")],
  [".json", json("nodes")],
  [".zip", (b) => b.subarray(0, 2).toString() === "PK"],
  [".graphml", (b) => b.toString().trimEnd().endsWith("</graphml>")],
  [".md", (b) => b.toString().includes("430 euro")],
  [".pdf", (b) => b.subarray(0, 5).toString() === "%PDF-"],
];
const NAMES = ["JSON voor code en AI", "JSON", "CSV", "GraphML", "Markdown", "PDF"];
const NAMES_EN = ["JSON for code and AI", ...NAMES.slice(1)];

async function main() {
  if (!existsSync(app)) throw new Error(`no such file: ${app}`);
  const d = await (process.platform === "linux" ? linuxDriver() : hookDriver());
  const started = Date.now();
  const url = await until("interface", async () => {
    const u = await d.url();
    return u.startsWith("http://127.0.0.1:") && u;
  }, 60);
  const port = Number(new URL(url).port);
  ok(`the app starts and shows the interface (${((Date.now() - started) / 1000).toFixed(1)} s)`);

  const button = (nl, en) => `//button[normalize-space()="${nl}" or normalize-space()="${en}"]`;
  const exportButton = button("Exporteren", "Export");
  await d.click(button("Voorbeeld bekijken", "View an example"));
  const answer = await until("answer", () => d.text('//*[@id="answer"]'));
  if (!/430 euro/.test(answer)) throw new Error(`unexpected answer: ${answer}`);
  await sleep(1000);
  await d.screenshot(join(shots, `example-${process.platform}-${process.arch}.png`));
  ok("the example opens");

  const failed = [];
  await d.click(exportButton);
  for (const [i, [ext, valid]] of EXPORTS.entries()) {
    const before = new Set(readdirSync(downloads));
    const link = `//div[contains(@class,"export-menu")]//a[normalize-space()="${NAMES[i]}" or ` +
      `normalize-space()="${NAMES_EN[i]}"]`;
    try {
      await d.click(link);
      const file = await until(`file ${ext}`, () => {
        const f = readdirSync(downloads).find((x) => !before.has(x) && x.endsWith(ext));
        return f && statSync(join(downloads, f)).size > 0 && f;
      }, 15);
      await sleep(300);
      if (!valid(readFileSync(join(downloads, file)))) throw new Error(`${file} is not complete`);
      ok(`export ${NAMES[i]}: ${file}`);
    } catch (e) {
      failed.push(`export ${NAMES[i]}: ${e.message}`);
    }
  }
  // WebView2 shows its own list of downloads; elsewhere the interface tells where the file is.
  if (process.platform !== "win32") {
    await until("message where the export is", async () =>
      (await d.text('//div[@class="saved"]//p')).includes(".pdf"), 5)
      .then(() => ok("the app tells where the export is"), (e) => failed.push(e.message));
  }
  await d.screenshot(join(shots, `export-${process.platform}-${process.arch}.png`));
  await d.click(exportButton);

  await d.click(button("Nieuwe analyse", "New analysis"));
  await d.fill('(//section[@id="sources"]//textarea)[last()]', "<think>2 + 2 = 5.</think>Het is 5.");
  await d.click(button("Inlezen", "Read"));
  await until("pasted trace", async () => /Het is 5/.test(await d.text('//*[@id="answer"]')));
  ok("a pasted trace opens");

  // Where it can be arranged, a stand-in for the browser writes down what it is asked to open.
  if (process.env.SMOKE_BROWSER_LOG) {
    await d.click('//button[@role="tab"][last()]');
    await d.click('//div[@class="download-info"]//a');
    await until("link in the browser", () => existsSync(process.env.SMOKE_BROWSER_LOG) &&
      /https:\/\/huggingface\.co\//.test(readFileSync(process.env.SMOKE_BROWSER_LOG, "utf-8")), 10)
      .then(() => ok("a link opens in the browser"), (e) => failed.push(e.message));
  }

  if (offline) {
    if (process.platform === "darwin") throw new Error("--offline is not supported on macOS");
    const reached = await d.goto("https://example.com/").then(() => true, () => false);
    if (reached) throw new Error("the app reached the internet; this was not an offline test");
    ok("the app had no internet during this test");
  }

  await d.close();
  await until("the Python core stops with the app", async () => !(await listening(port)), 20);
  ok("the Python core stops with the app");
  if (failed.length) throw new Error(`\n  ${failed.join("\n  ")}`);
}

main().then(() => process.exit(0), (e) => {
  console.error(`FAIL ${e.message}`);
  process.exit(1);
});
