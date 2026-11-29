#!/usr/bin/env node
/*
  Renders assets/topgg-banner.png, the 1200x628 banner card for top.gg.

    node scripts/build_topgg_banner.mjs                # writes assets/topgg-banner.png
    node scripts/build_topgg_banner.mjs out.png        # custom output path
    OG_DEBUG=1 node scripts/build_topgg_banner.mjs     # keeps the temp HTML for inspection

  Like build_og_image.mjs this drives headless Chrome over the DevTools
  Protocol, but instead of screenshotting the live site it renders a
  self-contained banner layout (a temp HTML file) at exactly 1200x628, so
  the output is deterministic and does not depend on the deployed page.

  Brand rules (matches the site):
    - base #09090b, the site theme color
    - the mascot from favicon.svg (transparent glyph, same art as the tab icon)
    - one phrase in solid gold #FFD700 (the site dropped the gradient shine,
      which read as template art; keep the banner and the hero saying the same
      thing)
    - a row of module icons at reduced opacity, no screenshots (top.gg crops)
*/
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath, pathToFileURL } from 'node:url';

const WIDTH = 1200;
const HEIGHT = 628;

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const outPath = resolve(process.argv[2] || join(root, 'assets', 'topgg-banner.png'));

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

// Hard stop: fail loudly instead of hanging if any step stalls.
const watchdog = setTimeout(() => {
  console.error('build_topgg_banner: timed out after 90s.');
  process.exit(1);
}, 90000);

// --- Mascot: reuse the transparent glyph embedded in favicon.svg -----------
// Same artwork as the browser tab icon, so every surface stays consistent.

function mascotDataUrl() {
  try {
    const svg = readFileSync(join(root, 'favicon.svg'), 'utf8');
    const m = svg.match(/<image\b[^>]*href="data:image\/png;base64,([A-Za-z0-9+/=]+)"/);
    if (m) return `data:image/png;base64,${m[1]}`;
  } catch { /* fall through to the raster avatar */ }
  const png = readFileSync(join(root, 'assets', 'seanbot.png'));
  return `data:image/png;base64,${png.toString('base64')}`;
}

// --- Inline module icons ----------------------------------------------------
// Simple duotone-style SVGs so the banner needs no icon font and no network
// beyond the Inter webfont (which degrades to system fonts offline).

const stroke = { fill: 'none', stroke: 'currentColor', 'stroke-width': '2', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' };

const ICONS = {
  shield: `<path ${objAttrs({ ...stroke, fill: 'rgba(255,215,0,0.18)' })} d="M12 3l7 3v5c0 4.5-3 8.5-7 10-4-1.5-7-5.5-7-10V6l7-3z"/><path ${objAttrs(stroke)} d="M9 12l2 2 4-4"/>`,
  ticket: `<g ${objAttrs(stroke)}><path d="M4 8a1 1 0 011-1h14a1 1 0 011 1v2.5a2 2 0 000 4V17a1 1 0 01-1 1H5a1 1 0 01-1-1v-2.5a2 2 0 000-4V8z"/><path d="M13 7v11" stroke-dasharray="2.5 2.5"/></g>`,
  clock: `<g ${objAttrs(stroke)}><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></g>`,
  chart: `<g ${objAttrs(stroke)}><path d="M4 20h16"/><path d="M7 20v-6"/><path d="M12 20V9"/><path d="M17 20V4"/></g>`,
  globe: `<g ${objAttrs(stroke)}><circle cx="12" cy="12" r="8.5"/><ellipse cx="12" cy="12" rx="3.8" ry="8.5"/><path d="M3.5 12h17"/></g>`,
  paw: `<g fill="currentColor"><ellipse cx="8.2" cy="7.4" rx="1.9" ry="2.5"/><ellipse cx="15.8" cy="7.4" rx="1.9" ry="2.5"/><ellipse cx="4.9" cy="11.6" rx="1.7" ry="2.2"/><ellipse cx="19.1" cy="11.6" rx="1.7" ry="2.2"/><path d="M12 11c-3.2 0-5.8 2.6-5.8 5.4 0 1.9 1.4 3.1 3.2 3.1 1 0 1.7-.4 2.6-.4s1.6.4 2.6.4c1.8 0 3.2-1.2 3.2-3.1C17.8 13.6 15.2 11 12 11z"/></g>`,
};

function objAttrs(obj) {
  return Object.entries(obj).map(([k, v]) => `${k}="${v}"`).join(' ');
}
function iconSvg(name) {
  return `<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">${ICONS[name]}</svg>`;
}

// --- Banner HTML ------------------------------------------------------------

const html = `<!DOCTYPE html>
<html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800;900&display=swap" rel="stylesheet">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { width: ${WIDTH}px; height: ${HEIGHT}px; overflow: hidden; background: #09090b; }
  .stage {
    position: relative; width: ${WIDTH}px; height: ${HEIGHT}px; overflow: hidden; color: #fff;
    font-family: 'Inter', system-ui, 'Segoe UI', Arial, sans-serif;
    background: radial-gradient(900px 520px at 16% -4%, rgba(255, 215, 0, 0.09), transparent 60%), #09090b;
  }
  .watermark {
    position: absolute; right: -70px; bottom: -95px; width: 520px; height: 520px;
    transform: rotate(-12deg); color: #FFD700; opacity: 0.05;
  }
  .watermark svg { width: 100%; height: 100%; }
  .layout { position: relative; display: flex; align-items: center; gap: 54px; height: 100%; padding: 0 72px; }
  .mascot { flex: 0 0 250px; filter: drop-shadow(0 18px 42px rgba(0, 0, 0, 0.55)); }
  .mascot img { display: block; width: 250px; height: 250px; }
  h1 { font-size: 56px; line-height: 1.12; font-weight: 900; letter-spacing: -1.5px; }
  .emph { color: #FFD700; }
  .sub { margin-top: 20px; font-size: 22px; font-weight: 600; color: #a1a1aa; }
  .sub b { color: #FFD700; font-weight: 800; }
  .divider {
    width: 140px; height: 3px; border-radius: 2px; margin: 26px 0 22px 0;
    background: linear-gradient(90deg, #FFD700, rgba(255, 215, 0, 0));
  }
  .icons { display: flex; gap: 22px; align-items: center; color: #FFD700; opacity: 0.5; }
  .icons svg { width: 40px; height: 40px; }
  .site {
    position: absolute; right: 40px; bottom: 30px;
    font-family: ui-monospace, 'Cascadia Mono', Consolas, monospace;
    font-size: 18px; font-weight: 700; letter-spacing: 0.5px; color: #8b8b94;
  }
</style></head>
<body><div class="stage">
  <div class="watermark">${iconSvg('paw')}</div>
  <div class="layout">
    <div class="mascot"><img src="${mascotDataUrl()}" alt=""></div>
    <div>
      <h1>A Discord bot you<br>switch on<br><span class="emph">one module at a time.</span></h1>
      <div class="divider"></div>
      <div class="sub">250+ commands <b>&bull;</b> 47+ optional modules <b>&bull;</b> No premium tier</div>
      <div class="icons" style="margin-top: 24px;">
        ${['shield', 'ticket', 'clock', 'chart', 'globe', 'paw'].map(iconSvg).join('')}
      </div>
    </div>
  </div>
  <div class="site">sean.bot.nu</div>
</div></body></html>`;

const workDir = mkdtempSync(join(tmpdir(), 'seanbot-banner-'));
const htmlPath = join(workDir, 'banner.html');
writeFileSync(htmlPath, html);
// Debug aid: BANNER_HTML_OUT=/path/to/file.html keeps a copy of the exact
// markup that was rendered, for inspecting layout in a normal browser.
if (process.env.BANNER_HTML_OUT) writeFileSync(resolve(process.env.BANNER_HTML_OUT), html);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const profileDir = mkdtempSync(join(tmpdir(), 'seanbot-banner-profile-'));
// Port 0 asks Chrome to pick a free port; we read the real one from its
// stderr "DevTools listening on ws://127.0.0.1:PORT/..." line. A fixed port
// hangs forever when something else holds it.
const browser = spawn(chrome, [
  '--headless=new',
  '--disable-gpu',
  '--hide-scrollbars',
  '--no-first-run',
  '--no-default-browser-check',
  `--user-data-dir=${profileDir}`,
  '--remote-debugging-port=0',
  'about:blank',
], { stdio: ['ignore', 'ignore', 'pipe'] });

async function debugPort() {
  const portRe = /DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//;
  let stderr = '';
  for (let attempt = 0; attempt < 120; attempt += 1) {
    stderr += browser.stderr.read()?.toString() ?? '';
    const m = stderr.match(portRe);
    if (m) return Number(m[1]);
    await sleep(250);
  }
  throw new Error('Chrome never reported a DevTools port on stderr.');
}

const TRACE = process.env.BANNER_TRACE;
function trace(msg) { if (TRACE) console.error(`[trace] ${msg}`); }

function cleanup() {
  try { browser.kill(); } catch { /* already gone */ }
  try { browser.stderr?.destroy(); } catch { /* best effort */ }
  try { rmSync(profileDir, { recursive: true, force: true }); } catch { /* best effort */ }
  if (!process.env.OG_DEBUG) {
    try { rmSync(workDir, { recursive: true, force: true }); } catch { /* best effort */ }
  } else {
    console.log(`banner HTML kept at ${htmlPath}`);
  }
}
process.on('exit', cleanup);

async function pageSocketUrl() {
  const port = await debugPort();
  trace(`chrome debug port: ${port}`);
  for (let attempt = 0; attempt < 40; attempt += 1) {
    try {
      // Hard per-attempt timeout: a fetch with no timeout is a silent hang.
      const res = await fetch(`http://127.0.0.1:${port}/json/list`, { signal: AbortSignal.timeout(2000) });
      const targets = await res.json();
      const page = targets.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
      if (page) return page.webSocketDebuggerUrl;
    } catch { /* not up yet */ }
    await sleep(250);
  }
  throw new Error('Chrome DevTools endpoint never came up.');
}

const ws = new WebSocket(await pageSocketUrl());
await new Promise((res, rej) => {
  const timer = setTimeout(() => rej(new Error('WebSocket to Chrome never opened.')), 10000);
  ws.onopen = () => { clearTimeout(timer); trace('websocket open'); res(); };
  ws.onerror = (e) => { clearTimeout(timer); rej(new Error(`WebSocket error: ${e.message ?? 'unknown'}`)); };
});

browser.on('error', (err) => { console.error(`chrome spawn error: ${err.message}`); process.exit(1); });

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
trace('devtools domains enabled');
await send('Emulation.setDeviceMetricsOverride', {
  width: WIDTH, height: HEIGHT, deviceScaleFactor: 1, mobile: false,
});

await send('Page.navigate', { url: pathToFileURL(htmlPath).href });
trace('navigation started');

for (let attempt = 0; attempt < 80; attempt += 1) {
  if (await evaluate('document.readyState === "complete"')) break;
  await sleep(250);
}
trace('document complete');
// Wait for the Inter webfont, but do not hang forever without network:
// the banner falls back to system fonts and still renders on brand colors.
await Promise.race([
  evaluate('document.fonts ? document.fonts.ready.then(() => true) : true'),
  sleep(5000).then(() => false),
]);
await sleep(500);
trace('fonts settled; capturing screenshot');

const { data } = await send('Page.captureScreenshot', {
  format: 'png',
  // Capture in absolute document coordinates. Without this Chrome captures
  // the (possibly scrolled) viewport and the layout lands shifted.
  captureBeyondViewport: true,
  clip: { x: 0, y: 0, width: WIDTH, height: HEIGHT, scale: 1 },
});

const bytes = Buffer.from(data, 'base64');
writeFileSync(outPath, bytes);
trace('screenshot written');
ws.close();

const pngWidth = bytes.readUInt32BE(16);
const pngHeight = bytes.readUInt32BE(20);

// Tear down explicitly and exit: the child's stderr pipe and browser handle
// keep the event loop alive, so waiting for a natural exit hangs forever.
// (cleanup() also runs via the 'exit' handler on the error paths.)
cleanup();
clearTimeout(watchdog);
if (pngWidth !== WIDTH || pngHeight !== HEIGHT) {
  console.error(`Unexpected image size ${pngWidth}x${pngHeight}.`);
  process.exit(1);
}
console.log(`Wrote ${outPath} (${pngWidth}x${pngHeight}, ${(bytes.length / 1024).toFixed(0)}KB)`);
process.exit(0);
