import type { Plugin } from "unified";
import type { Element, Root, RootContent } from "hast";

const APP_STORE_PREFIX = "https://apps.apple.com/app/apple-store/id1504940162";

const tag = (node: Root | RootContent, article: string): void => {
  if (node.type === "element") tagLink(node, article);
  if ("children" in node) {
    for (const child of node.children) tag(child, article);
  }
};

const tagLink = (element: Element, article: string): void => {
  const { href, className } = element.properties;
  if (element.tagName !== "a" || typeof href !== "string") return;
  if (!href.startsWith(APP_STORE_PREFIX)) return;

  element.properties.className = [
    ...(Array.isArray(className) ? className : []),
    "plausible-event-name=App+Store+Install",
    "plausible-event-surface=blog",
    "plausible-event-placement=blog-inline",
    "plausible-event-format=link",
    `plausible-event-article=${article}`,
  ];
};

/** Tracks the App Store links written inside blog post text. */
export const rehypeTrackAppStoreLinks: Plugin<[], Root> =
  () => (tree, file) => {
    const article = file.path?.match(/content\/blog\/([^/]+)\//)?.[1];
    if (article) tag(tree, article);
  };
