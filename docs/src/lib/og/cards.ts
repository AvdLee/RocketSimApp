import { getCollection } from "astro:content";
import type { ImageMetadata } from "astro";

import { getPublishedPosts } from "@/lib/blog";
import { tracks, tutorials } from "@/lib/tutorials/tutorials";

import { docsCardId, ogCardId } from "./path";

/** One Open Graph image: what the `/og/` dev route draws and screenshots. */
export interface OgCard {
  /** Names the PNG in `public/og/`, such as `tutorials/save-your-first-flow`. */
  id: string;
  /** The small pill above the headline. */
  label: string;
  /** What the pill adds to the label, such as the reading time. */
  meta?: string;
  /** The pill's color. */
  accent: string;
  headline: string;
  /** One supporting sentence. */
  support?: string;
  /** The picture the page already shows, drawn as a framed crop. */
  picture?: ImageMetadata;
}

const blue = "var(--color-primary)";
const green = "var(--color-chapter-testing)";
const orange = "var(--color-chapter-design)";
const yellow = "var(--color-chapter-teams)";

// Pages whose title and description live in the page file or a one-off
// content file. Keep these words in step with the page's own `<h1>`.
const sitePages: OgCard[] = [
  {
    id: "site/default",
    label: "For iOS developers and AI agents",
    accent: blue,
    headline: "The Simulator, supercharged.",
    support: "30+ developer tools for you and your AI coding agent.",
  },
  {
    id: "site/features",
    label: "Features",
    accent: blue,
    headline: "Everything the Simulator is missing.",
    support:
      "Captures, network monitoring, app actions, accessibility, and AI automation.",
  },
  {
    id: "site/tutorials",
    label: "Tutorials",
    accent: blue,
    headline: "Teach your agent the Simulator.",
    support: "Step-by-step guides for agents and flows.",
  },
  {
    id: "site/blog",
    label: "Blog",
    accent: orange,
    headline: "iOS Simulator and Xcode, explained.",
    support: "Guides for Device Hub, AI agents, and faster testing.",
  },
  {
    id: "site/pricing",
    label: "Pricing",
    accent: blue,
    headline: "Choose the plan for your workflow.",
    support: "Free, Personal, or Teams.",
  },
  {
    id: "site/for-teams",
    label: "For Teams",
    accent: yellow,
    headline: "Faster iOS development, for your whole team.",
    support: "30+ Simulator workflows, plus team build insights.",
  },
  {
    id: "site/flows",
    label: "Flows",
    accent: "var(--color-chapter-agents)",
    headline: "Walk it once. Replay it forever.",
    support: "Save Simulator paths as flows your agent can replay.",
  },
  {
    id: "site/changelog",
    label: "Changelog",
    accent: blue,
    headline: "What is new in RocketSim.",
    support: "The latest app updates and release notes.",
  },
];

const docsSections: Record<string, string> = {
  "getting-started": "Getting started",
  features: "Docs",
  settings: "Settings",
  support: "Support",
  teams: "For Teams",
};

// The supporting sentence is at most two lines. Descriptions written for search
// results run longer, so take the first sentence, or leave the line out.
const MAX_SUPPORT_LENGTH = 100;
const supportFrom = (text?: string) => {
  const sentence = text?.match(/^.*?[.!?](?=\s|$)/)?.[0] ?? text;
  return sentence && sentence.length <= MAX_SUPPORT_LENGTH
    ? sentence
    : undefined;
};

const firstTutorialImage = (tutorial: (typeof tutorials)[number]) => {
  for (const step of tutorial.steps) {
    for (const block of step.blocks ?? []) {
      if (block.type === "image") return block.image;
    }
  }
  return undefined;
};

const tutorialCards = (): OgCard[] =>
  tutorials.map((tutorial) => {
    const track = tracks[tutorial.track];
    return {
      id: ogCardId("tutorials", tutorial.slug),
      label: track.name,
      meta: `${tutorial.minutes} min · ${tutorial.level}`,
      accent: track.color,
      headline: tutorial.title,
      support: tutorial.summary,
      picture: firstTutorialImage(tutorial),
    };
  });

const blogCards = async (): Promise<OgCard[]> => {
  const posts = await getPublishedPosts();
  return posts.map((post) => ({
    id: ogCardId("blog", post.id),
    label: "Blog",
    accent: orange,
    headline: post.data.title,
    picture: post.data.image,
  }));
};

const featureCards = async (): Promise<OgCard[]> => {
  const pages = await getCollection("feature-page", ({ data }) => !data.draft);
  return pages.map((page) => ({
    id: ogCardId("features", page.id),
    label: "Features",
    accent: blue,
    headline: page.data.hero.title,
    support: supportFrom(page.data.hero.subtitle),
  }));
};

const docsCards = async (): Promise<OgCard[]> => {
  const entries = await getCollection("docs");
  return entries
    .filter((entry) => entry.id !== "docs/404" && entry.id !== "404")
    .map((entry) => {
      const section = entry.id.split("/")[1] ?? "";
      return {
        id: docsCardId(entry.id),
        label: docsSections[section] ?? "Docs",
        accent: green,
        headline: entry.data.title,
        support: supportFrom(entry.data.description),
      };
    });
};

export const getOgCards = async (): Promise<OgCard[]> => [
  ...sitePages,
  ...(await featureCards()),
  ...tutorialCards(),
  ...(await blogCards()),
  ...(await docsCards()),
];
