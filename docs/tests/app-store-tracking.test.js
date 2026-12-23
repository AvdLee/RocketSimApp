import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const DIST = fileURLToPath(new URL("../dist/", import.meta.url));

const links = readdirSync(DIST, { recursive: true })
  .filter((file) => file.endsWith(".html"))
  .flatMap((file) =>
    [...readFileSync(join(DIST, file), "utf8").matchAll(/<a\s[^>]*>/g)]
      .map(([tag]) => tag)
      .filter((tag) =>
        /href="https:\/\/apps\.apple\.com\/[^"]*1504940162/.test(tag),
      )
      .map((tag) => ({ file, tag })),
  );

test("every App Store link counts as App Store Install", () => {
  const untracked = links.filter(
    ({ tag }) => !tag.includes("plausible-event-name=App+Store+Install"),
  );
  assert.ok(links.length > 0, "found no App Store links in dist");
  assert.deepEqual(untracked, []);
});

test("tracked pages report their own placement", () => {
  for (const [page, placement] of [
    ["pricing/index.html", "pricing-bottom"],
    ["claim-offer/index.html", "claim-offer-download"],
    ["docs/teams/activating-your-team-seat/index.html", "docs-team-seat"],
  ]) {
    assert.ok(
      links.some(
        ({ file, tag }) =>
          file === page &&
          tag.includes(`plausible-event-placement=${placement} `),
      ),
      `${page} has no ${placement} link`,
    );
  }
});

test("App Store links in blog text carry the blog-inline placement", () => {
  const inline = links.filter(({ tag }) =>
    tag.includes("plausible-event-placement=blog-inline"),
  );
  assert.ok(inline.length > 0, "found no blog-inline links");
  for (const { tag } of inline) {
    assert.match(tag, /plausible-event-article=[a-z0-9-]+/);
  }
});
