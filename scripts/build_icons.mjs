#!/usr/bin/env node
/*
  Regenerates the raster brand icons from favicon.svg.

    node scripts/build_icons.mjs

  Produces:
    - favicon.ico                (32x32, PNG-compressed ICO for /favicon.ico)
    - assets/apple-touch-icon.png (180x180 for iOS home-screen bookmarks)

  favicon.svg is the source of truth and has a fixed shape: one optional
  rounded-rect background plus one embedded base64 PNG glyph (the SeanBot
  avatar, the same logo the dashboard browser tabs use). With no <rect> the
  background stays fully transparent, so the logo sits directly on the
  browser tab. This script rasterizes exactly that shape in pure Node -
  decode, resample, composite, corner-mask, encode - so the output is
  deterministic on every machine.

  (It previously drove headless Chrome at the SVG. That silently broke: new
  headless subtracts window chrome from --window-size, so the "180x180"
  screenshot was a 60x60 corner tile with transparent padding, and the
  generated icons lost their glyphs. If you change the SVG away from the
  rect+image shape below, this script fails loudly instead of guessing.)
*/
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import zlib from 'node:zlib';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const svgPath = join(root, 'favicon.svg');

// --- Parse the SVG (rect + single embedded image) -------------------------

const svg = readFileSync(svgPath, 'utf8');

const num = (tag, attr) => {
  const m = tag.match(new RegExp(`${attr}="([\\d.]+)"`));
  if (!m) fail(`rect is missing ${attr}="..."`);
  return Number(m[1]);
};
const viewBox = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/);
if (!viewBox) fail('svg has no viewBox="0 0 W H"');
const vbW = Number(viewBox[1]);
// Background is optional: no <rect> means a fully transparent favicon.
// The regex requires a space after the tag name so comment mentions of
// "<rect>" are never mistaken for the element itself.
const rectMatch = svg.match(/<rect\s[^>]*>/);
let rect = null;
let bg = null;
if (rectMatch) {
  rect = {
    w: num(rectMatch[0], 'width'), h: num(rectMatch[0], 'height'),
    rx: num(rectMatch[0], 'rx'),
  };
  const fillMatch = rectMatch[0].match(/fill="(#[0-9a-fA-F]{6})"/);
  if (!fillMatch) fail('rect is missing a hex fill="#rrggbb"');
  bg = [1, 3, 5].map((i) => parseInt(fillMatch[1].slice(i, i + 2), 16));
}

const imgMatch = svg.match(/<image\b[^>]*href="data:image\/png;base64,([A-Za-z0-9+/=]+)"[^>]*>/);
if (!imgMatch) fail('no embedded data:image/png glyph found in favicon.svg');
// Layout numbers are in viewBox units (the PNG itself may carry more pixels
// than its box; the resampler handles that).
const img = {
  x: num(imgMatch[0], 'x'), y: num(imgMatch[0], 'y'),
  w: num(imgMatch[0], 'width'), h: num(imgMatch[0], 'height'),
  png: Buffer.from(imgMatch[1], 'base64'),
};

function fail(msg) {
  console.error(`build_icons: ${msg}`);
  console.error('  This script rasterizes the known favicon.svg shape (optional rounded rect + embedded PNG).');
  process.exit(1);
}

// --- PNG decode (8-bit RGBA only, what our avatar is) ---------------------

function decodePng(buf) {
  if (buf.readUInt32BE(0) !== 0x89504e47) fail('glyph is not a PNG');
  let off = 8, w = 0, h = 0, bitDepth = 0, colorType = 0;
  const idat = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off);
    const type = buf.toString('ascii', off + 4, off + 8);
    const data = buf.subarray(off + 8, off + 8 + len);
    if (type === 'IHDR') {
      w = data.readUInt32BE(0); h = data.readUInt32BE(4);
      bitDepth = data[8]; colorType = data[9];
    } else if (type === 'IDAT') idat.push(data);
    else if (type === 'IEND') break;
    off += 12 + len;
  }
  if (bitDepth !== 8 || colorType !== 6) fail(`glyph PNG is ${bitDepth}-bit colorType ${colorType}; expected 8-bit RGBA`);
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const stride = w * 4;
  const out = Buffer.alloc(w * h * 4);
  let prev = Buffer.alloc(stride);
  for (let y = 0; y < h; y++) {
    const filter = raw[y * (stride + 1)];
    const line = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1));
    const cur = Buffer.alloc(stride);
    for (let i = 0; i < stride; i++) {
      const a = i >= 4 ? cur[i - 4] : 0, b = prev[i], c = i >= 4 ? prev[i - 4] : 0;
      let v = line[i];
      if (filter === 1) v = (v + a) & 0xff;
      else if (filter === 2) v = (v + b) & 0xff;
      else if (filter === 3) v = (v + ((a + b) >> 1)) & 0xff;
      else if (filter === 4) {
        const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
        v = (v + (pa <= pb && pa <= pc ? a : pb <= pc ? b : c)) & 0xff;
      }
      cur[i] = v;
    }
    cur.copy(out, y * stride);
    prev = cur;
  }
  return { w, h, data: out };
}

// --- PNG encode (RGBA, filter 0) ------------------------------------------

function encodePng(w, h, rgba) {
  const stride = w * 4;
  const raw = Buffer.alloc((stride + 1) * h);
  for (let y = 0; y < h; y++) {
    raw[y * (stride + 1)] = 0; // filter: none
    rgba.copy(raw, y * (stride + 1) + 1, y * stride, (y + 1) * stride);
  }
  const chunk = (type, data) => {
    const head = Buffer.alloc(8);
    head.writeUInt32BE(data.length, 0);
    head.write(type, 4, 'ascii');
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(Buffer.concat([Buffer.from(type, 'ascii'), data])) >>> 0, 0);
    return Buffer.concat([head, data, crc]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; ihdr[9] = 6; // 8-bit RGBA
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', ihdr),
    chunk('IDAT', zlib.deflateSync(raw, { level: 9 })),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

const CRC_TABLE = (() => {
  const t = new Int32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c;
  }
  return t;
})();
function crc32(buf) {
  let c = -1;
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return ~c;
}

// --- Rasterize: resample glyph, composite over bg, round the corners ------

function areaAverage(src, size) {
  const out = new Float32Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    const y0 = Math.floor((y * src.h) / size), y1 = Math.max(y0 + 1, Math.floor(((y + 1) * src.h) / size));
    for (let x = 0; x < size; x++) {
      const x0 = Math.floor((x * src.w) / size), x1 = Math.max(x0 + 1, Math.floor(((x + 1) * src.w) / size));
      for (let c = 0; c < 4; c++) {
        let sum = 0, n = 0;
        for (let yy = y0; yy < y1; yy++) for (let xx = x0; xx < x1; xx++) { sum += src.data[(yy * src.w + xx) * 4 + c]; n++; }
        out[(y * size + x) * 4 + c] = sum / n;
      }
    }
  }
  return out;
}

// Rounded-rect coverage per pixel: 1 inside, 0 outside, smooth on the arcs.
function cornerCoverage(x, y, size, radius) {
  const r = radius, R = r - 0.5; // half-pixel inset for smooth edges
  if (r <= 0) return 1;
  // Distance from the arc center for this pixel's corner region, if any.
  const dx = x < r ? r - (x + 0.5) : x + 0.5 >= size - r ? x + 0.5 - (size - r) : 0;
  const dy = y < r ? r - (y + 0.5) : y + 0.5 >= size - r ? y + 0.5 - (size - r) : 0;
  if (!dx || !dy) return 1;
  const d = Math.sqrt(dx * dx + dy * dy);
  return Math.min(1, Math.max(0, R - d + 0.5));
}

function render(size) {
  const scale = size / vbW;
  const glyphPx = Math.round(img.w * scale);
  const gx = Math.round(img.x * scale), gy = Math.round(img.y * scale);
  const resampled = areaAverage(glyphPng, glyphPx);
  const radius = rect ? rect.rx * scale : 0;
  const rgba = Buffer.alloc(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const cov = cornerCoverage(x, y, size, radius);
      const o = (y * size + x) * 4;
      // Background color (or fully transparent when the SVG has no <rect>),
      // then source-over the glyph inside its box.
      let px = bg ? bg[0] : 0, pg = bg ? bg[1] : 0, pb = bg ? bg[2] : 0, pa = bg ? cov : 0;
      const inX = x >= gx && x < gx + glyphPx, inY = y >= gy && y < gy + glyphPx;
      if (inX && inY) {
        const q = ((y - gy) * glyphPx + (x - gx)) * 4;
        const ga = (resampled[q + 3] / 255) * cov;
        px = resampled[q] * ga + px * (1 - ga);
        pg = resampled[q + 1] * ga + pg * (1 - ga);
        pb = resampled[q + 2] * ga + pb * (1 - ga);
        pa = (resampled[q + 3] / 255) * cov + (1 - ga) * pa;
      }
      rgba[o] = Math.round(px); rgba[o + 1] = Math.round(pg); rgba[o + 2] = Math.round(pb);
      rgba[o + 3] = Math.round(pa * 255);
    }
  }
  return { size, rgba };
}

function renderIcon(size) {
  const { rgba } = render(size);
  return encodePng(size, size, rgba);
}

// --- ICO container: one PNG frame (understood by every modern browser) ----

function pngToIco(png, size) {
  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0); // reserved
  header.writeUInt16LE(1, 2); // type: icon
  header.writeUInt16LE(1, 4); // image count

  const entry = Buffer.alloc(16);
  entry.writeUInt8(size >= 256 ? 0 : size, 0); // width
  entry.writeUInt8(size >= 256 ? 0 : size, 1); // height
  entry.writeUInt8(0, 2);                      // palette colour count
  entry.writeUInt8(0, 3);                      // reserved
  entry.writeUInt16LE(1, 4);                   // colour planes
  entry.writeUInt16LE(32, 6);                  // bits per pixel
  entry.writeUInt32LE(png.length, 8);          // payload size
  entry.writeUInt32LE(header.length + entry.length, 12); // payload offset

  return Buffer.concat([header, entry, png]);
}

// --- Build ------------------------------------------------------------------

const glyphPng = decodePng(img.png);

const applePng = renderIcon(180);
writeFileSync(join(root, 'assets', 'apple-touch-icon.png'), applePng);

const icon32 = renderIcon(32);
writeFileSync(join(root, 'favicon.ico'), pngToIco(icon32, 32));

console.log('Wrote favicon.ico (32px) and assets/apple-touch-icon.png (180px) from favicon.svg');
