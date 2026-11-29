#!/usr/bin/env node
/*
  Regenerates assets/og-image.png, the social/link-preview card.

    node scripts/build_og_image.mjs                 # captures https://sean.bot.nu/
    node scripts/build_og_image.mjs http://localhost:8080/

  The image is a real 1200x630 crop of the deployed page (the hero, below the
  top nav bar), so the link preview always matches what visitors actually see.
  If the hero copy changes, re-run this.

  No dependencies and no image libraries: it drives headless Chrome over the
  DevTools Protocol, which lets us capture an exact pixel band of the page.
  Set CHROME_PATH if Chrome lives somewhere unusual.
*/
import { execFileSync, spawn } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';

const WIDTH = 1200;
const HEIGHT = 630;

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const outPath = join(root, 'assets', 'og-image.png');
const pageUrl = process.argv[2] || 'https://sean.bot.nu/';

const CHROME_CANDIDATES = [
  process.env.CHROME_PATH,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
].filter(Boolean);

const chrome = CHROME_CANDIDATES.find((p) => existsSync(p));
if (!chrome) {
  console.error('Chrome not found. Set CHROME_PATH to the Chrome binary.');
  process.exit(1);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const profileDir = mkdtempSync(join(tmpdir(), 'seanbot-og-'));
const port = 9333;
const browser = spawn(chrome, [
  '--headless=new',
  '--disable-gpu',
  '--hide-scrollbars',
  '--no-first-run',
  '--no-default-browser-check',
  `--user-data-dir=${profileDir}`,
  `--remote-debugging-port=${port}`,
  'about:blank',
], { stdio: 'ignore' });

function cleanup() {
  try { browser.kill(); } catch { /* already gone */ }
  try { rmSync(profileDir, { recursive: true, force: true }); } catch { /* best effort */ }
}
process.on('exit', cleanup);

// Wait for the DevTools endpoint, then grab the page target's socket.
async function pageSocketUrl() {
  for (let attempt = 0; attempt < 60; attempt += 1) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/list`);
      const targets = await res.json();
      const page = targets.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
      if (page) return page.webSocketDebuggerUrl;
    } catch { /* not up yet */ }
    await sleep(250);
  }
  throw new Error('Chrome DevTools endpoint never came up.');
}

const ws = new WebSocket(await pageSocketUrl());
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

let nextId = 0;
const pending = new Map();
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  const resolvePending = pending.get(msg.id);
  if (!resolvePending) return;
  pending.delete(msg.id);
  if (msg.error) resolvePending.reject(new Error(`${msg.error.message} (${JSON.stringify(msg.error.data ?? '')})`));
  else resolvePending.resolve(msg.result);
};

function send(method, params = {}) {
  const id = (nextId += 1);
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const { result } = await send('Runtime.evaluate', { expression, returnByValue: true });
  return result.value;
}

await send('Page.enable');
await send('Runtime.enable');
// Render at exactly the crop width so the page's centered content stays
// centered in the cropped image.
await send('Emulation.setDeviceMetricsOverride', {
  width: WIDTH, height: 1400, deviceScaleFactor: 1, mobile: false,
});

await send('Page.navigate', { url: pageUrl });

for (let attempt = 0; attempt < 80; attempt += 1) {
  if (await evaluate('document.readyState === "complete"')) break;
  await sleep(250);
}
// Web fonts and the icon font load after `complete`, and they change the
// hero's height, so wait for them before measuring.
await evaluate('document.fonts ? document.fonts.ready.then(() => true) : true');
await sleep(600);

// Start the crop below the sticky top nav so the preview is the hero itself
// rather than browser chrome.
const offsetY = await evaluate(`(() => {
  const bar = document.querySelector('.site-topbar, .top-header');
  if (!bar) return 0;
  const rect = bar.getBoundingClientRect();
  return Math.max(0, Math.round(rect.bottom + window.scrollY));
})()`);

if (process.env.OG_DEBUG) console.log(`crop starts at y=${offsetY} of ${await evaluate('document.documentElement.scrollHeight')}px page`);

const { data } = await send('Page.captureScreenshot', {
  format: 'png',
  captureBeyondViewport: true,
  clip: { x: 0, y: offsetY, width: WIDTH, height: HEIGHT, scale: 1 },
});

writeFileSync(outPath, Buffer.from(data, 'base64'));

const bytes = Buffer.from(data, 'base64');
const pngWidth = bytes.readUInt32BE(16);
const pngHeight = bytes.readUInt32BE(20);
ws.close();
cleanup();

if (pngWidth !== WIDTH || pngHeight !== HEIGHT) {
  console.error(`Unexpected image size ${pngWidth}x${pngHeight}.`);
  process.exit(1);
}
console.log(`Wrote ${outPath} (${pngWidth}x${pngHeight}, ${(bytes.length / 1024).toFixed(0)}KB) from ${pageUrl}`);
