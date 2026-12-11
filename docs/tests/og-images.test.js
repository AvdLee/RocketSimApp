import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const root = new URL("..", import.meta.url).pathname;
const ogRoot = join(root, "public", "og");
const MAX_BYTES = 300 * 1024;

const walk = (dir) =>
  readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? walk(join(dir, entry.name)) : [join(dir, entry.name)],
  );

const cardIds = () => {
  const ids = [];

  for (const entry of readdirSync(join(root, "src/content/blog"), {
    withFileTypes: true,
  })) {
    if (entry.isDirectory()) ids.push(`blog/${entry.name}`);
  }

  const tutorials = readFileSync(
    join(root, "src/lib/tutorials/tutorials.ts"),
    "utf8",
  );
  for (const [, slug] of tutorials.matchAll(/^\s{4}slug: "([^"]+)"/gm)) {
    ids.push(`tutorials/${slug}`);
  }

  const featurePages = join(root, "src/collections/feature-page");
  for (const file of readdirSync(featurePages)) {
    if (!file.endsWith(".md") || file.startsWith("_")) continue;
    const draft = /^draft:\s*true/m.test(
      readFileSync(join(featurePages, file), "utf8"),
    );
    if (!draft) ids.push(`features/${file.replace(/\.md$/, "")}`);
  }

  const docs = join(root, "src/content/docs");
  for (const file of walk(docs)) {
    if (!/\.mdx?$/.test(file)) continue;
    // A section's `index` page is named after the section, but the docs home
    // keeps `docs/index`.
    const id = relative(docs, file)
      .replace(/\.mdx?$/, "")
      .replace(/(?<=\/.*)\/index$/, "");
    if (id !== "docs/404") ids.push(id);
  }

  return ids;
};

// IHDR holds the width and height at bytes 16 to 24 of a PNG.
const pngSize = (file) => {
  const bytes = readFileSync(file);
  return {
    width: bytes.readUInt32BE(16),
    height: bytes.readUInt32BE(20),
    bytes: bytes.length,
  };
};

test("every page has an Open Graph image that was drawn", () => {
  const missing = [
    "site/default",
    "site/features",
    "site/tutorials",
    "site/blog",
    "site/pricing",
    "site/for-teams",
    "site/flows",
    "site/changelog",
    ...cardIds(),
  ].filter((id) => !existsSync(join(ogRoot, `${id}.png`)));

  assert.deepEqual(
    missing,
    [],
    "Run `npm run og:generate` and commit public/og/.",
  );
});

test("every Open Graph image is a 1200 x 630 PNG under 300 KB", () => {
  const files = walk(ogRoot);
  assert.ok(files.length > 0);

  for (const file of files) {
    const name = relative(ogRoot, file);
    assert.ok(file.endsWith(".png"), `${name} is not a PNG`);
    const { width, height, bytes } = pngSize(file);
    assert.equal(
      `${width}x${height}`,
      "1200x630",
      `${name} has the wrong size`,
    );
    assert.ok(statSync(file).size <= MAX_BYTES, `${name} is ${bytes} bytes`);
  }
});
