#!/usr/bin/env node
// Take a screenshot with Playwright, if this project or computer has it.
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { join } from "node:path";

const USAGE = `Usage: node shot.mjs --url <address> --out <file.png> [options]
  --click <selector>   click this first; repeat for several clicks
  --wait <selector>    wait until this is visible, after any clicks
  --viewport <name>    desktop (default) or mobile`;

const fail = (message, code = 1) => { console.error(message); process.exit(code); };

const args = process.argv.slice(2);
if (args.includes("--help") || args.includes("-h")) { console.log(USAGE); process.exit(0); }
const options = { click: [], viewport: "desktop" };
for (let i = 0; i < args.length; i += 2) {
  const name = args[i].replace(/^--/, "");
  if (!["url", "out", "click", "wait", "viewport"].includes(name) || args[i + 1] === undefined) fail(USAGE, 2);
  if (name === "click") options.click.push(args[i + 1]);
  else options[name] = args[i + 1];
}
const sizes = { desktop: { viewport: { width: 1280, height: 800 } },
  mobile: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true } };
if (!options.url || !options.out || !sizes[options.viewport]) fail(USAGE, 2);

let chromium;
const fromProject = createRequire(pathToFileURL(join(process.cwd(), "package.json")));
for (const name of ["playwright", "@playwright/test", "playwright-core"]) {
  try { ({ chromium } = fromProject(name)); break; } catch { /* try the next one */ }
}
if (!chromium) fail("Playwright isn't installed in this project. Use another screenshot tool, or mark the row UNVERIFIED.");

let browser;
try {
  // Playwright's own browser first, then an installed Chrome or Edge.
  for (const channel of [undefined, "chrome", "msedge"]) {
    try { browser = await chromium.launch({ channel }); break; } catch (error) { if (channel === "msedge") throw error; }
  }
  const page = await browser.newPage(sizes[options.viewport]);
  page.setDefaultTimeout(10000);
  const response = await page.goto(options.url, { waitUntil: "load", timeout: 30000 });
  if (response && response.status() >= 400) throw new Error(`${options.url} returned HTTP ${response.status()}`);
  for (const selector of options.click) await page.click(selector);
  if (options.wait) await page.waitForSelector(options.wait, { state: "visible" });
  await page.waitForTimeout(500);
  await page.screenshot({ path: options.out });
  console.log(`Saved ${options.out}. Title: ${await page.title()}. Now open it and look.`);
} catch (error) {
  console.error(`No screenshot: ${error.message}`);
  process.exitCode = 1;
} finally {
  await browser?.close();
}
