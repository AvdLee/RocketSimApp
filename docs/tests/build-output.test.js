import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const DIST = fileURLToPath(new URL("../dist/", import.meta.url));
const INF_SLIDER_SOURCE = readFileSync(
  fileURLToPath(new URL("../src/lib/utils/infSlider.ts", import.meta.url)),
  "utf8",
);
const LAZY_VIDEO_SOURCE = readFileSync(
  fileURLToPath(new URL("../src/lib/utils/lazyVideo.ts", import.meta.url)),
  "utf8",
);

export function readDist(relativePath) {
  return readFileSync(join(DIST, relativePath), "utf8");
}

export function distHtmlFiles(dir = DIST) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return distHtmlFiles(path);
    return entry.name.endsWith(".html") ? [path] : [];
  });
}

test("feature posters ship as webp, not jpeg", () => {
  const posters = readdirSync(join(DIST, "features/posters"));
  const jpegs = posters.filter((f) => f.endsWith(".jpg"));
  assert.deepEqual(jpegs, [], `expected no .jpg posters, found: ${jpegs}`);
  const webps = posters.filter((f) => f.endsWith(".webp"));
  assert.ok(
    webps.length >= 13,
    `expected at least 13 .webp posters, found ${webps.length}`,
  );
});

test("every poster stays lean", () => {
  // 110 KB per poster: the largest legitimate poster today is 103 KB, and a
  // JPEG-sized regression or an unoptimized export blows past this cap.
  // Per-file rather than a frozen directory total, so adding posters later
  // does not invalidate the guard.
  const MAX_POSTER_BYTES = 112640;
  const dir = join(DIST, "features/posters");
  for (const file of readdirSync(dir)) {
    const size = statSync(join(dir, file)).size;
    assert.ok(
      size <= MAX_POSTER_BYTES,
      `${file} is ${Math.round(size / 1024)}KB, max 110KB`,
    );
  }
});

test("no rendered page references a .jpg poster", () => {
  const offenders = distHtmlFiles().filter((file) =>
    /posters\/[^"']*\.jpg/.test(readFileSync(file, "utf8")),
  );
  assert.deepEqual(
    offenders.map((f) => f.slice(DIST.length)),
    [],
    "pages still reference a .jpg poster",
  );
});

test("homepage videos stay deferred", () => {
  const videoTags = readDist("index.html").match(/<video\b[^>]*>/g) || [];
  assert.ok(videoTags.length > 0, "expected videos on the homepage");
  const eager = videoTags.filter((tag) => !tag.includes('preload="none"'));
  assert.deepEqual(eager, [], "every homepage video must keep preload=none");
});

test("homepage defers its video posters", () => {
  // `preload="none"` doesn't hold a poster back: posters in the markup would
  // all download with the page (initLazyPosters in lazyVideo.ts).
  const videoTags = readDist("index.html").match(/<video\b[^>]*>/g) || [];
  assert.ok(videoTags.length > 0, "expected videos on the page");
  const eager = videoTags.filter((tag) => /\sposter=/.test(tag));
  assert.deepEqual(eager, [], "videos must set data-poster, not poster");
  const posterless = videoTags.filter((tag) => !/\sdata-poster="/.test(tag));
  assert.deepEqual(posterless, [], "every video needs a data-poster");
});

test("homepage loads its first screen eagerly", () => {
  // The header and hero fill the first screen; lazy loading only delays them,
  // and on phones the logo or a badge is the largest contentful paint.
  const html = readDist("index.html");
  const hero = html.match(/<section\b[^>]*data-recede[\s\S]*?<\/section>/)?.[0];
  assert.ok(hero, "expected the hero");
  const firstScreen = [homepageHeader(), hero].join("");
  const images = firstScreen.match(/<img\b[^>]*>/g) || [];
  assert.ok(images.length > 0, "expected images in the header and hero");
  const lazy = images.filter((tag) => tag.includes('loading="lazy"'));
  assert.deepEqual(lazy, []);
});

test("homepage is indexed, and its old preview path redirects to it", () => {
  const html = readDist("index.html");
  assert.doesNotMatch(html, /<meta name="robots"[^>]*noindex/);
  assert.match(
    html,
    /<link rel="canonical" href="https:\/\/www\.rocketsim\.app\/?"/,
  );
  assert.match(html, /"@type":\s*"SoftwareApplication"/);

  const sitemap = readDist("sitemap-0.xml");
  assert.match(sitemap, /<loc>https:\/\/www\.rocketsim\.app\/<\/loc>/);
  assert.doesNotMatch(sitemap, /home-next/);

  const preview = readDist("home-next/index.html");
  assert.match(preview, /<meta http-equiv="refresh" content="0;url=\/"/);
});

test("error pages stay out of search and do not publish a Markdown mirror", () => {
  const noindex = /<meta name="robots"[^>]*\bnoindex\b/;
  assert.match(readDist("404.html"), noindex);
  const docsError = readDist("docs/404/index.html");
  assert.match(docsError, noindex);
  assert.doesNotMatch(docsError, /href="\/docs\/404\.md"/);
  assert.equal(existsSync(join(DIST, "docs/404.md")), false);
  assert.doesNotMatch(readDist("sitemap-0.xml"), /\/(?:docs\/)?404[/.]/);
  assert.doesNotMatch(readDist("docs/index.html"), noindex);
});

test("homepage keeps the App Store campaign attribution", () => {
  // The `ct=` campaign feeds App Store Connect, so each placement keeps the
  // value it had on the old homepage. The hero's is the default that
  // storedReferer.ts rewrites to the first-touch referer.
  const campaigns = (html, placement) =>
    [
      ...html.matchAll(
        new RegExp(
          `<a[^>]*plausible-event-placement=${placement}\\b[^>]*>`,
          "g",
        ),
      ),
    ].map(([tag]) => tag.match(/[?&]ct=([^&"]+)/)?.[1]);

  const html = readDist("index.html");
  const badges = "Landing%20Page%20or%20Form%20-%208653523";
  for (const [placement, expected] of [
    ["landing-hero", ["website-header"]],
    ["landing-app-store-reviews", [badges]],
    ["landing-app-store-featured", [badges]],
    ["landing-cta-banner", ["website-cta-banner"]],
  ]) {
    assert.deepEqual(campaigns(html, placement), expected, placement);
  }
});

test("homepage only references media that ships", () => {
  // Tile posters are plain public paths, so a typo would not fail the build.
  const html = readDist("index.html");
  const paths = [
    ...html.matchAll(/(?:src|poster|data-src|data-poster)="(\/[^"]+)"/g),
  ]
    .map(([, path]) => path)
    .filter((path) => !path.startsWith("//"));
  assert.ok(paths.length > 0, "expected local media on the page");
  const missing = paths.filter((path) => !existsSync(join(DIST, path)));
  assert.deepEqual(missing, []);
  // A checkout without `git lfs pull` ships the pointer file instead, a few
  // lines of text in place of the image or video.
  const pointers = [...new Set(paths)].filter((path) =>
    readFileSync(join(DIST, path))
      .subarray(0, 40)
      .toString()
      .startsWith("version https://git-lfs"),
  );
  assert.deepEqual(
    pointers,
    [],
    "media is a Git LFS pointer; run git lfs pull",
  );
});

test("homepage glance tiles follow the chapters placed on the page", () => {
  // The `chapters` array in the page orders the tiles; the `<Chapter>` lines
  // order the sections. They must list the same chapters in the same order.
  const html = readDist("index.html");
  const tiles = [...html.matchAll(/<a[^>]*data-glance-tile[^>]*>/g)].map(
    ([tag]) => tag.match(/href="#([^"]+)"/)?.[1],
  );
  const sections = [...html.matchAll(/<section[^>]*data-chapter[^>]*>/g)].map(
    ([tag]) => tag.match(/id="([^"]+)"/)?.[1],
  );

  assert.ok(sections.length > 0, "expected chapters on the page");
  assert.deepEqual(tiles, sections);
});

test("Teams page preserves its conversion funnel contract", () => {
  const html = readDist("for-teams/index.html");

  assert.match(html, /data-teams-trial-form/);
  assert.match(html, /utm_content=for_teams_hero_form/);
  assert.match(html, /utm_content=for_teams_proof/);
  assert.match(html, /utm_content=for_teams_bottom/);
  assert.match(html, /CTA:\+Team\+Page\+-\+Proof\+Start\+Trial/);
  assert.match(html, /CTA:\+Team\+Page\+-\+Start\+Trial/);
  assert.match(html, /\/docs\/teams\/how-to-get-rocketsim-approved-at-work\//);
  assert.match(html, /€10 per seat\/month, billed annually/);
});

test("Teams portal media ships with immediate and lazy-loaded fallbacks", () => {
  const html = readDist("for-teams/index.html");

  assert.match(
    html,
    /poster="\/features\/posters\/team-insights-dashboard\.webp"/,
  );
  assert.match(html, /data-src="\/features\/team-insights-dashboard\.mp4"/);
  assert.match(html, /class="js-lazy-video\b/);
  assert.match(html, /RocketSim for Teams user settings showing active users/);
  assert.match(
    html,
    /RocketSim for Teams subscription settings showing the license key/,
  );
});

test("Teams insight examples keep their accessibility and evidence contracts", () => {
  const html = readDist("for-teams/index.html");

  assert.match(
    html,
    /Scrolling build insight examples; focus to pause animation/,
  );
  assert.match(html, /Each card shows an independent example/);
  assert.match(html, /\+13s \(\+31\.7%\)/);
  assert.match(html, /one matched Mac configuration/);
  assert.match(html, /<th scope="col"[^>]*>Percentile<\/th>/);
  assert.match(html, /something we could never have justified/);
  assert.match(html, /total game-changer/);
  assert.doesNotMatch(html, /<article[^>]*data-insight-variant[^>]*tabindex=/);
  assert.match(INF_SLIDER_SOURCE, /aria-hidden/);
  assert.match(INF_SLIDER_SOURCE, /element\.tabIndex = -1/);
  assert.match(INF_SLIDER_SOURCE, /ResizeObserver/);
});

test("lazy video utility preserves explicit pauses", () => {
  assert.match(LAZY_VIDEO_SOURCE, /userPaused/);
  assert.match(LAZY_VIDEO_SOURCE, /if \(!state\.userPaused\)/);
  assert.match(LAZY_VIDEO_SOURCE, /state\.autoPausing = true/);
});

test("Teams page keeps its SEO metadata and legacy redirect", () => {
  const html = readDist("for-teams/index.html");
  assert.match(
    html,
    /RocketSim for Teams: Faster iOS Development and Build Insights/,
  );
  assert.match(
    html,
    /Give your iOS team over 30 faster Simulator and physical-device workflows/,
  );
  assert.match(html, /https:\/\/www\.rocketsim\.app\/for-teams/);

  const redirect = readDist("team-insights/index.html");
  assert.match(redirect, /\/for-teams/);
});

test("legacy HTML redirects point directly to built pages", () => {
  const targets = new Map(
    distHtmlFiles().flatMap((file) => {
      const target = readFileSync(file, "utf8").match(
        /<meta http-equiv="refresh" content="0;url=(\/(?!\/)[^"]*)"/i,
      )?.[1];
      return target ? [[file.slice(DIST.length), target]] : [];
    }),
  );
  assert.equal(
    targets.get("docs/appearance/shortcuts/index.html"),
    "/docs/settings/shortcuts/",
  );
  for (const [source, target] of targets) {
    assert.ok(
      target.endsWith("/"),
      `${source} points to ${target} without a slash`,
    );
    const destination = readDist(`${target.slice(1)}index.html`);
    assert.doesNotMatch(
      destination,
      /<meta http-equiv="refresh"/i,
      `${source} points to another HTML redirect at ${target}`,
    );
  }
});

test("internal links point straight at a page", () => {
  // GitHub Pages answers a missing trailing slash with a 301 and Astro
  // redirects are meta refresh pages, so both cost crawlers an extra hop.
  const pages = distHtmlFiles().map((file) => ({
    path: `/${file.slice(DIST.length)}`.replace(/index\.html$/, ""),
    html: readFileSync(file, "utf8"),
  }));
  const redirects = new Set(
    pages
      .filter(({ html }) => /<meta http-equiv="refresh"/i.test(html))
      .map(({ path }) => path),
  );
  assert.ok(redirects.has("/docs/getting-started/"));

  const offenders = pages.flatMap(({ path, html }) =>
    [
      ...html
        .replace(/<script\b[\s\S]*?<\/script>/g, "")
        .matchAll(/<a\b[^>]*?\shref="([^"]*)"/g),
    ].flatMap(([, href]) => {
      const url = new URL(href, `https://www.rocketsim.app${path}`);
      if (!/^(?:www\.|docs\.)?rocketsim\.app$/.test(url.hostname)) return [];
      const file = join(DIST, decodeURIComponent(url.pathname));
      const isPage = url.pathname.endsWith("/")
        ? existsSync(join(file, "index.html")) && !redirects.has(url.pathname)
        : existsSync(file) && statSync(file).isFile();
      return url.origin === "https://www.rocketsim.app" && isPage
        ? []
        : [`${path} -> ${href}`];
    }),
  );
  assert.deepEqual(offenders, []);
});

test("Teams docs live under /docs/teams with redirects from the old URLs", () => {
  const guide = readDist("docs/teams/activating-your-team-seat/index.html");
  assert.match(guide, /Activate Your RocketSim for Teams Seat/);
  assert.match(guide, /redirectTo=%2Factivate-seat/);

  const redirect = readDist(
    "docs/support/managing-your-team-subscription/index.html",
  );
  assert.match(redirect, /\/docs\/teams\/managing-your-team-subscription/);
});

test("docs footer links directly to the Teams page", () => {
  const docs = readDist("docs/index.html");
  const footer = docs.match(/<div class="footer-links">([\s\S]*?)<\/div>/)?.[1];
  assert.ok(footer, "expected the docs footer links");
  assert.match(footer, /href="\/for-teams\/"/);
  assert.doesNotMatch(footer, /href="\/for-teams"/);
});

test("camera doc emits FAQPage structured data", () => {
  const html = readDist(
    "docs/features/capturing/simulator-camera-support/index.html",
  );
  const blocks = [
    ...html.matchAll(
      /<script type="application\/ld\+json">([\s\S]*?)<\/script>/g,
    ),
  ].map((m) => JSON.parse(m[1]));
  const faq = blocks.find((b) => b["@type"] === "FAQPage");
  assert.ok(faq, "expected a FAQPage JSON-LD block");
  const questions = (faq.mainEntity || []).filter(
    (entry) => entry["@type"] === "Question",
  );
  assert.ok(
    questions.length >= 3,
    `expected at least 3 questions in the FAQPage, found ${questions.length}`,
  );
});

// The chapter sections on the homepage, with their inner markup.
// Scripts are left out: Astro renders a component's script inline, next to
// the first instance, and its selectors would read as markup.
function homepageChapters() {
  const html = readDist("index.html").replace(
    /<script\b[\s\S]*?<\/script>/g,
    "",
  );
  return [
    ...html.matchAll(
      /<section[^>]*\bid="([^"]+)"[^>]*data-chapter[^>]*>([\s\S]*?)<\/section>/g,
    ),
  ].map(([tag, id, body]) => ({
    id,
    presentation: tag.match(/data-presentation="([^"]+)"/)?.[1],
    body,
  }));
}

// The opening tag of the element a control points at through aria-controls.
function controlledElement(body, control) {
  const id = control.match(/aria-controls="([^"]+)"/)?.[1];
  assert.ok(id, `expected aria-controls on ${control}`);
  const element = body.match(new RegExp(`<[^>]*\\bid="${id}"[^>]*>`))?.[0];
  assert.ok(element, `expected an element with id "${id}"`);
  return element;
}

const isHidden = (tag) => /\shidden\b/.test(tag);
// Crossfading panels and header layers stay rendered, and go inert instead.
const isInert = (tag) => /\sinert(?=[\s>])/.test(tag);

// The homepage's markup, without its scripts.
function homepageMarkup() {
  return readDist("index.html").replace(/<script\b[\s\S]*?<\/script>/g, "");
}

// One homepage chapter by ID, from homepageChapters().
function homepageChapter(chapterId) {
  const chapter = homepageChapters().find(({ id }) => id === chapterId);
  assert.ok(chapter, `expected the ${chapterId} chapter`);
  return chapter;
}

test("homepage chapters render the presentation their content asks for", () => {
  const chapters = homepageChapters();
  assert.ok(chapters.length > 0, "expected chapters on the page");
  for (const { id, presentation, body } of chapters) {
    const rendered = [
      ...body.matchAll(/data-presentation-root="([^"]+)"/g),
    ].map(([, name]) => name);
    assert.deepEqual(rendered, [presentation], id);
  }
});

test("homepage tabs follow the ARIA tabs pattern", () => {
  const tabsChapters = homepageChapters().filter(
    ({ presentation }) => presentation === "tabs",
  );
  assert.ok(tabsChapters.length > 0, "expected a tabs chapter");
  for (const { id, body } of tabsChapters) {
    const lists = body.match(/<[^>]*role="tablist"[^>]*>/g) || [];
    assert.equal(lists.length, 1, `${id}: one tab list`);
    assert.match(lists[0], /aria-label="[^"]+"/, `${id}: named tab list`);

    const tabs = body.match(/<button[^>]*role="tab"[^>]*>/g) || [];
    assert.ok(tabs.length > 1, `${id}: expected tabs`);
    const selected = tabs.filter((tab) => /aria-selected="true"/.test(tab));
    assert.equal(selected.length, 1, `${id}: exactly one selected tab`);
    // Roving focus: only the selected tab is in the tab order.
    assert.match(selected[0], /tabindex="0"/, `${id}: selected tab focusable`);
    assert.equal(
      tabs.filter((tab) => /tabindex="-1"/.test(tab)).length,
      tabs.length - 1,
      `${id}: other tabs leave the tab order`,
    );

    for (const tab of tabs) {
      const tabId = tab.match(/\bid="([^"]+)"/)?.[1];
      const panel = controlledElement(body, tab);
      assert.match(panel, /role="tabpanel"/, id);
      assert.match(panel, new RegExp(`aria-labelledby="${tabId}"`), id);
      // Only the selected tab's panel shows.
      assert.equal(
        isInert(panel),
        !/aria-selected="true"/.test(tab),
        `${id}: panel visibility follows ${tabId}`,
      );
    }
  }
});

test("homepage closer-look buttons disclose their descriptions", () => {
  const closerLooks = homepageChapters().filter(
    ({ presentation }) => presentation === "closer-look",
  );
  assert.ok(closerLooks.length > 0, "expected a closer-look chapter");
  for (const { id, body } of closerLooks) {
    const buttons = body.match(/<button[^>]*aria-expanded[^>]*>/g) || [];
    assert.ok(buttons.length > 1, `${id}: expected tool buttons`);
    const expanded = buttons.filter((b) => /aria-expanded="true"/.test(b));
    assert.equal(expanded.length, 1, `${id}: the first tool starts open`);
    for (const button of buttons) {
      assert.equal(
        isHidden(controlledElement(body, button)),
        !/aria-expanded="true"/.test(button),
        `${id}: description visibility follows its button`,
      );
    }
  }
});

test("homepage galleries follow the ARIA carousel pattern", () => {
  const galleries = homepageChapters().filter(
    ({ presentation }) => presentation === "gallery",
  );
  assert.ok(galleries.length > 0, "expected a gallery chapter");
  for (const { id, body } of galleries) {
    const root = body.match(
      /<[^>]*data-presentation-root="gallery"[^>]*>/,
    )?.[0];
    assert.match(root, /aria-roledescription="carousel"/, id);
    assert.match(root, /aria-label="[^"]+"/, `${id}: named carousel`);

    const slides =
      body.match(/<[^>]*aria-roledescription="slide"[^>]*>/g) || [];
    assert.ok(slides.length > 1, `${id}: expected slides`);
    slides.forEach((slide, index) => {
      assert.match(slide, /role="group"/, `${id}: slide ${index + 1}`);
      assert.match(
        slide,
        new RegExp(`aria-label="${index + 1} of ${slides.length}"`),
        `${id}: slide ${index + 1} names its position`,
      );
    });

    // One picker button per slide, and the first slide starts current.
    const pickers = body.match(/<button[^>]*data-gallery-picker[^>]*>/g) || [];
    assert.equal(pickers.length, slides.length, `${id}: a picker per slide`);
    assert.deepEqual(
      pickers.map((picker) => /aria-current="true"/.test(picker)),
      slides.map((_, index) => index === 0),
      `${id}: first slide current`,
    );
    // Slide changes are announced here.
    assert.match(body, /<[^>]*aria-live="polite"[^>]*data-gallery-status/, id);
  }
});

test("homepage tabs and galleries autoplay with a progress bar per item", () => {
  const autoplaying = homepageChapters().filter(({ presentation }) =>
    ["tabs", "gallery"].includes(presentation),
  );
  assert.ok(autoplaying.length > 0, "expected autoplaying chapters");
  for (const { id, presentation, body } of autoplaying) {
    const items =
      presentation === "tabs"
        ? body.match(/<button[^>]*role="tab"[^>]*>[\s\S]*?<\/button>/g)
        : body.match(
            /<button[^>]*data-gallery-picker[^>]*>[\s\S]*?<\/button>/g,
          );
    assert.ok(items?.length > 1, `${id}: expected items`);
    for (const item of items) {
      assert.match(item, /data-autoplay-fill/, `${id}: a bar per item`);
    }

    // One control, labelled for what it plays; it starts as a pause button,
    // and the script turns it into play for reduced motion.
    const controls =
      body.match(/<button[^>]*data-autoplay-control[^>]*>/g) || [];
    assert.equal(controls.length, 1, `${id}: one autoplay control`);
    assert.match(controls[0], /data-autoplay-status="playing"/, id);
    assert.match(controls[0], /aria-label="Pause [^"]+"/, id);
  }
});

test("homepage reveals never hide content before their script runs", () => {
  const html = homepageMarkup();
  assert.match(html, /data-reveal/, "expected scroll-in reveals");
  // Only the script marks reveals pending, so the page reads fine without it.
  assert.doesNotMatch(html, /data-reveal="pending"/);
});

// The at-rules around a position in a stylesheet, outermost first.
function enclosingAtRules(css, index) {
  const stack = [];
  let prelude = "";
  for (let i = 0; i < index; i++) {
    const char = css[i];
    if (char === "{") {
      stack.push(prelude.trim());
      prelude = "";
    } else if (char === "}") {
      stack.pop();
      prelude = "";
    } else if (char === ";") {
      prelude = "";
    } else {
      prelude += char;
    }
  }
  return stack.filter((rule) => rule.startsWith("@"));
}

test("homepage motion stops for reduced motion", () => {
  const css = readdirSync(join(DIST, "_astro"))
    .filter((file) => file.endsWith(".css"))
    .map((file) => readDist(`_astro/${file}`))
    .join("\n");
  // Scroll-linked effects and the hero's entrance only run for visitors who
  // haven't asked for less motion.
  const animations = [
    // Declarations only, not the `@supports` test for the feature.
    ...css.matchAll(
      /(?<=[{;])(?:animation-timeline:|animation:[^;}]*hero-in)/g,
    ),
  ];
  assert.ok(animations.length > 0, "expected homepage motion in the CSS");
  for (const { index, 0: match } of animations) {
    const rules = enclosingAtRules(css, index).map((rule) =>
      rule.replaceAll(" ", ""),
    );
    assert.ok(
      rules.includes("@media(prefers-reduced-motion:no-preference)"),
      `${match} runs outside a no-preference block`,
    );
  }
});

// The homepage's scroll-linked effects run on the compositor, so a scroll
// never waits on the main thread for them. Browsers refuse to composite
// some properties outright, such as a gradient moving behind
// `background-clip: text`, and a reveal that moves two properties at once
// drops frames as its element first scrolls in, even though each property
// composites on its own. See the comments by the keyframes in animations.css.
test("homepage scroll-linked effects stay off the main thread", () => {
  const css = readdirSync(join(DIST, "_astro"))
    .filter((file) => file.endsWith(".css"))
    .map((file) => readDist(`_astro/${file}`))
    .join("\n");
  const keyframes = (name) => {
    const block = css.match(
      new RegExp(`@keyframes ${name}\\{([^}]*\\}[^}]*)\\}`),
    );
    assert.ok(block, `expected @keyframes ${name}`);
    return [...block[1].matchAll(/([a-z-]+):/g)].map(
      ([, property]) => property,
    );
  };
  assert.deepEqual(keyframes("reveal"), ["translate"]);
  assert.deepEqual(keyframes("light-up"), ["translate"]);
  assert.deepEqual(keyframes("light-up-text"), ["translate"]);
  for (const name of ["settle", "recede", "draw", "draw-down", "slide-in"]) {
    for (const property of keyframes(name)) {
      assert.match(
        property,
        /^(opacity|translate|scale)$/,
        `${name} animates ${property}`,
      );
    }
  }
});

test("homepage Teams chapter keeps its Plausible events", () => {
  // See ANALYTICS.md: the names are part of the historical reporting contract.
  const teams = homepageChapter("teams");
  const link = (event) =>
    teams.body.match(
      new RegExp(`<a[^>]*plausible-event-name=${event}[\\s"][^>]*>`),
    )?.[0];

  const trial = link("CTA:\\+Homepage\\+Insights\\+-\\+Trial");
  assert.ok(trial, "trial button carries CTA: Homepage Insights - Trial");
  assert.match(
    trial,
    /href="[^"]*\/signup\/trial\?[^"]*utm_content=homepage_insights"/,
  );
  assert.match(
    link("CTA:\\+Homepage\\+Insights\\+-\\+Learn\\+More") ?? "",
    /href="\/for-teams\/"/,
  );
  // "Explore Build Insights" lands on the insights showcase of /for-teams/.
  const insights = link("CTA:\\+Homepage\\+Mid\\+2\\+-\\+Trial") ?? "";
  const anchor = insights.match(/href="\/for-teams\/#([^"]+)"/)?.[1];
  assert.ok(anchor, "Mid 2 link points into /for-teams/");
  assert.match(readDist("for-teams/index.html"), new RegExp(`id="${anchor}"`));
});

// The homepage's header, without its scripts.
function homepageHeader() {
  const header = homepageMarkup().match(
    /<header\b[^>]*data-home-header[\s\S]*?<\/header>/,
  );
  assert.ok(header, "expected the homepage header");
  return header[0];
}

const anchors = (markup) =>
  [...markup.matchAll(/<a[^>]*href="#([^"]+)"/g)].map(([, id]) => id);

test("homepage header's chapter menu follows the chapters on the page", () => {
  const header = homepageHeader();
  const sections = homepageChapters().map(({ id }) => id);

  // The chapter layer starts inert: the main menu shows until the visitor
  // scrolls past the glance grid.
  const layer = header.match(
    /<div[^>]*data-header-layer="chapters"[^>]*>[\s\S]*?<\/nav>/,
  )?.[0];
  assert.ok(layer, "expected the chapter layer");
  assert.ok(isInert(layer.match(/^<div[^>]*>/)[0]), "chapter layer inert");
  const main = header.match(/<div[^>]*data-header-layer="main"[^>]*>/)?.[0];
  assert.ok(main && !isInert(main), "main layer in use");
  assert.match(layer, /<a[^>]*href="#glance"/, "Features jumps to the grid");

  const bar = layer.match(/<nav[^>]*aria-label="Chapters"[\s\S]*?<\/nav>/);
  assert.ok(bar, "expected the chapters nav");
  assert.deepEqual(anchors(bar[0]), sections);

  // Phones and tablets open the chapters from a panel instead.
  const toggle = header.match(
    /<button[^>]*data-header-toggle="chapters"[^>]*>/,
  )?.[0];
  assert.ok(toggle, "expected the chapters toggle");
  assert.match(toggle, /aria-expanded="false"/);
  const panelId = toggle.match(/aria-controls="([^"]+)"/)?.[1];
  const panel = header.match(
    new RegExp(`<div[^>]*id="${panelId}"[^>]*>[\\s\\S]*?</ul>`),
  )?.[0];
  assert.ok(panel, "expected the chapters panel");
  assert.ok(isHidden(panel.match(/^<div[^>]*>/)[0]), "chapters panel closed");
  assert.deepEqual(anchors(panel), ["glance", ...sections]);

  // Nothing is highlighted until the visitor reaches a chapter.
  assert.doesNotMatch(header, /aria-current/);
});

test("homepage carries every Plausible event in ANALYTICS.md", () => {
  // The "Homepage rebuild events" in ANALYTICS.md.
  const html = readDist("index.html");
  const links = html.match(/<a\b[^>]*plausible-event-name=[^>]*>/g) || [];
  const withEvent = (event) =>
    links.filter((tag) =>
      new RegExp(`plausible-event-name=${event}[\\s"]`).test(tag),
    );

  for (const placement of [
    "landing-topbar",
    "landing-hero",
    "landing-app-store-reviews",
    "landing-app-store-featured",
    "landing-cta-banner",
    "landing-footer",
  ]) {
    assert.ok(
      withEvent("App\\+Store\\+Install").some((tag) =>
        tag.includes(`plausible-event-placement=${placement} `),
      ),
      `App Store Install from ${placement}`,
    );
  }
  for (const event of [
    "CTA:\\+Homepage\\+Hero\\+-\\+For\\+Teams",
    "CTA:\\+Homepage\\+Split\\+-\\+Trial",
    "CTA:\\+Homepage\\+Insights\\+-\\+Trial",
    "CTA:\\+Homepage\\+Insights\\+-\\+Learn\\+More",
    "CTA:\\+Homepage\\+Mid\\+2\\+-\\+Trial",
  ]) {
    assert.equal(withEvent(event).length, 1, event);
  }

  // The split CTA's trial button opens the hosted trial form.
  assert.match(
    withEvent("CTA:\\+Homepage\\+Split\\+-\\+Trial")[0],
    /href="[^"]*\/signup\/trial\?[^"]*utm_content=homepage_split"/,
  );
  // Retired with the hero's "Explore features" link.
  assert.doesNotMatch(html, /CTA:\+Homepage\+Hero\+-\+Features/);
});

test("homepage shows the live Senja widgets, loaded lazily", () => {
  const embeds = (html) => html.match(/<div[^>]*\bsenja-embed\b[^>]*>/g) || [];
  const widgetIds = (html) =>
    embeds(html).map((tag) => tag.match(/data-id="([^"]+)"/)?.[1]);

  const html = readDist("index.html");
  // Reviews, then mentions: the widgets the old homepage showed.
  assert.deepEqual(widgetIds(html), [
    "3e26a85b-fd07-45d2-88b6-a69564850353",
    "7b8ef1aa-201a-401a-a9d3-99fdf5325311",
  ]);

  for (const tag of embeds(html)) {
    // LazySenja injects the loader near the viewport, and the reserved
    // height keeps the widget from shifting the page when it renders.
    assert.match(tag, /\bjs-lazy-senja\b/);
    assert.match(tag, /data-senja-src="https:\/\/[^"]+"/);
    assert.match(tag, /\bmin-h-/);
  }
  assert.doesNotMatch(html, /<script[^>]*src="[^"]*senja/);
});

test("homepage keeps the newsletter, download card and subscribe notice", () => {
  const html = readDist("index.html");
  // The Kit form; Base.astro sends `Newsletter Form Conversion` on submit.
  assert.match(
    html,
    /<script[^>]*data-uid="2152b53c8b"[^>]*src="https:\/\/rocketsim\.kit\.com\/2152b53c8b\/index\.js"/,
  );
  // Phones get the "RocketSim is for Mac" card when they tap an App Store link.
  assert.match(html, /<aside[^>]*id="mobile-download-link-form"/);
  // Shown after the newsletter's confirmation redirect.
  assert.match(html, /You're now subscribed/);
});

test("homepage sections share one spacing rhythm", () => {
  // `--spacing-section` in src/styles/main.css sets the space above every
  // chapter and the sections between them, instead of a hand-picked
  // `pt-[120px] md:pt-[184px]` on each.
  const html = readDist("index.html");
  const sections = html.match(/<section\b[^>]*>/g) || [];
  const rhythm = sections.filter((tag) =>
    /class="[^"]*\bp[ty]-section\b/.test(tag),
  );
  // Every chapter, plus reviews, split CTA, mentions, FAQ and the final CTA.
  assert.equal(rhythm.length, homepageChapters().length + 5);
  assert.doesNotMatch(html, /\bp[ty]-\[(?:120|184)px\]/);
});

test("homepage lets keyboard users skip the header", () => {
  const html = readDist("index.html");
  const header = homepageHeader();
  const firstLink = header.match(/<a\b[^>]*>[\s\S]*?<\/a>/)?.[0] ?? "";
  assert.match(firstLink, /href="#main-content"/);
  assert.match(firstLink, /Skip to content/);
  assert.match(html, /<main\b[^>]*id="main-content"/);
});

test("homepage hides decorative arrows from screen readers", () => {
  // VoiceOver reads "→" as "right arrow"; the link text says enough.
  const html = homepageMarkup();
  const spoken = (markup) =>
    markup
      .replace(/<([a-z]+)\b[^>]*aria-hidden="true"[^>]*>[\s\S]*?<\/\1>/g, "")
      .replace(/<[^>]+>/g, "");
  const links = html.match(/<a\b[^>]*>[\s\S]*?<\/a>/g) || [];
  const noisy = links
    .map((link) => spoken(link).replace(/\s+/g, " ").trim())
    .filter((text) => /[→↓←↑]/.test(text));
  assert.deepEqual(noisy, []);
});

test("homepage gives every image its dimensions", () => {
  // Without a size the browser can't reserve the image's space. An image
  // sized by CSS in a fixed frame, such as a glance tile poster, is fine.
  const main = readDist("index.html").match(/<main\b[\s\S]*<\/main>/)?.[0];
  assert.ok(main, "expected the main element");
  const unsized = (main.match(/<img\b[^>]*>/g) || []).filter(
    (tag) =>
      !/class="[^"]*\bsize-full\b/.test(tag) &&
      !(/\swidth="\d+"/.test(tag) && /\sheight="\d+"/.test(tag)),
  );
  assert.deepEqual(unsized, []);
});

test("homepage stat figures read naturally", () => {
  // Every shown figure has a spoken copy, and an approximate one such as
  // "~95%" is spoken as "About 95%" instead of "tilde 95 percent".
  const agents = homepageChapter("agents");
  assert.match(agents.body, /<span[^>]*aria-hidden="true"[^>]*>161<\/span>/);
  assert.match(agents.body, /<span class="sr-only">161<\/span>/);
  assert.doesNotMatch(agents.body, /aria-hidden="true"[^>]*>~/);
});

test("homepage tabs read in the order they show on phones", () => {
  // The extras beside the stage come after the tab list, so screen readers
  // and phones get stage, tabs, extras.
  const agents = homepageChapter("agents");
  const tablist = agents.body.search(/role="tablist"/);
  const aside = agents.body.search(/data-tabs-aside/);
  assert.ok(aside > 0, "expected the agents aside");
  assert.ok(tablist < aside, "tab list before the aside");
});

test("homepage mentions wall collapses behind a Show more button", () => {
  const html = homepageMarkup();
  const button = html.match(/<button\b[^>]*data-mentions-toggle[^>]*>/)?.[0];
  assert.ok(button, "expected the Show more button");
  assert.match(button, /aria-expanded="false"/);
  // It shows once the wall is taller than its collapsed height.
  assert.ok(isHidden(button), "hidden until the wall overflows");
  const wall = controlledElement(html, button);
  assert.match(wall, /data-mentions-wall/);
  assert.match(wall, /data-collapsed/);
});
