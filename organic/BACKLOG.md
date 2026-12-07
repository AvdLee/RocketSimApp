# Backlog

Ordered by expected impact. Items only the owner can do start with `Owner:`.

- [ ] `/blog/fixing-devicehub-xcode-simulator/`: title/meta experiment started 2026-12-07; re-check CTR ≥ 2% and position ≤ 7 on 2027-01-04 (was 1.4% CTR at pos 6.1 on 7075 impressions).
- [ ] `/docs/features/capturing/device-hub-support/`: title/meta experiment started 2026-12-07; re-check CTR ≥ 2% on 2027-01-04 (was 1.4% CTR at pos 7.0; impressions also down 46% WoW).
- [ ] `/docs/features/app-actions/deeplinks-universal-links/`: title/meta experiment started 2026-12-07; re-check CTR (was 0.6% at pos 12.4).
- [ ] Next CTR candidates after cooldown: `/blog/xcodebuildmcp-xcode-mcp/` (1.2% CTR, 847 imp, pos 6.2; include MobileBuildMCP phrasing), `/blog/testing-ai-agents-ios-simulator/` (1.7% CTR, pos 14.5), `/features/agentic-development/` (1.7% CTR; meta_title is Browser Preview-heavy), `/docs/features/agentic-development/agent-skill/` and index, `/blog/ios-simulator-mcp/`.
- [ ] Device Hub cluster: cross-links already present between `fixing-devicehub-xcode-simulator` and `xcode-device-hub-simulator-features`; strengthen only if new striking-distance queries appear without a matching section.
- [ ] `/blog/ios-simulator-mcp/`: continue 8-week indexing/query read from 2026-10-29 (`ios simulator mcp` still low volume).
- [ ] `/blog/how-to-test-voiceover-on-the-xcode-simulator/`: content gap for `voice over testing` (22 imp, pos 36.2); strengthen VoiceOver FAQ/heading when low-volume rule allows a body edit.
- [ ] AI visibility (2026-12 baseline, 9/17 prompts): agentic 0/3 for MCP/CLI/skills; keep MCP article + agentic FAQs answer-first. Workflow gaps: recordings/screenshots, GPS/deep links, camera/QR, UserDefaults editor, Build Insights.
- [ ] Internal linking: every blog post should link to at least one sibling post, one feature page, and one docs page per CONTENT-AUTHORING minimum; use the report to find orphans.
- [ ] Title and meta length on legacy posts (`monitor-urlsession…`, VoiceOver posts) when the low-volume rule allows and CTR opportunity fires.
- [ ] Docs `faq` frontmatter: add or strengthen on high-impression doc URLs when the report shows FAQ-style queries.
- [ ] Owner: `/for-teams/` CTR opportunity (660 imp, 1.4% CTR, pos 4.3) — page template outside agent writable paths.
- [ ] Owner: homepage title/meta for brand misspellings in striking distance (`rocket simulator` 1109 imp pos 8.2, `mac simulator`, `rocksim`) — lives in `docs/src/config/config.json` / `pages/`.
- [ ] Owner: App Store Connect price changes — update `docs/src/lib/pricing.ts`, pricing page, and FAQ price answers via helm-asc; not in agent writable paths.
- [ ] Owner: changelog and release narrative posts — not edited by the loop.
- [ ] Owner: `astro.config.ts` redirects, `robots.txt`, Teams trial forms, and anything under `.github/`.
