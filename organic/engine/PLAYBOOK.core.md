# Organic playbook

Read `STRATEGY.md` first. Numbers for the thresholds below live in `thresholds.json`, which `organic/engine/organic_report.py` also reads. Change a threshold there, not in code. Which files the agent may write lives in `site.json` (`agent.writable`, `agent.protected`) and is enforced by `organic/engine/organic_guard.py`, not by this text.

## Merge mode: {{merge_mode}}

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
8. (Workflow) Guard, checks, pull request, merge, deploy. A week where no site file changed (only `organic/`) opens no pull request: the notes are committed to `main`.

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
- `overdue_draft` and `draft_cadence`: an unpublished draft is past its `scheduledFor` by more than a day, or is scheduled less than 3 days after the previous article (a published article counts at its `publishedAt`). The publisher ships the oldest overdue draft at its run time and the site validation fails when the next draft is too close, so the queue stays stuck. Action: reschedule `scheduledFor` of the unpublished drafts (dates only) so the oldest is due at the next publisher run and each later one is at least 3 days and some hours after the previous; dry-run the publishes with `PUBLISH_DATE_OVERRIDE` and the site validation before finishing; read the publisher workflow log for the real cause. Never put it under `## Needs you`.
- `canonical_mismatch` and `http_error`: fix in the same run when the cause is in an allowed file, otherwise list it under Needs you.
- `traffic_drop`: impressions or clicks down more than 30% against the previous window while the previous window had at least 50 impressions. Look at which pages and queries moved before changing anything. A drop in demand with a stable position is not a ranking problem.
- `ai_referral`: record in the report summary. No action.

## Conversion lane

Applies only when `organic/site.json` has `conversion.lane.enabled: true`. Otherwise skip it. The workflow appends the site's KPI ids, the page lock and whether conversion changes merge automatically this week to the run context.

The goal is the site's conversion KPIs (`conversion.kpis`), not traffic. Every KPI is a visit-to-goal rate: unique visitors who reached the goal (a Plausible goal such as an App Store click, a banner click or a newsletter signup, or a visit to a confirmation page) divided by all unique visitors. The "Conversion" section of `reports/latest.md` has each KPI's site rate, the rate per top page (goal events by the page they fire on, page-visit goals by entry page) and what each KPI counts.

### Pick

- At most 1 to 3 pages or components per run, from `conversion_gap` (enough visitors, rate below the site rate for a KPI), `conversion_drop` (a significant drop), or a high-traffic page with a weak rate for a KPI that matters.
- Skip pages under `lane.min_page_visitors` and anything changed within `lane.page_lock_days` (check `EXPERIMENTS.md`). A shared component (header, inline banner, signup form) counts as one page.

### Levers (one per page per run)

- CTA wording: say what happens after the click instead of "Learn more".
- One extra CTA at a logical point (after the section that solves the reader's problem, or at the end of a long article). Never more than one new CTA per page.
- Copy around the CTA: the benefit in the reader's words, a use case from the page itself.
- Inline banners: placement next to the most relevant section, title and copy, the product that fits the article topic.
- The header and inline newsletter signup forms: headline, button text, the one-line promise of what subscribers get.
- Links to the owner's own products (apps, courses, newsletter) where they genuinely help the reader.
- Offers that already exist on the site (a free trial, a free lesson, the newsletter). Never invent an offer.

### Guardrails

The guard enforces the first three and rejects the whole run.

- Never change tracking: event names, `plausible-event-*` attributes, goal wiring, store link parameters, UTM and referral parameters, ids the analytics rely on (`lane.protected_tracking`). A new CTA copies a working tracked element exactly.
- One change per page or component per page lock. Never combine an SEO title or meta change with a conversion edit on the same page in one run. A file an organic pull request changed within the lock sends the pull request to owner review.
- Only edit the writable paths.
- No dark patterns: no fake urgency or scarcity, no countdowns, no confirmshaming, no pre-ticked boxes, no hidden costs.
- No misleading claims. No pricing, discount, legal, refund or guarantee claims. No invented numbers, ratings, user counts or testimonials: a number must already be on the site.
- Never touch checkout, payment, pricing or purchase flows. A confirmation page is a measuring point, not a lever.
- Write in the owner's voice (Antoine van der Lee): first person, plain words, no hype, no em dashes.
- Keep accessibility and layout intact: real links and buttons with descriptive text, alt text, contrast, no layout shift, mobile still works.

### Measure

- Baseline: the KPI's rate on that page (the site rate for a site-wide component) from this week's report: goal visitors of visitors, the rate and the 28 day window.
- Read it 28 days after the merge, or after `page_lock_days` when that is longer. Compare the page's change in rate with the site-wide change for the same KPI over the same windows: the site is the control, like for SEO.
- The default outcome is `inconclusive`. Use `kept` or `reverted` only when the page reached the report's `test_feasibility` sample per arm and the difference is clearly larger than the site's own movement. Revert a change that clearly hurt.

### Log and report

- One row per change in `EXPERIMENTS.md` with `Lane` = `conversion`. The Baseline cell starts with the KPI id: `<kpi id>: <rate> (<goal visitors> of <visitors>, <start> to <end>)`. The guard reads a new `conversion` row as the declaration that this is a conversion run; never log a conversion change as `seo`.
- The pull request body gets a `## Conversion changes` section (format below). The guard rejects the run when it is missing, empty, a placeholder, or a change lacks a field, a configured KPI id, a baseline rate and window, a `before -> after` change or a read date.
- Merging follows `conversion.lane.merge_mode`: `auto` merges like any other run when `merge.mode` is also `auto`; `manual` waits for the owner. Either way the pull request gets the `organic-conversion` label and `[conversion]` in the title, and the email and Slack update show the conversion changes right after the summary, marked "auto-merged" or "awaiting your review".

## Visual changes

A change that shows on a page (markup, components, styles, a new button, banner, image or table) is screenshotted on desktop and mobile after the site checks, and a separate reviewer judges it. A change that fails, or cannot be checked, is not merged automatically.

- Copy the spacing, alignment and component classes of the nearest similar block. A new element needs the same gap above and below it as its neighbours have: check what follows it, not only what precedes it.
- Look at the source of the surrounding layout before you add a wrapper. Sections often carry padding on one side only.
- Write every page path you changed visually to `.organic-pr/pages.txt`, one per line (for example `/features/`). For a shared component, list the pages that show it best.

## Pull request rules

- Branch `organic/YYYY-Www`, label `organic-weekly`, assigned to the repository owner. On the first Monday of the month the same pull request also carries the monthly procedure and the label `organic-monthly`.
- Title: `Organic YYYY-Www: <3 to 6 word summary>`. A conversion run puts `[conversion]` after the week: `Organic YYYY-Www: [conversion] <summary>` (the workflow adds it when missing).
- The body starts with these sections in this order (`## Conversion changes` only in a conversion run):

```
## Email summary
- <3 to 5 bullets, one short sentence each: what changed, why, and what to expect. Lead with the change. Do not repeat the headline numbers, the email shows them in a table. No jargon, no em dashes.>

## Needs you
- <owner-only actions, one line each, most valuable first. Write "Nothing this week." when empty.>

## Conversion changes
- Page: <page path or component, for example /blog/some-article/ (inline RocketSim banner)>
  KPI: <kpi id>, baseline <rate>% (<goal visitors> of <visitors> visitors, <start date> to <end date>)
  Change: "<text before>" -> "<text after>"
  Hypothesis: <why this should move the KPI, one sentence>
  Read on: <YYYY-MM-DD> (<days> days after the merge)
  Revert: <how to undo it>

## Evidence
<for each change: the finding, the numbers behind it, and the experiment row it created>

## Checks
<result of the site checks, and anything unrelated that failed>
```

## Monthly procedure (first Monday of the month)

1. Run every prompt in `ai-visibility/prompts.yml` through web search with synthesized answers as a proxy. Record per prompt: whether {{name}} or {{base_url}} is mentioned or cited, which domains and page types are cited, and which competitors appear.
2. Write `ai-visibility/YYYY-MM.md` with a per-type summary and the change since last month.
3. Turn gaps into backlog items. They go in the same run.

## Guardrails that never change

- No fabricated tests, quotes, numbers or results. Technical and financial claims need a primary source or the site's own data.
- Never delete or rename a live URL. Never change `robots.txt`, redirects, pricing, legal pages or app code (the guard blocks most of this).
- AI-written text must be checked against the sources before it ships. Prefer fewer, better pages.

Site-specific rules (what this site may change, what always needs the owner, copy rules) are in `organic/PLAYBOOK.md` under "Site rules". They add to this playbook; where a site file still repeats older generic text, this playbook wins.
