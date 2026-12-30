// @ts-check
import { defineConfig } from "astro/config";
import react from "@astrojs/react";
import mdx from "@astrojs/mdx";
import AutoImport from "astro-auto-import";
import tailwindcss from "@tailwindcss/vite";
import starlight from "@astrojs/starlight";
import starlightLlmsTxt from "starlight-llms-txt";

import sitemap from "@astrojs/sitemap";
import rehypeSlug from "rehype-slug";
import rehypeAutolinkHeadings from "rehype-autolink-headings";
import type { Plugin, Transformer } from "unified";
import type { Element, Root } from "hast";
import { llmsTxtPostProcess } from "./src/integrations/llms-txt-post-process";
import { rehypeTrackAppStoreLinks } from "./src/integrations/rehype-track-app-store-links";

import config from "./src/config/config.json";

// Heading anchors are generated at build time for blog posts only. Starlight
// already manages slugs/anchors for the docs collection, so we scope these
// plugins to files under `src/content/blog` to avoid double-processing docs.
const scopeToBlog = <S extends unknown[]>(
  plugin: Plugin<S, Root>,
  ...settings: S
): Plugin<[], Root> =>
  function () {
    const transformer = plugin.call(this, ...settings) as Transformer<
      Root,
      Root
    >;
    // Keep this wrapper arity-2 so unified treats it as a synchronous
    // transformer. The wrapped plugins (slug/autolink) mutate the tree
    // synchronously and ignore the `next` callback.
    return (tree, file) => {
      if (!file?.path?.includes("/content/blog/")) return;
      transformer(tree, file, () => undefined);
    };
  };

// Link icon prepended to each heading anchor (sized via `.heading-anchor svg`).
const headingAnchorIcon: Element = {
  type: "element",
  tagName: "svg",
  properties: {
    xmlns: "http://www.w3.org/2000/svg",
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    ariaHidden: "true",
  },
  children: [
    {
      type: "element",
      tagName: "path",
      properties: {
        d: "M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71",
      },
      children: [],
    },
    {
      type: "element",
      tagName: "path",
      properties: {
        d: "M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71",
      },
      children: [],
    },
  ],
};

// https://astro.build/config
export default defineConfig({
  site: config.site.base_url,
  base: config.site.base_path,
  trailingSlash: config.site.trailing_slash ? "always" : "never",
  redirects: {
    "/team-insights": "/for-teams/",
    // The rebuilt homepage was previewed here before it replaced `/`.
    "/home-next": "/",
    // The old docs' "Getting Started" root still redirects here from
    // docs.rocketsim.app, and the section has no index page of its own.
    "/docs/getting-started": "/docs/getting-started/onboarding/",
    "/docs/features/rocketsim-connect/introduction-and-setup":
      "/docs/getting-started/setting-up-rocketsim-connect/",
    "/docs/features/rocketsim-connect/network-traffic-monitoring":
      "/docs/features/networking/network-traffic-monitoring/",
    "/docs/appearance/side-window": "/docs/settings/side-window/",
    "/docs/appearance/shortcuts": "/docs/settings/shortcuts/",
    "/docs/features/app-actions/general-app-actions":
      "/docs/getting-started/configuring-app-actions/",
    "/docs/features/app-actions/user-defaults-editor":
      "/docs/features/user-defaults-editor/",
    "/docs/features/app-actions/build-insights":
      "/docs/features/build-insights/build-insights/",
    "/docs/features/app-actions/network-speed-control-and-simulator-airplane-mode":
      "/docs/features/networking/network-speed-control/",
    "/docs/docs/features/rocketsim-connect/introduction-and-setup":
      "/docs/getting-started/setting-up-rocketsim-connect/",
    "/docs/docs/features/rocketsim-connect/network-traffic-monitoring":
      "/docs/features/networking/network-traffic-monitoring/",
    "/docs/docs/appearance/side-window": "/docs/settings/side-window/",
    "/docs/docs/appearance/shortcuts": "/docs/settings/shortcuts/",
    "/docs/docs/features/app-actions/general-app-actions":
      "/docs/getting-started/configuring-app-actions/",
    "/docs/docs/features/app-actions/build-insights":
      "/docs/features/build-insights/build-insights/",
    "/docs/docs/features/app-actions/network-speed-control-and-simulator-airplane-mode":
      "/docs/features/networking/network-speed-control/",
    "/docs/features/capturing/physical-device-support":
      "/docs/features/physical-devices/",
    "/docs/docs/features/capturing/physical-device-support":
      "/docs/features/physical-devices/",
    "/docs/getting-started/how-large-teams-use-rocketsim":
      "/docs/teams/how-large-teams-use-rocketsim/",
    "/docs/support/how-to-get-rocketsim-approved-at-work":
      "/docs/teams/how-to-get-rocketsim-approved-at-work/",
    "/docs/support/managing-your-team-subscription":
      "/docs/teams/managing-your-team-subscription/",
    "/docs/support/what-to-do-when-your-payment-is-due":
      "/docs/teams/what-to-do-when-your-payment-is-due/",
    "/docs/features/build-insights/team-build-insights":
      "/docs/teams/team-build-insights/",
    "/blog/debug-urlsession-requests-without-proxy":
      "/blog/monitor-urlsession-network-requests-without-the-pain-of-custom-certificates/",
  },
  image: {
    service: {
      entrypoint: "astro/assets/services/sharp",
    },
  },
  markdown: {
    rehypePlugins: [
      rehypeTrackAppStoreLinks,
      scopeToBlog(rehypeSlug),
      scopeToBlog(rehypeAutolinkHeadings, {
        behavior: "prepend",
        properties: {
          className: ["heading-anchor"],
          ariaLabel: "Link to this section",
        },
        content: headingAnchorIcon,
      }),
    ],
  },
  // TODO: fix later
  vite: { plugins: [tailwindcss() as any] },
  integrations: [
    react(),
    sitemap({
      // Compare without the trailing slash: the site is configured with
      // `trailingSlash: "always"`, so sitemap entries end in `/`.
      filter: (page) => {
        const normalized = page.replace(/\/$/, "");
        return ![
          "https://www.rocketsim.app/terms",
          "https://www.rocketsim.app/privacy",
          "https://www.rocketsim.app/thank-you",
          "https://www.rocketsim.app/claim-offer",
          "https://www.rocketsim.app/link-email",
          "https://www.rocketsim.app/emails-notify",
          "https://www.rocketsim.app/signup/trial/thank-you",
          "https://www.rocketsim.app/book-onboarding",
          "https://www.rocketsim.app/book-onboarding/thank-you",
          "https://www.rocketsim.app/404",
          "https://www.rocketsim.app/docs/404",
          // Redirects to `/`, where the homepage it previewed now lives.
          "https://www.rocketsim.app/home-next",
        ].includes(normalized);
      },
    }),
    AutoImport({
      imports: [
        "@/shortcodes/Accordion",
        "@/shortcodes/Youtube",
        "@/shortcodes/Tweet.astro",
      ],
    }),
    starlight({
      plugins: [
        starlightLlmsTxt({
          projectName: "RocketSim",
          description:
            "RocketSim enhances iOS Simulator and physical-device development with captures, design comparison, AI agent automation, deep-link and location testing on connected iPhones and iPads, time-zone testing, network tools, accessibility workflows, and more.",
          rawContent: true,
        }),
      ],
      title: "RocketSim Docs",
      // Replace Starlight's default `og:site_name` (which mirrors `title`) with
      // the umbrella brand name. Starlight dedupes entries in `head` by
      // property/name, so this cleanly overrides instead of duplicating.
      head: [
        {
          tag: "meta",
          attrs: { property: "og:site_name", content: "RocketSim" },
        },
      ],
      disable404Route: true,
      lastUpdated: true,
      logo: {
        light: "./src/assets/rocketsim-logo-dark.svg",
        dark: "./src/assets/rocketsim-logo.svg",
        alt: "RocketSim",
        replacesTitle: true,
      },
      favicon: "/favicon.svg",
      customCss: ["./src/styles/starlight-custom.css"],
      social: [
        {
          icon: "x.com",
          label: "X/Twitter",
          href: "https://x.com/rocketsim_app",
        },
        {
          icon: "youtube",
          label: "YouTube",
          href: "https://www.youtube.com/@rocketsimapp",
        },
        {
          icon: "linkedin",
          label: "LinkedIn",
          href: "https://linkedin.com/company/rocketsim",
        },
        {
          icon: "github",
          label: "GitHub",
          href: "https://github.com/AvdLee/RocketSimApp",
        },
      ],
      editLink: {
        baseUrl: "https://github.com/AvdLee/RocketSimApp/edit/master/docs/",
      },
      components: {
        Head: "./src/components/starlight/Head.astro",
        PageTitle: "./src/components/starlight/PageTitle.astro",
        Footer: "./src/components/starlight/Footer.astro",
        SiteTitle: "./src/components/starlight/SiteTitle.astro",
        PageSidebar: "./src/components/starlight/PageSidebar.astro",
      },
      sidebar: [
        {
          label: "Getting Started",
          collapsed: true,
          autogenerate: { directory: "docs/getting-started" },
        },
        {
          label: "Agentic Development",
          collapsed: true,
          items: [
            { slug: "docs/features/agentic-development" },
            { slug: "docs/features/agentic-development/browser-preview" },
            {
              slug: "docs/features/agentic-development/control-simulator-from-another-mac",
            },
            { slug: "docs/features/agentic-development/rocketsim-cli" },
            { slug: "docs/features/agentic-development/agent-skill" },
            { slug: "docs/features/agentic-development/flows" },
            { slug: "docs/features/agentic-development/flows/cloud-agents" },
            { slug: "docs/features/agentic-development/rs1-protocol" },
          ],
        },
        {
          label: "Screenshots & Recordings",
          collapsed: true,
          items: [
            { slug: "docs/features/capturing/screenshots" },
            { slug: "docs/features/capturing/recordings" },
            { slug: "docs/features/capturing/post-editor" },
            { slug: "docs/features/capturing/floating-thumbnail" },
            { slug: "docs/features/capturing/app-store-connect-optimization" },
            { slug: "docs/features/capturing/touch-indicators" },
            { slug: "docs/features/capturing/120-fps-recordings" },
          ],
        },
        {
          label: "Simulator Camera",
          link: "/docs/features/capturing/simulator-camera-support/",
        },
        {
          label: "Status Bar",
          link: "/docs/features/capturing/statusbar-appearance/",
        },
        {
          label: "Physical Devices",
          collapsed: true,
          autogenerate: { directory: "docs/features/physical-devices" },
        },
        {
          label: "Device Hub",
          link: "/docs/features/capturing/device-hub-support/",
        },
        {
          label: "Design Comparison",
          collapsed: true,
          autogenerate: { directory: "docs/features/design-comparison" },
        },
        {
          label: "App Actions",
          collapsed: true,
          autogenerate: { directory: "docs/features/app-actions" },
        },
        {
          label: "Networking",
          collapsed: true,
          autogenerate: { directory: "docs/features/networking" },
        },
        {
          label: "Build Insights",
          collapsed: true,
          autogenerate: { directory: "docs/features/build-insights" },
        },
        {
          label: "Performance",
          collapsed: true,
          autogenerate: { directory: "docs/features/performance" },
        },
        {
          label: "Accessibility",
          collapsed: true,
          autogenerate: { directory: "docs/features/accessibility" },
        },
        {
          label: "User Defaults Editor",
          link: "/docs/features/user-defaults-editor/",
        },
        {
          label: "RocketSim for Teams",
          collapsed: true,
          autogenerate: { directory: "docs/teams" },
        },
        {
          label: "Settings",
          collapsed: true,
          autogenerate: { directory: "docs/settings" },
        },
        {
          label: "Support",
          collapsed: true,
          autogenerate: { directory: "docs/support" },
        },
      ],
    }),
    mdx(),
    llmsTxtPostProcess(),
  ],
});
