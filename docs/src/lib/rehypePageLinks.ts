import type { Root, RootContent } from "hast";
import type { Plugin } from "unified";

// Only page anchors in Markdown: assets, external URLs and attribution stay intact.
const rehypePageLinks: Plugin<[], Root> = () => {
  function visit(node: Root | RootContent): void {
    if (node.type === "element" && node.tagName === "a") {
      const href = node.properties.href;
      if (typeof href === "string") {
        const match = href.match(
          /^(https:\/\/www\.rocketsim\.app)?(\/(?:blog\/[^?#]+|docs(?:\/[^?#]+)?|features\/[^?#]+|pricing|student))([?#].*)?$/,
        );
        if (match && !match[2].endsWith("/") && !match[2].includes(".")) {
          node.properties.href = `${match[1] ?? ""}${match[2]}/${match[3] ?? ""}`;
        }
      }
    }
    if ("children" in node) node.children.forEach(visit);
  }
  return (tree) => visit(tree);
};

export default rehypePageLinks;
