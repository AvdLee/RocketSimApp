# Experiments

One row per change that is meant to move a metric. Add a row in the same run as the change. Check results at least 28 days later (see `PLAYBOOK.md`). Do not change the same page's title or meta description again before the check date.

`Lane` is `seo` or `conversion`. For a `conversion` row the baseline is the page's primary-goal visitors, page visitors and rate (for example `12 of 340, 3.5%`), and the page is locked for 28 days. A new row with Lane `conversion` marks the run as a conversion run, which the guard sends to the owner for review.

Outcome values: `pending`, `kept`, `reverted`, `inconclusive` (fewer than 50 impressions on the page in the window).

| Date | Page | Lane | Change | Hypothesis | Baseline (28 days) | Check on | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-07 | `/blog/fixing-devicehub-xcode-simulator/` | seo | Rewrote title and meta to lead with "Device Hub vs Simulator" / "What is Device Hub" phrasing from top queries | CTR rises above 2% while position stays near 6 | 7075 imp, 101 clicks, 1.4% CTR, pos 6.1 | 2027-01-04 | pending |
| 2026-12-07 | `/docs/features/capturing/device-hub-support/` | seo | Rewrote title and meta to name RocketSim + Xcode 27 Device Hub and screenshot/recording actions | CTR rises above 2% at similar position | 2367 imp, 33 clicks, 1.4% CTR, pos 7.0 | 2027-01-04 | pending |
| 2026-12-07 | `/docs/features/app-actions/deeplinks-universal-links/` | seo | Rewrote title and meta to "Test Deep Links in the iOS Simulator" | CTR rises from 0.6% toward 2% | 697 imp, 4 clicks, 0.6% CTR, pos 12.4 | 2027-01-04 | pending |

## Decisions with no page change

- 2026-12-07: No pending experiments to close (EXPERIMENTS table was empty).
- 2026-12-07: Skipped further CTR rewrites (`testing-ai-agents-ios-simulator`, `xcodebuildmcp-xcode-mcp`, `/features/agentic-development/`, agent-skill, agentic docs, `ios-simulator-mcp`) to stay within the 3-change cap; Device Hub + deeplinks had the largest impression × CTR-gap product.
- 2026-12-07: Homepage striking-distance queries (`rocket simulator`, `mac simulator`, `rocksim`, etc.) need homepage title/meta in `docs/src/config/config.json` / `pages/`, which are outside writable paths. Chapter copy would not match those queries. Wait for owner template work or another surface.
- 2026-12-07: Impression drops on Device Hub / recordings / agent-skill / for-teams look like cooling post-launch demand (positions still mid-pack). No body rewrite this week; watch next window.
- 2026-12-07: Content gap `rocketcyber pricing` is a different product; ignore. `voice over testing` added to backlog against the existing VoiceOver post.
- 2026-12-07: `/for-teams/` CTR opportunity is owner-only (marketing page template). Logged on backlog, not Needs you.
- 2026-12-07: AI referral (ChatGPT 92) recorded; no action per playbook.
