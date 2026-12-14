import { existsSync } from "node:fs";
import { join } from "node:path";

/**
 * Open Graph images are drawn by `npm run og:generate` from the `/og/` dev
 * route and committed to `public/og/`. A page's image is named after its
 * content, so words in the picture cannot drift from the page.
 */

export const OG_WIDTH = 1200;
export const OG_HEIGHT = 630;
export const OG_TYPE = "image/png";

type OgKind = "site" | "tutorials" | "blog" | "features" | "docs";

/** The card id of a docs page: its content id without the leading `docs/`. */
export const docsCardId = (entryId: string) => {
  const id = entryId.replace(/^docs\/?/, "").replace(/\/$/, "");
  return `docs/${id || "index"}`;
};

export const ogCardId = (kind: OgKind, id: string) =>
  kind === "docs" ? docsCardId(id) : `${kind}/${id}`;

/** Where a card's image is served from. */
const ogImagePath = (cardId: string) => `/og/${cardId}.png`;

/** Where `npm run og:generate` writes a card's image. */
const ogImageFile = (cardId: string) =>
  join(process.cwd(), "public", "og", `${cardId}.png`);

/**
 * The SEO fields for a card's image. Empty when the image has not been drawn
 * yet, so the page falls back to the site's default image instead of linking
 * to a file that does not exist.
 */
export const ogSeo = (cardId: string, alt: string) =>
  existsSync(ogImageFile(cardId))
    ? {
        image: ogImagePath(cardId),
        imageAlt: alt,
        imageWidth: OG_WIDTH,
        imageHeight: OG_HEIGHT,
        imageType: OG_TYPE,
      }
    : {};
