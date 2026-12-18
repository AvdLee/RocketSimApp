# Experiments log rules

One row per change that is meant to move a metric. Add a row in the same run as the change. Check results at least 28 days later (see the playbook). Do not change the same page's title or meta description again before the check date.

`Lane` is `seo` or `conversion`. For a `conversion` row the Baseline cell starts with the KPI id from `site.json` `conversion.kpis`, then the page's rate for that KPI, its goal visitors of page visitors and the window (for example `store_click: 3.5% (12 of 340, 2026-11-16 to 2026-12-13)`), and the page is locked for `conversion.lane.page_lock_days`. The outcome compares the page's change with the site-wide change for the same KPI.

Outcome values: `pending`, `kept`, `reverted`, `inconclusive` (fewer than 50 clean impressions on the page in the window, or for the `conversion` lane too few visitors to show a significant change).

SEO baselines and outcomes use the report's desktop or burst-days-excluded numbers, never the blended all-device ones: scraper bursts (non-desktop impressions far down the results, no clicks) make blended impressions, CTR and position move without any change in demand. The report's `## SEO experiment read-outs` table has both views and the page's CTR change relative to the site.
