// Draws the Open Graph images in `public/og/`.
//
//   npm run og:generate                  every card
//   npm run og:generate -- tutorials/    only cards whose id contains the text
//
// Each card is a page of the dev-only `/og/` route, which reads the same
// content as the site, so the words in an image are the words on its page.
// The script screenshots every card at 1200 x 630 in the Chrome on this Mac,
// which also supplies the SF font the site uses, and quantizes it to stay under 300 KB, and refuses to write a card
// that overflows or is over the file size limit. Commit the PNGs.

import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import puppeteer from "puppeteer-core";
import sharp from "sharp";

const CHROME =
  process.env.CHROME_PATH ??
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const PORT = process.env.OG_PORT ?? "4322";
const BASE = `http://localhost:${PORT}`;
const MAX_BYTES = 300 * 1024;
const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "public", "og");
const only = process.argv.slice(2).find((arg) => !arg.startsWith("-"));

const listCards = async () => {
  const response = await fetch(`${BASE}/og/`);
  const html = await response.text();
  return [...html.matchAll(/data-og-id="([^"]+)"/g)].map((match) => match[1]);
};

// Reuse a running dev server, or start one for the length of the run.
const ensureServer = async () => {
  try {
    if ((await listCards()).length > 0) return undefined;
  } catch {
    // Not running yet.
  }
  const server = spawn("npx", ["astro", "dev", "--port", PORT], {
    cwd: join(OUT, "..", ".."),
    stdio: "ignore",
  });
  for (let attempt = 0; attempt < 120; attempt++) {
    await new Promise((resolve) => setTimeout(resolve, 1000));
    try {
      if ((await listCards()).length > 0) return server;
    } catch {
      // Keep waiting.
    }
  }
  server.kill();
  throw new Error(`The dev server did not start on port ${PORT}.`);
};

const server = await ensureServer();
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  defaultViewport: { width: 1200, height: 630, deviceScaleFactor: 1 },
});

let written = 0;
const problems = [];

try {
  const ids = (await listCards()).filter((id) => !only || id.includes(only));
  const page = await browser.newPage();

  for (const id of ids) {
    await page.goto(`${BASE}/og/${id}/`, { waitUntil: "networkidle0" });
    await page.waitForFunction("window.__ogReady === true", { timeout: 15000 });
    const issues = await page.evaluate("window.__ogIssues");
    const screenshot = await page.screenshot({
      type: "png",
      clip: { x: 0, y: 0, width: 1200, height: 630 },
    });
    // A 256-color palette with dithering keeps the app icon's gradients smooth
    // at a third of the size, so the images stay well under the limit.
    const image = await sharp(screenshot)
      .png({ palette: true, quality: 95, dither: 1, effort: 10 })
      .toBuffer();

    if (issues.length > 0) {
      problems.push(`${id}: ${issues.join("; ")}`);
      continue;
    }
    if (image.length > MAX_BYTES) {
      problems.push(
        `${id}: ${Math.round(image.length / 1024)} KB is over 300 KB`,
      );
      continue;
    }

    const file = join(OUT, `${id}.png`);
    await mkdir(dirname(file), { recursive: true });
    await writeFile(file, image);
    written += 1;
  }
} finally {
  await browser.close();
  server?.kill();
}

console.log(`Wrote ${written} images to public/og/.`);
if (problems.length > 0) {
  console.error(`\n${problems.length} cards were not written:`);
  for (const problem of problems) console.error(`- ${problem}`);
  process.exitCode = 1;
}
