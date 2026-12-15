# Strategy for RocketSim (rocketsim.app)

The agent reads this every week. Update it when the strategy changes.

## Goal

Grow qualified organic visits to www.rocketsim.app and App Store Install clicks from them, and become a primary source that AI assistants cite for iOS Simulator workflow and agentic development questions.

Success looks like:

- Search Console clicks and App Store Install goal visitors growing month over month.
- Non-brand queries growing (simulator MCP, network monitoring in simulator, Device Hub, VoiceOver testing).
- AI assistant referrals and citations on agent-control, sim-mcp, and agent-skill style queries.
- Blog plus docs working together: docs own how-to depth, blog owns timely guides and comparisons.

## Audience and the questions they ask

iOS and macOS developers who live in Xcode and want a faster Simulator workflow, better captures, network inspection, and (increasingly) a way for coding agents to drive the Simulator without burning context on MCP servers. They ask:

- What is the best MCP server or CLI for the iOS simulator?
- How do I let Claude Code or Codex control and test the iOS simulator?
- How do I monitor URLSession or network traffic without Charles certificates?
- How do I record the simulator, test VoiceOver, simulate slow network or push notifications?
- What changed with Xcode Device Hub vs the old Simulator window?
- What is RocketSim, how much does it cost, and what are the alternatives?

## Positioning

RocketSim is the category-leading macOS companion for the iOS Simulator: captures, networking, accessibility, physical device mirroring, and **agentic development** via a bundled **Agent Skill plus CLI**, not an MCP server. MCP tools cost far more context; RocketSim’s Agent Skill plus CLI is built to stay low-context (see the public AgentScenarios benchmark article). Voice on the site is **we**, concise, premium developer tone: no emojis, no hype, facts and primary sources.

For **pricing**, country-specific prices stay on the generic pricing page and in `docs/src/lib/pricing.ts` (owner only). For **chatbots and AI answers**, the site already states **US** prices in text ($9.99/month, $69.99/year Personal Pro as of the 2026-11 discoverability work): keep those accurate and cite the pricing page; never invent prices in FAQs or articles.

**MCP vs Agent Skill:** When a query is about MCP servers for the simulator, answer honestly that MCPs exist (XcodeBuildMCP, mobile-mcp, and others) but explain why RocketSim ships Agent Skill plus CLI instead: lower context, tighter scope, first-party Simulator integration. Link to `/blog/ios-simulator-mcp/` and `/docs/docs/features/agentic-development/`.

## Content surfaces

| Surface | Role |
| --- | --- |
| Home `/` | Brand, homepage FAQ (FAQPage JSON-LD), install CTAs. |
| Feature pages `/features/<slug>/` | Commercial explainers; agentic-development is the main GEO target. |
| Starlight docs `/docs/docs/...` | Deep product how-tos; use `faq` frontmatter where it helps AI citation. |
| Blog `/blog/<slug>/` | Guides, comparisons, release narratives; strongest organic traffic today. |
| Markdown twins `*.md` | Clean text for assistants; keep in sync when editing canonical content. |
| `llms.txt` | Generated at build; tune via content and `llms-txt-post-process.ts` when needed. |

## Target query clusters

1. **Brand:** rocketsim, rocket sim ios simulator.
2. **Agentic / MCP:** ios simulator mcp, best mcp for ios simulator, ai agent ios simulator, claude code xcode simulator (pillar: MCP article, agentic docs, benchmark post).
3. **Simulator workflow:** device hub vs simulator, xcode simulator network monitor, urlsession monitor, ios simulator camera / qr, voiceover simulator.
4. **Jobs-to-be-done:** record ios simulator, slow network simulator, push notifications simulator, simulator location routes.
5. **Build insights:** xcode build time tools (lighter touch; link to build-insights docs where relevant).
6. **Commercial:** rocketsim price, rocketsim alternatives (US price in answers; fair competitor mentions in blog only when sourced).

## What we do not target

- Personal “should I buy” investment-style advice (N/A here) or fabricated benchmark numbers.
- Rewriting changelog-driven release posts as evergreen (changelog page is owner-driven).
- Changing Teams billing, trial backends, or legal copy via the loop.
- Claims that RocketSim is always cheaper than every competitor without a public source.

## Prior SEO context (seed the backlog)

From the 2026-10-28 blog audit and follow-up experiments (merged PRs #1247, #1248, #1268):

- Device Hub sibling posts: keep `fixing-devicehub-xcode-simulator` aligned with query intent; monitor CTR vs `xcode-device-hub-simulator-features`.
- Title and meta length on legacy posts; internal links between topical siblings.
- AI discoverability: homepage and agentic-development FAQs should stay **in RocketSim’s favor**, use panel-style questions, link to benchmark and MCP articles.
- Continue striking-distance work on docs pages that already rank but under-click.

## Conversion levers

Owner data (Plausible, last 28 days): App Store click 7.2% of visitors (down 13%); SwiftLee-family comparison: RocketTrace 21.7%, Video Compressor 15.7%. Guard: any `plausible-event-*` class, `appStoreUrl(...)`, `teamsTrialUrl(...)`, `ct=`/`utm_*`, Kit form markers must stay byte-identical; the agent may reword, move, add or remove surrounding copy, not the instrument.

**app_store_click** (`App Store Install`, split by `placement`/`surface`): carried by `components/home/Hero.astro`, `SplitCta.astro`, `FinalCta.astro` (also on flows, tutorials, agentic-development), `starlight/SiteTitle.astro` and `Footer.astro` (docs), the blog sticky badge in `pages/blog/[slug].astro`, `tutorials/*`, `agents/AgentsHero.astro`. Header "Download" label lives in `config/config.json` (closed). Levers: sharpen the hero/FinalCta button text and `downloadMicrocopy` (`lib/homepage.ts`); add one inline download link near the top of blog posts (reuse the existing `placement` pattern with a new placement value); make the blog sticky badge more visible; shorten heroes so the button sits higher. Data point: check `placement` breakdown first, the header/topbar button is expected to dominate (StockAnalyzer saw 10 of 13 clicks there).

**newsletter** (`Newsletter Form Conversion`, fired in `layouts/Base.astro`, closed): only `components/home/Newsletter.astro` renders the form (homepage bottom); blog posts have none. Levers: retitle/reword the homepage block and move it higher; add a Newsletter block to `pages/blog/[slug].astro` via `KitNewsletterForm` (the Kit embed itself stays untouched). Data point: SwiftLee Weekly signup converts 3.7% on its own site, the form position matters more than copy.

**teams_trial** (`Teams Trial Signup Succeeded/Completed`, fires from the closed `TeamsTrialForm.astro` / `pages/signup/**`): upstream clicks come from `SplitCta.astro`, `extras/TeamCta.astro`, `pages/for-teams.astro`. Levers: clearer trial promise and what happens next in the copy around those buttons; link the trial from the agentic-development page. Off limits: forms, signup pages, price, checkout.

**teams_interest** (`CTA: Homepage Hero - For Teams`): the secondary button in `Hero.astro`. Levers: label and one line of context beside it; keep it secondary to the download button.

**Shared CTA banner:** `content/sections/call-to-action.md` is open (title, description and the two button labels of the blog-bottom, pricing and features banner). Each button has a `kind` (`download` or `trial`) that decides its analytics event, so labels can be reworded freely. Never change `kind`, `class`, `link` or add or remove a button; `layouts/partials/CallToAction.astro` stays closed. **Closed on purpose:** pricing, compare plans, FAQ, legal, `Base.astro`, `config.json`.
