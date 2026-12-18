# Experiments

One row per change that is meant to move a metric. Add a row in the same run as the change. Check results at least 28 days later (see `PLAYBOOK.md`). Do not change the same page's title or meta description again before the check date.

`Lane` is `seo` or `conversion`. For a `conversion` row the baseline is the page's primary-goal visitors, page visitors and rate (for example `12 of 340, 3.5%`), and the page is locked for 28 days. A new row with Lane `conversion` marks the run as a conversion run, which the guard sends to the owner for review.

SEO baselines and outcomes use the report's desktop or burst-days-excluded numbers, never the blended all-device ones: scraper bursts (non-desktop impressions far down the results, no clicks) make blended impressions, CTR and position move without any change in demand. The report's `## SEO experiment read-outs` table has both views and the page's CTR change relative to the site.

Outcome values: `pending`, `kept`, `reverted`, `inconclusive` (fewer than 50 impressions on the page in the window).

| Date | Page | Lane | Change | Hypothesis | Baseline (28 days) | Check on | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-07 | `/blog/fixing-devicehub-xcode-simulator/` | seo | Rewrote title and meta to lead with "Device Hub vs Simulator" / "What is Device Hub" phrasing from top queries | CTR rises above 2% while position stays near 6 | 7075 imp, 101 clicks, 1.4% CTR, pos 6.1 | 2027-01-04 | pending |
| 2026-12-07 | `/docs/features/capturing/device-hub-support/` | seo | Rewrote title and meta to name RocketSim + Xcode 27 Device Hub and screenshot/recording actions | CTR rises above 2% at similar position | 2367 imp, 33 clicks, 1.4% CTR, pos 7.0 | 2027-01-04 | pending |
| 2026-12-07 | `/docs/features/app-actions/deeplinks-universal-links/` | seo | Rewrote title and meta to "Test Deep Links in the iOS Simulator" | CTR rises from 0.6% toward 2% | 697 imp, 4 clicks, 0.6% CTR, pos 12.4 | 2027-01-04 | pending |
| 2026-12-14 | `/docs/features/capturing/touch-indicators/` | seo | Rewrote title and meta to "iOS Simulator Touch Indicators" and "show touches" phrasing | CTR rises above 2% while position stays near 6 | 1033 imp, 18 clicks, 1.7% CTR, pos 6.4 | 2027-01-11 | pending |
| 2026-12-14 | `/blog/xcodebuildmcp-xcode-mcp/` | seo | Rewrote title and meta to include XcodeBuildMCP, MobileBuildMCP, and Xcode MCP | CTR rises above 2% while position stays near 6.5 | 828 imp, 8 clicks, 1.0% CTR, pos 6.5 | 2027-01-11 | pending |
| 2026-12-14 | `/blog/ai-agents-ios-simulator/` | seo | Rewrote title and meta to "Xcode Simulator Agent" / "iOS Simulator agent" phrasing | CTR rises above 2% while position stays near 11 | 470 imp, 5 clicks, 1.1% CTR, pos 10.9 | 2027-01-11 | pending |

## Decisions with no page change

- 2026-12-07: No pending experiments to close (EXPERIMENTS table was empty).
- 2026-12-07: Skipped further CTR rewrites (`testing-ai-agents-ios-simulator`, `xcodebuildmcp-xcode-mcp`, `/features/agentic-development/`, agent-skill, agentic docs, `ios-simulator-mcp`) to stay within the 3-change cap; Device Hub + deeplinks had the largest impression × CTR-gap product.
- 2026-12-07: Homepage striking-distance queries (`rocket simulator`, `mac simulator`, `rocksim`, etc.) need homepage title/meta in `docs/src/config/config.json` / `pages/`, which are outside writable paths. Chapter copy would not match those queries. Wait for owner template work or another surface.
- 2026-12-07: Impression drops on Device Hub / recordings / agent-skill / for-teams look like cooling post-launch demand (positions still mid-pack). No body rewrite this week; watch next window.
- 2026-12-07: Content gap `rocketcyber pricing` is a different product; ignore. `voice over testing` added to backlog against the existing VoiceOver post.
- 2026-12-07: `/for-teams/` CTR opportunity is owner-only (marketing page template). Logged on backlog, not Needs you.
- 2026-12-07: AI referral (ChatGPT 92) recorded; no action per playbook.
- 2026-12-14: No experiments due. The 2026-12-07 title tests stay pending until 2027-01-04. Current window still shows those pages under 2% CTR, but one week is too early to keep, revert, or call inconclusive.
- 2026-12-14: Skipped CTR rewrites on `/blog/fixing-devicehub-xcode-simulator/`, `/docs/features/capturing/device-hub-support/`, and `/docs/features/app-actions/deeplinks-universal-links/` because the 28-day retitle cooldown is still open.
- 2026-12-14: `/features/` (1825 imp, 0.7% CTR, pos 4.2) and `/for-teams/` (697 imp, 1.6% CTR, pos 4.5) are owner-only. `/features/` title and meta live in `docs/src/content/features/-index.md`, outside writable paths. Logged on backlog, not Needs you.
- 2026-12-14: Skipped `/blog/ios-simulator-mcp/` this week. Title and description already use the exact query "iOS Simulator MCP". Impression × CTR-gap was smaller than the three pages we changed. Recheck after those experiments.
- 2026-12-14: Skipped `/features/agentic-development/` this week even though the live title is Browser Preview-heavy. The report has no query rows for that URL, so a title rewrite could not match measured top queries. Left on the backlog.
- 2026-12-14: `/blog/testing-ai-agents-ios-simulator/` left the CTR band (pos 15.6). No title rewrite. Watch next window.
- 2026-12-14: Homepage striking-distance queries are unchanged in kind. Same owner-only title/meta constraint as 2026-12-07.
- 2026-12-14: Traffic drops: Device Hub features post impressions 12091 to 7593 and position 4.6 to 6.5; Device Hub docs 3671 to 2109; Slow Animations 708 to 450 with CTR still 3.3%. Demand plus a modest position slip, not a snippet rewrite. No body change.
- 2026-12-14: Conversion findings (pricing drop, login 0%, claim-offer, features, for-teams, agent-skill, remote Mac mini post) have no playbook content action. Pricing and marketing templates are owner-only. Agent-skill is burst-filtered. No page edit.
- 2026-12-14: `/docs/features/accessibility/accessibility-audit/` is Discovered, currently not indexed. URL is in the sitemap and linked from docs, blog, and related accessibility pages. No page change for indexing. Indexing requests are not an owner item.
- 2026-12-14: Content gaps: ignore `rocketcyber pricing`, `sim software`, and `prospectsims`. `voice over testing` stays on the VoiceOver post backlog (19 imp, pos 38.2); no title rewrite because page CTR is 3.8%.
- 2026-12-14: AI referrals recorded: ChatGPT 87, Kagi 3, Gemini 3. No action.
