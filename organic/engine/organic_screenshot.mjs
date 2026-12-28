// Screenshots for the visual check (organic_visual.py). Usage: node organic_screenshot.mjs <config.json>
//
// For every page and viewport it captures the live site ("before") and the local build ("after") as
// viewport-sized tiles, plus a run-length encoded hash per pixel row so the caller can find what moved.
// Playwright is loaded from ORGANIC_PLAYWRIGHT_DIR; ORGANIC_CHROMIUM overrides the browser binary.
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

const config = JSON.parse(readFileSync(process.argv[2], "utf8"));
const library = resolve(process.env.ORGANIC_PLAYWRIGHT_DIR || ".");
const require = createRequire(join(library, "package.json"));
let playwright;
try {
  playwright = require("playwright");
} catch {
  playwright = require("playwright-core");
}

const VIEWPORTS = { desktop: [1440, 900], mobile: [390, 844] };
const OVERLAP = 200;
const MAX_HEIGHT = 20000;
// Scroll animations leave elements invisible in a full page screenshot.
const STILL = `*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important}
[data-aos]{opacity:1!important;transform:none!important}`;

const browser = await playwright.chromium.launch(
  process.env.ORGANIC_CHROMIUM ? { executablePath: process.env.ORGANIC_CHROMIUM } : {},
);
const cutter = await browser.newPage();

// Boxes of everything a reader sees as a block, so gaps can be measured instead of guessed from a picture.
function measure() {
  const boxes = [];
  const parents = new Map();
  const groups = new Map();
  const solid = (color) => !/^(transparent|rgba\(.*, 0\))$/.test(color);
  for (const element of document.body.querySelectorAll("*")) {
    const style = getComputedStyle(element);
    // Also skips the content of a closed <details>.
    if (!element.checkVisibility({ visibilityProperty: true, opacityProperty: true })) continue;
    let floating = false;
    for (let node = element; node && node !== document.body; node = node.parentElement) {
      if (["fixed", "sticky", "absolute"].includes(getComputedStyle(node).position)) floating = true;
    }
    const rect = element.getBoundingClientRect();
    if (floating || rect.width < 2 || rect.height < 2) continue;
    const surface =
      ["IMG", "VIDEO", "BUTTON", "INPUT", "TEXTAREA", "SELECT", "IFRAME", "TABLE", "PRE"].includes(element.tagName) ||
      // Inline highlights, such as `code` in a sentence, are text and not a block.
      (style.display !== "inline" &&
        (solid(style.backgroundColor) ||
          ["Top", "Bottom"].some((side) => parseFloat(style[`border${side}Width`]) > 0 && solid(style[`border${side}Color`]))));
    const text =
      style.display !== "inline" &&
      element.tagName !== "LABEL" &&
      [...element.childNodes].some((node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim());
    if (!surface && !text) continue;
    if (!parents.has(element.parentElement)) parents.set(element.parentElement, parents.size);
    // Rows, items and captions inside one of these are meant to sit close.
    const group = element.parentElement.closest("table, pre, figure, ul, ol, dl");
    if (group && !groups.has(group)) groups.set(group, groups.size);
    // A heading that no stylesheet rule reaches reads as body text.
    const next = element.nextElementSibling;
    const plain =
      /^H[2-4]$/.test(element.tagName) &&
      !!element.closest("main, article") &&
      !!next &&
      Number(style.fontWeight) < 500 &&
      parseFloat(style.fontSize) <= parseFloat(getComputedStyle(next).fontSize);
    boxes.push({
      tag: element.tagName.toLowerCase(),
      cls: element.getAttribute("class") ?? "",
      text: element.textContent.trim().replace(/\s+/g, " ").slice(0, 40),
      parent: parents.get(element.parentElement),
      surface,
      group: group ? groups.get(group) : null,
      plain,
      top: Math.round(rect.top + window.scrollY),
      bottom: Math.round(rect.bottom + window.scrollY),
      left: Math.round(rect.left),
      right: Math.round(rect.right),
    });
  }
  return boxes;
}

// Slices a full page PNG into tiles and hashes its rows, inside the browser so no image library is needed.
async function slice(png, width, height, name) {
  const result = await cutter.evaluate(
    async ({ data, height, overlap }) => {
      const image = new Image();
      image.src = `data:image/png;base64,${data}`;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = image.width;
      canvas.height = image.height;
      const context = canvas.getContext("2d", { willReadFrequently: true });
      context.drawImage(image, 0, 0);
      const rows = [];
      for (let y = 0; y < image.height; y += 1) {
        const pixels = context.getImageData(0, y, image.width, 1).data;
        let hash = 0;
        for (let i = 0; i < pixels.length; i += 4) {
          // Drop the low bits so antialiasing noise does not count as a change.
          const value = ((pixels[i] >> 3) << 10) | ((pixels[i + 1] >> 3) << 5) | (pixels[i + 2] >> 3);
          hash = (Math.imul(hash, 31) + value) | 0;
        }
        const last = rows[rows.length - 1];
        if (last && last[0] === hash) last[1] += 1;
        else rows.push([hash, 1]);
      }
      const tiles = [];
      for (let y = 0; ; y += height - overlap) {
        const size = Math.min(height, image.height - y);
        const tile = document.createElement("canvas");
        tile.width = image.width;
        tile.height = size;
        tile.getContext("2d").drawImage(canvas, 0, y, image.width, size, 0, 0, image.width, size);
        tiles.push({ y, data: tile.toDataURL("image/png").split(",")[1] });
        if (y + size >= image.height) break;
      }
      return { rows, tiles };
    },
    { data: png.toString("base64"), height, overlap: OVERLAP },
  );
  const tiles = result.tiles.map(({ y, data }, index) => {
    const file = `${name}-${String(index + 1).padStart(2, "0")}.png`;
    writeFileSync(join(config.out, file), Buffer.from(data, "base64"));
    return { file, y };
  });
  return { rows: result.rows, tiles, height };
}

async function capture(url, [width, height], name) {
  const context = await browser.newContext({
    viewport: { width, height },
    colorScheme: config.color_scheme || "dark",
    reducedMotion: "reduce",
    // A strict policy would block the stylesheet that stills the page.
    bypassCSP: true,
  });
  // Screenshot runs must not count as visitors.
  await context.route(/plausible|google-analytics|googletagmanager/, (route) => route.abort());
  const page = await context.newPage();
  try {
    const response = await page.goto(url, { waitUntil: "load", timeout: 45000 });
    await page.waitForLoadState("networkidle", { timeout: 10000 }).catch(() => {});
    await page.addStyleTag({ content: STILL });
    // Scroll through once so lazy images load.
    await page.evaluate(async (limit) => {
      for (let y = 0; y < Math.min(document.body.scrollHeight, limit); y += window.innerHeight) {
        window.scrollTo(0, y);
        await new Promise((done) => setTimeout(done, 60));
      }
      window.scrollTo(0, 0);
    }, MAX_HEIGHT);
    await page.waitForTimeout(500);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    const boxes = await page.evaluate(measure);
    const full = await page.evaluate(() => document.documentElement.scrollHeight);
    const png = await page.screenshot({
      fullPage: true,
      clip: { x: 0, y: 0, width, height: Math.min(full, MAX_HEIGHT) },
    });
    return { status: response?.status() ?? 0, overflow, width, boxes, ...(await slice(png, width, height, name)) };
  } catch (error) {
    return { status: 0, overflow: 0, width, boxes: [], rows: [], tiles: [], height, error: String(error).slice(0, 300) };
  } finally {
    await context.close();
  }
}

const results = [];
for (const [index, path] of config.pages.entries()) {
  for (const [viewport, size] of Object.entries(VIEWPORTS)) {
    const name = `p${index + 1}-${viewport}`;
    results.push({
      path,
      viewport,
      before: await capture(config.before + path, size, `${name}-before`),
      after: await capture(config.after + path, size, `${name}-after`),
    });
  }
}

// An image only a reader that really sees pictures can report (see organic_visual.py).
await cutter.setViewportSize({ width: 600, height: 200 });
await cutter.setContent(
  `<body style="margin:0;background:#fff;color:#000;font:bold 96px sans-serif;text-align:center;line-height:200px">${config.canary}</body>`,
);
await cutter.screenshot({ path: join(config.out, "canary.png") });
await browser.close();
writeFileSync(join(config.out, "index.json"), JSON.stringify(results));
