# Organic growth for RocketSim

This folder is the memory of the organic growth loop. Every Monday it measures search and AI visibility, decides what to change and ships small changes. Merge mode: `auto` for SEO changes. Default branch: `master`. Conversion lane (since 2026-12-11): changes that touch conversion elements (homepage and feature page chapters, store and pricing links, or an `EXPERIMENTS.md` row with Lane `conversion`) are opened as pull requests with the `organic-conversion` label and are never merged automatically while `conversion.lane.merge_mode` is `manual` in `site.json`.

## How the loop runs

| When | What | Where |
| --- | --- | --- |
| Monday 05:30 UTC | Collect Search Console, URL Inspection, HTTP and Plausible data, write the report | `.github/workflows/organic-loop.yml` runs `organic/engine/organic_report.py`, commits to `organic/reports/` |
| Right after | An agent reads `PLAYBOOK.md`, the report, `BACKLOG.md` and `EXPERIMENTS.md` and edits files | `agent` job (Cursor CLI, headless) |
| Then | The guard checks which files changed and how much, the site checks run, a pull request is opened and, in `auto` mode, merged | `organic/engine/organic_guard.py` |
| After a merge | Deploy, smoke test the live site, revert the merge if the smoke test fails | `verify` job |
| Last | One summary email | `organic/engine/organic_notify.py` (Resend) |
| Daily 07:00 UTC | Reminder before the Cursor API key expires | `key-expiry` job |

## Files

- `site.json`: all site specific settings (domain, Search Console and Plausible ids, conversion goal, URL sampling, writable paths, checks, merge mode, smoke URLs). Engine code never changes per site.
- `STRATEGY.md`, `PLAYBOOK.md`, `thresholds.json`, `BACKLOG.md`, `EXPERIMENTS.md`, `ai-visibility/`: the loop's memory and rules.
- `AGENT_PROMPT.md`: what the agent is told every week.
- `reports/`: generated weekly reports. Do not edit by hand.
- `engine/`: vendored from Mission Control `tools/organic-loop/`. Do not edit here, change the canonical copy and re-run its `install.py`.

## Secrets and variables (GitHub repository)

- `GSC_SERVICE_ACCOUNT_JSON`: Search Console service account key with access to the property in `site.json`.
- `PLAUSIBLE_API_KEY`: Plausible Stats API key for the site.
- `CURSOR_API_KEY`: runs the agent. Expires after 180 days. Set the variable `CURSOR_KEY_CREATED` (YYYY-MM-DD) so the key-expiry job can warn you.
- `RESEND_API_KEY`, variable `ORGANIC_EMAIL_TO` (or secret `REPORT_EMAIL`), optional variable `ORGANIC_EMAIL_FROM` (or secret `REPORT_FROM_EMAIL`): the summary email.
- Optional variable `ORGANIC_REQUEST_INDEXING=true`: request indexing through the Indexing API. Needs the service account to be an Owner of the property.
- Repository setting: Actions, "Allow GitHub Actions to create and approve pull requests" must be on.
