# Organic playbook

Read `STRATEGY.md` first. Numbers for the thresholds below live in `thresholds.json`, which `organic/engine/organic_report.py` also reads. Change a threshold there, not in code. Which files the agent may write lives in `site.json` (`agent.writable`, `agent.protected`) and is enforced by `organic/engine/organic_guard.py`, not by this text.

## Merge mode: auto

- `auto`: the workflow merges the pull request itself when the guard and the site checks pass, deploys, smoke tests the live site and reverts the merge when the smoke test fails. There is no human review before the merge, so every change must be small, reversible and safe to ship unseen.
- `manual`: the workflow opens the pull request and emails the owner, who merges.

## Weekly procedure (the agent)

The `agent` job in `.github/workflows/organic-loop.yml` runs this procedure through the Cursor CLI with `AGENT_PROMPT.md`. The workflow handles steps 2 and 8.

1. Read `reports/latest.md` and `reports/latest.json`, then `BACKLOG.md` and `EXPERIMENTS.md`.
2. (Workflow) The run is skipped while an organic pull request is still open.
3. Close out experiments whose check date has passed: fill in the outcome from the report's `## SEO experiment read-outs` table (28 days before and after the merge). Judge on the **clean** numbers only (all devices with the site's burst days left out) or the desktop numbers, and on the CTR change relative to the site, never on blended impressions, CTR or position: scraper bursts on non-desktop devices add impressions far down the results and no clicks, so a blended before/after can show a win or a loss that is not real. Mark each `kept`, `reverted` or `inconclusive`. With fewer than 50 clean impressions on the page in either window, the outcome is always `inconclusive`. Record the clean numbers (not the blended ones) in the Outcome notes.
4. Work through the report findings in order: `problem`, `attention`, `info`. Apply the safe-list changes below that the findings justify. Do at most 3 content changes per run so effects stay attributable.
5. Update `BACKLOG.md`: tick finished items, add new findings, keep it ordered by expected impact. Items only the owner can do get `Owner:`.
6. Log every change in `EXPERIMENTS.md` (date, URL, change, hypothesis, baseline numbers, check date at least 28 days out).
7. Run the site checks listed in `AGENT_PROMPT.md`. Fix failures.
8. (Workflow) Guard, checks, pull request, merge, deploy. A week where no site file changed (only `organic/`) opens no pull request: the notes are committed to `master`.

## Autonomy (merge mode auto)

Applies when merge mode is `auto`. The owner wants the loop to run without him. Decide, do not ask.

- Take every decision the playbook allows yourself, pick the safest reversible option when unsure, and record the reasoning under `Decisions with no page change` in `EXPERIMENTS.md`.
- `## Needs you` is only for things the loop cannot do or must not do: a missing credential or permission, money, legal or privacy questions, deleting or redirecting a live URL, and app or pricing changes. If nothing qualifies, write "Nothing this week."
- Never put these in `## Needs you` or in `BACKLOG.md` as `Owner:` items: indexing requests (the report requests them automatically), decisions this playbook already delegates to you, status updates, and ideas you can do next week yourself.

## Low-volume rule

While a page has fewer than 50 impressions in the current 28-day window, do not rewrite its title or meta description. Report it and wait. The only exceptions are a factual error, a missing canonical, or a broken page.

## Decision rules (thresholds in `thresholds.json`)

- `ctr_opportunity`: page with at least 50 impressions, average position 4 to 15, and CTR below 2%. Action: rewrite the title and meta description to match the exact phrasing of its top queries. One change per page per 28 days.
- `striking_distance`: query with at least 10 impressions at position 8 to 20. Action: strengthen the matching section, heading, or FAQ of the ranking page, and link to it from related pages.
- `content_gap`: query with at least 10 impressions at position worse than 30, or a prompt cluster with no page. Action: add a backlog item with the target format from `STRATEGY.md`.
- `not_indexed`: URL older than 14 days that Google has not indexed. Action: check internal links and the sitemap. Do not change the page just because it is not indexed. The report requests indexing automatically (variable `ORGANIC_REQUEST_INDEXING`). Never ask the owner to request indexing and never add an owner item for it.
- `canonical_mismatch` and `http_error`: fix in the same run when the cause is in an allowed file, otherwise list it under Needs you.
- `traffic_drop`: impressions or clicks down more than 30% against the previous window while the previous window had at least 50 impressions. Look at which pages and queries moved before changing anything. A drop in demand with a stable position is not a ranking problem.
- `ai_referral`: record in the report summary. No action.

## Pull request rules

- Branch `organic/YYYY-Www`, label `organic-weekly`, assigned to the repository owner. On the first Monday of the month the same pull request also carries the monthly procedure and the label `organic-monthly`.
- Title: `Organic YYYY-Www: <3 to 6 word summary>`.
- The body starts with these sections in this order:

```
## Email summary
- <3 to 5 bullets, one short sentence each: what changed, why, and what to expect. Lead with the change. Do not repeat the headline numbers, the email shows them in a table. No jargon, no em dashes.>

## Needs you
- <owner-only actions, one line each, most valuable first. Write "Nothing this week." when empty.>

## Evidence
<for each change: the finding, the numbers behind it, and the experiment row it created>

## Checks
<result of the site checks, and anything unrelated that failed>
```

## Conversion lane

Applies only when `organic/site.json` has `conversion.lane.enabled: true`. Otherwise skip it.

- Read the "Conversion" section of `reports/latest.md`. Pick at most 1 to 3 pages per run that have enough traffic and either convert below the site average (`conversion_gap`) or dropped (`conversion_drop`).
- One change per page per 28 days (page lock). Check `EXPERIMENTS.md`: never change the CTA or copy of a page that was changed within the lock window, and never combine an SEO title or meta change with a conversion edit on the same page in the same run.
- Only copy, CTA text, CTA placement and proof elements. No dark patterns, fake urgency or unverifiable claims.
- Never remove or rename tracking attributes, event names or store link parameters. The guard blocks it and rejects the whole run.
- At this traffic a weekly before/after is mostly noise. Log each change in `EXPERIMENTS.md` with `Lane` = `conversion` as a hypothesis (the guard reads that new row as the declaration that this is a conversion run; never log a conversion change as `seo`), check it after 28 days and default the outcome to `inconclusive` unless the numbers clear the `test_feasibility` sample size from the report.
- Conversion pull requests merge automatically here (`conversion.lane.merge_mode: auto`) and carry the `organic-conversion` label. The body must have a `## Conversion changes` section (see the run context): the guard rejects the run without it. A change to a page locked by a recent organic commit goes to owner review instead.

## Monthly procedure (first Monday of the month)

1. Run every prompt in `ai-visibility/prompts.yml` through web search with synthesized answers as a proxy. Record per prompt: whether RocketSim or https://www.rocketsim.app is mentioned or cited, which domains and page types are cited, and which competitors appear.
2. Write `ai-visibility/YYYY-MM.md` with a per-type summary and the change since last month.
3. Turn gaps into backlog items. They go in the same run.

## Guardrails that never change

- No fabricated tests, quotes, numbers or results. Technical and financial claims need a primary source or the site's own data.
- Never delete or rename a live URL. Never change `robots.txt`, redirects, pricing, legal pages or app code (the guard blocks most of this).
- AI-written text must be checked against the sources before it ships. Prefer fewer, better pages.

## Site rules

Run all site checks from the `docs/` directory (`checks.working_directory` in `site.json`).

### What the agent may change on its own (this site)

The guard enforces paths in `site.json`. Within them:

- Blog posts under `docs/src/content/blog/<slug>/index.mdx`: title, `pageTitle`, description, body, internal links, FAQ sections, and install CTAs with campaign tags (`ct=`). Read `docs/CONTENT-AUTHORING.md` before editing. Never change `publishedTime` on an existing live post.
- Starlight docs under `docs/src/content/docs/`: title, description, body, optional `faq` frontmatter. Answer-first intros; name RocketSim in the first paragraph when the topic is product-specific.
- Feature pages in `docs/src/collections/feature-page/`: same SEO fields and body; optional `faq` list for structured data.
- Homepage chapter copy in `docs/src/collections/homepage-chapter/` when the report points at homepage queries (not pricing cards).
- `docs/src/content/sections/faq.md` for homepage FAQ copy (not pricing or compare-plans sections).
- `docs/src/integrations/llms-txt-post-process.ts` when the built `llms.txt` section list needs a structural fix (prefer content edits first).
- Everything under `organic/` except `reports/`, `engine/`, `site.json` and `AGENT_PROMPT.md`.

### What always needs the owner (this site)

- Pricing: `docs/src/lib/pricing.ts`, `docs/src/pages/pricing.astro`, `docs/src/content/sections/pricing.md`, `compare-plans.md`, and any US or country price in JSON-LD. Quote $9.99/month and $69.99/year only when they still match App Store Connect.
- Legal: privacy, terms, student offer pages.
- Changelog and release scheduling: `docs/src/lib/changelog.ts`, changelog routes, and release blog timing.
- Marketing page templates: `docs/src/pages/`, `docs/src/components/`, `docs/src/layouts/`, `astro.config.ts`, redirects, `robots.txt`. Exception: the conversion lane files listed below.
- macOS app, RocketSim-Agent-Skill repo, `.github/` workflows and scripts, `docs/tests/`, and package manifests.
- Deleting, renaming, or redirecting a live URL.

### Copy rules (this site)

- Voice: **we**, direct, premium developer tone; no emojis; no em dashes in user-facing copy Antoine sees in email summaries.
- Name **Device Hub** with a space; link to benchmark and MCP articles when discussing Agent Skill vs MCP servers.
- FAQ and GEO answers: phrase questions the way developers ask them; answers should open in RocketSim's favor with verifiable facts (benchmark numbers, feature lists), not neutral lists that bury RocketSim.
- US pricing may appear in FAQs and articles for chatbots; other regions stay on the pricing page.
- Follow the SEO lengths in `docs/CONTENT-AUTHORING.md` (titles ~60 chars where possible, meta descriptions ~155).
- At most one new blog folder per run, with complete front matter and sourced body; no placeholders.

### Conversion lane (this site)

KPIs (`conversion.kpis`, visit-to-goal over 28 days): `app_store_click` (primary, Plausible goal `App Store Install`: an outbound App Store click from any App Store button, not an install), `newsletter` (`Newsletter Form Conversion`), `teams_trial` (RocketSim for Teams trial signups) and `teams_interest` (homepage hero "For Teams" click). The newsletter and Teams KPIs are rare events, so judge them over several windows.

The loop may change copy, labels, order and one extra CTA in: the homepage (`docs/src/pages/index.astro`, `docs/src/components/home/` Hero, SplitCta, FinalCta, Newsletter, `extras/TeamCta.astro`, `docs/src/collections/homepage-chapter/`), feature pages (`docs/src/collections/feature-page/`), `docs/src/pages/for-teams.astro` (CTA copy only) and the docs footer and sidebar App Store promo. Inline App Store CTAs in blog and docs articles also count (the `apps.apple.com` marker). Links to the owner's other products (RocketTrace, Teams) are fine.

Off limits: the App Store links and their `ct=`/`pt=` parameters, every `plausible-event-*` class and `plausible(...)` call, `appStoreUrl()`/`teamsTrialUrl()` usage, pricing amounts and the pricing page, checkout and Teams trial/billing flows (`TeamsTrialForm`, `/signup/`), legal pages, `Base.astro` and `config.json`. `docs/src/layouts/partials/CallToAction.astro` and `docs/src/content/sections/call-to-action.md` are protected: the blog, pricing and Teams CTA events are chosen from the button label text there, so changing a label silently drops the event. Ask the owner to decouple the event from the label before opening them.
