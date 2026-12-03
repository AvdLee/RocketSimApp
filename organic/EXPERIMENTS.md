# Experiments

One row per change that is meant to move a metric. Add a row in the same run as the change. Check results at least 28 days later (see `PLAYBOOK.md`). Do not change the same page's title or meta description again before the check date.

Outcome values: `pending`, `kept`, `reverted`, `inconclusive` (fewer than 50 impressions on the page in the window).

| Date | Page | Change | Hypothesis | Baseline (28 days) | Check on | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-03 | `/blog/fixing-devicehub-xcode-simulator/` | Rewrote title and meta to lead with “What Is Xcode Device Hub vs Simulator?” and match “what is device hub” / “device hub vs simulator” phrasing | CTR rises above 2% while holding position ≤ 7 | 7357 imp, 126 clicks, 1.7% CTR, pos 5.4 | 2026-12-31 | pending |
| 2026-12-03 | `/docs/features/capturing/device-hub-support/` | Retitled to “Device Hub Screenshots and Captures”, rewrote meta, added FAQ “How do I take screenshots in Xcode Device Hub?” | CTR rises above 2.5% by matching screenshot-shortcut intent | 2479 imp, 49 clicks, 2.0% CTR, pos 6.2 | 2026-12-31 | pending |
| 2026-12-03 | `/features/agentic-development/` | Replaced Browser Preview meta title/description with CLI and Agent Skill wording | CTR rises above 2.5%; brand queries for CLI/Agent Skill start clicking | 695 imp, 12 clicks, 1.7% CTR, pos 6.1 | 2026-12-31 | pending |

## Decisions with no page change

- **2026-W49 homepage striking-distance queries** (`rocket simulator`, `mac simulator`, `app simulator`, `rocksim`, and similar): mostly typo or generic simulator-download intent. No homepage copy change; rewriting for game/download queries would dilute qualified traffic.
- **2026-W49 traffic drops** on Device Hub sibling, recordings, camera, teams, and several docs URLs: sitewide average position worsened (4.9 → 6.7) while impressions were flat (+1%). Treated as demand/SERP mix shift, not a single-page failure. Watched Device Hub cluster via the CTR rewrites above instead of broader rewrites.
- **2026-W49 `/changelog/` CTR opportunity**: owner-only surface; skipped.
- **2026-W49 network-speed-control hash URLs at 0% CTR**: parent page CTR is healthy (3.2%); no title rewrite for fragments.
- **2026-W49 content gap `rocketcyber pricing`**: unrelated brand collision; ignored.
- **2026-W49 `/blog/xcodebuildmcp-xcode-mcp/` and `/blog/testing-ai-agents-ios-simulator/` CTR opportunities**: deferred to stay within the 3-change cap; higher-impression Device Hub and agentic meta mismatch took priority.
- **2026-W49 Device Hub keyboard queries** (`device hub keyboard not working`, `device hub show keyboard`): not answered by our docs; did not bait the title. Left for a future owned troubleshooting note if Apple-side guidance is clear.
