# Backlog

Ordered by expected impact. Items only the owner can do start with `Owner:`.

- [ ] `/blog/fixing-devicehub-xcode-simulator/`: title/meta experiment started 2026-12-07; re-check CTR ≥ 2% and position ≤ 7 on 2027-01-04 (was 1.4% CTR at pos 6.1 on 7075 impressions; 2026-W51 still 1.2% at pos 6.5 on 7164 impressions, cooldown open).
- [ ] `/docs/features/capturing/device-hub-support/`: title/meta experiment started 2026-12-07; re-check CTR ≥ 2% on 2027-01-04 (was 1.4% CTR at pos 7.0; 2026-W51 1.1% at pos 7.8 on 2109 impressions; impressions also down vs previous window).
- [ ] `/docs/features/app-actions/deeplinks-universal-links/`: title/meta experiment started 2026-12-07; re-check CTR on 2027-01-04 (was 0.6% at pos 12.4; 2026-W51 0.9% at pos 13.1).
- [ ] `/docs/features/capturing/touch-indicators/`: title/meta experiment started 2026-12-14; re-check CTR ≥ 2% on 2027-01-11 (was 1.7% CTR at pos 6.4 on 1033 impressions).
- [ ] `/blog/xcodebuildmcp-xcode-mcp/`: title/meta experiment started 2026-12-14; re-check CTR ≥ 2% on 2027-01-11 (was 1.0% CTR at pos 6.5 on 828 impressions; Search Console attributes the URL with UTM parameters).
- [ ] `/blog/ai-agents-ios-simulator/`: title/meta experiment started 2026-12-14; re-check CTR ≥ 2% on 2027-01-11 (was 1.1% CTR at pos 10.9 on 470 impressions).
- [ ] Conversion: docs sidebar and blog sticky badge copy ("Try this on your own app. Free download, no signup.") added 2026-12-21; read `app_store_click` for placements `docs-on-this-page` and `blog-sticky-badge` against the site rate on 2027-01-18 (baseline site 7.6%, 583 of 7668).
- [ ] Indexing: `/blog/claude-code-ios-simulator/` (unknown to Google) and `/blog/xcodebuildmcp-xcode-mcp/` (Discovered) got links from four indexed pages on 2026-12-21. Recheck the inspection sample; if still not indexed on 2027-01-18, strengthen the intros against `/blog/ios-simulator-mcp/` overlap.
- [ ] Next conversion candidates after the 14-day lock: `/tutorials/` (1.0% of 102, hero button already says "Free download"), `/features/agentic-development/` (4.3% of 94, down from 7.8%; `AgentsHero.astro` copy), mobile App Store path on blog posts (sticky badge is desktop only).
- [ ] `/docs/features/capturing/device-hub-support/`: after the title experiment closes (2027-01-04), add a keyboard section or FAQ for "device hub show keyboard" (22 imp, pos 9.5) and "device hub keyboard not working" (20 imp, pos 7.3).
- [ ] Next CTR candidates after cooldown: `/blog/ios-simulator-mcp/` (0.9% CTR, 549 imp, pos 9.1; title already matches "iOS Simulator MCP"), `/features/agentic-development/` (1.3% CTR, 848 imp, pos 7.3; no query rows this window; meta_title is Browser Preview-heavy), `/docs/features/agentic-development/agent-skill/` (burst-filtered; desktop pos 3.2 is outside the CTR band), `/docs/features/agentic-development/` (2.3% CTR, no longer a CTR opportunity), `/blog/testing-ai-agents-ios-simulator/` (1.4% CTR, 1052 imp, pos 15.6; outside the position 4 to 15 band).
- [ ] Device Hub cluster: cross-links already present between `fixing-devicehub-xcode-simulator` and `xcode-device-hub-simulator-features`; strengthen only if new striking-distance queries appear without a matching section. Watch impression drop on the features post (12091 to 7593) without a body rewrite while demand cools.
- [ ] `/blog/ios-simulator-mcp/`: continue 8-week indexing/query read from 2026-10-29 (`ios simulator mcp` still low volume: 29 imp, pos 7.8).
- [ ] `/docs/features/app-actions/location-simulation/`: content gap for `simulation gps` (14 imp, pos 38.5); add a GPS phrasing heading or FAQ when the page next gets a body edit.
- [ ] `/blog/how-to-test-voiceover-on-the-xcode-simulator/`: content gap for `voice over testing` (17 imp, pos 40.3 in 2026-W52); strengthen VoiceOver FAQ/heading when it is worth a body edit. Do not retitle: page CTR is 3.8%.
- [ ] `/docs/features/accessibility/accessibility-audit/`: Discovered, currently not indexed. Sitemap and internal links are present. Recheck next inspection sample. Do not change the page only because it is not indexed.
- [ ] AI visibility (2026-12 baseline, 9/17 prompts): agentic 0/3 for MCP/CLI/skills; keep MCP article + agentic FAQs answer-first. Workflow gaps: recordings/screenshots, GPS/deep links, camera/QR, UserDefaults editor, Build Insights.
- [ ] Internal linking: every blog post should link to at least one sibling post, one feature page, and one docs page per CONTENT-AUTHORING minimum; use the report to find orphans.
- [ ] Title and meta length on legacy posts (`monitor-urlsession…`, VoiceOver posts) when the low-volume rule allows and CTR opportunity fires.
- [ ] Docs `faq` frontmatter: add or strengthen on high-impression doc URLs when the report shows FAQ-style queries.
- [ ] Owner: `/features/` CTR opportunity (1825 imp, 0.7% CTR, pos 4.2). Title and meta live in `docs/src/content/features/-index.md` and `docs/src/pages/features/index.astro`, outside agent writable paths.
- [ ] Owner: `/for-teams/` CTR opportunity (697 imp, 1.6% CTR, pos 4.5). Page template outside agent writable paths.
- [ ] Owner: homepage title/meta for brand misspellings in striking distance (`rocket simulator` 1134 imp pos 8.1, `mac simulator`, `rocksim`) lives in `docs/src/config/config.json` / `pages/`.
- [ ] Owner: App Store Connect price changes. Update `docs/src/lib/pricing.ts`, pricing page, and FAQ price answers via helm-asc; not in agent writable paths.
- [ ] Owner: changelog and release narrative posts. Not edited by the loop.
- [ ] Owner: `astro.config.ts` redirects, `robots.txt`, Teams trial forms, and anything under `.github/`.
- [ ] Owner: `/pricing/` conversion drop (18.1% to 10.6%). Pricing templates and copy are owner-only.
