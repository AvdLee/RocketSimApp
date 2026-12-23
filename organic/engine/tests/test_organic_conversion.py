import datetime as dt
import os
import importlib.util
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path


# These tests describe the default layout (`organic/`), whatever the workflow sets for a site in a monorepo.
os.environ["ORGANIC_DIR"] = "organic"
os.environ["ORGANIC_BRANCH_PREFIX"] = "organic"

ENGINE = Path(__file__).parents[1]
sys.path.insert(0, str(ENGINE))


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ENGINE / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


conv = load("organic_conversion")
report = load("organic_report")

GOALS = conv.DEFAULT_GOALS
TH = {"conversion": {"min_visitors_for_conclusion": 100, "min_registrations_for_conclusion": 10, "poor_conversion_ratio": 0.5, "min_activated_for_topic": 2}}

# Plausible fixture: {(goal, dimension): [(key, value), ...]}; goal None means pageviews.
FIXTURE: dict = {
    (None, "event:page"): [("/", 600), ("/virtuagym/", 300), ("/blog/a/", 400), ("/blog/b/", 300), ("/nl/blog/c/", 50)],
    (None, "visit:source"): [("Google", 900), ("Direct / None", 700)],
    (None, "visit:utm_campaign"): [("(none)", 1400), ("launch", 200)],
    (None, "visit:device"): [("Desktop", 1000), ("Mobile", 600)],
    ("Signup CTA Click", "event:page"): [("/", 60), ("/virtuagym/", 30), ("/blog/a/", 40), ("/blog/b/", 3)],
    ("Signup CTA Click", "visit:source"): [("Google", 90)],
    ("Registration Completed", "event:props:landing"): [("/", 18), ("/virtuagym/", 10), ("/blog/a/", 12), ("/blog/b/", 0)],
    ("Registration Completed", "event:props:article"): [("a", 12)],
    ("Registration Completed", "event:props:source"): [("Google", 30)],
    ("Registration Completed", "event:props:lang"): [("en", 38), ("nl", 2)],
    ("Virtuagym Connection Succeeded", "event:props:landing"): [("/", 4), ("/blog/a/", 3)],
    ("Virtuagym Connection Succeeded", "event:props:article"): [("a", 3)],
}
TOTALS = {None: 1200, "Signup CTA Click": 133, "Registration Completed": 40, "Email Verified": 30, "Virtuagym Connection Succeeded": 7}


class FakePlausible:
    def __init__(self, fixture=None, fail_on=None, totals=None):
        self.totals = TOTALS if totals is None else totals
        self.fixture = FIXTURE if fixture is None else fixture
        self.fail_on = fail_on
        self.calls = []

    def query(self, body):
        self.calls.append(body)
        goal = None
        for flt in body.get("filters", []):
            if flt[1] == "event:goal":
                goal = flt[2][0]
        if self.fail_on and goal == self.fail_on:
            raise RuntimeError("boom")
        dims = body.get("dimensions")
        if not dims:
            return {"results": [{"metrics": [self.totals.get(goal, 0)] * len(body["metrics"])}]}
        rows = self.fixture.get((goal, dims[0]), [])
        return {"results": [{"dimensions": [k], "metrics": [v] * len(body["metrics"])} for k, v in rows]}


def kpis(**overrides):
    data = {
        "definitionsVersion": "1",
        "window": {"from": "a", "to": "b"},
        "acquisition": {
            "bySource": [{"source": "google", "campaign": "launch", "registrations": 30, "verified": 25, "connected": 6, "activated": 3}],
            "byLanding": [
                {"landing": "/blog/a/", "registrations": 12, "verified": 11, "connected": 5, "activated": 3},
                {"landing": "/", "registrations": 18, "verified": 14, "connected": 2, "activated": 0},
            ],
            "byArticle": [{"article": "a", "registrations": 12, "verified": 11, "connected": 5, "activated": 3}],
            "byLanguage": [],
            "byDevice": [],
        },
        "totals": {"registrations": 41, "verified": 33, "connected": 8, "firstIntervention": 3},
        "minSampleNote": "small sample",
    }
    data.update(overrides)
    return data


def build(kpi_fetcher=None, client=None):
    return conv.build_conversion_section(
        client or FakePlausible(), site_id="x", date_range=["2026-11-01", "2026-11-28"], goals=GOALS, thresholds=TH, kpi_fetcher=kpi_fetcher
    )


def row(section, dimension, key):
    return next(r for r in section["tables"][dimension] if r["key"] == key)


class KeyTests(unittest.TestCase):
    def test_normalisation(self):
        self.assertEqual(conv.normalise_path("https://retaingym.com/NL/blog/x?utm=1"), "/nl/blog/x/")
        self.assertEqual(conv.normalise_path("/robots.txt"), "/robots.txt")
        self.assertEqual(conv.article_slug("/nl/blog/some-slug/"), "some-slug")
        self.assertEqual(conv.article_slug("Some-Slug.md"), "some-slug")
        self.assertTrue(conv.is_article_path("/nl/blog/x/"))
        self.assertFalse(conv.is_article_path("/blog/"))
        self.assertEqual(conv.language_of_path("/nl/contact/"), "nl")
        self.assertEqual(conv.normalise_key("source", "(none)"), "")


class SectionTests(unittest.TestCase):
    def test_plausible_only_rows_and_activation_unknown(self):
        section = build()
        self.assertEqual(section["internal"]["status"], "unavailable")
        landing = row(section, "landing", "/blog/a/")
        self.assertEqual((landing["visitors"], landing["cta_clicks"], landing["registrations"], landing["connected"]), (400, 40, 12, 3))
        self.assertIsNone(landing["activated"])
        self.assertEqual(landing["evidence"], "sufficient")
        self.assertEqual(row(section, "article", "a")["registrations"], 12)
        self.assertEqual(row(section, "language", "nl")["visitors"], 50)
        self.assertEqual(row(section, "language", "nl")["evidence"], "insufficient")
        self.assertEqual(section["totals"]["registrations"], 40)

    def test_internal_numbers_are_authoritative_and_prioritised(self):
        section = build(kpi_fetcher=lambda a, b: kpis())
        self.assertEqual(section["internal"]["status"], "ok")
        landing = section["tables"]["landing"]
        self.assertEqual(landing[0]["key"], "/blog/a/")  # activated first, not traffic
        self.assertEqual(landing[0]["activated"], 3)
        self.assertEqual(section["totals"]["registrations"], 41)
        self.assertEqual(section["totals"]["activated"], 3)
        self.assertEqual(row(section, "campaign", "launch")["activated"], 3)

    def test_internal_failure_is_reported_without_token(self):
        def failing(a, b):
            raise conv.ConversionError("KPI endpoint answered HTTP 401")

        section = build(kpi_fetcher=failing)
        self.assertEqual(section["internal"]["status"], "unavailable")
        self.assertNotIn("Bearer", json.dumps(section))

    def test_failed_goal_query_becomes_warning_not_crash(self):
        section = build(client=FakePlausible(fail_on="Email Verified"))
        self.assertTrue(any("Email Verified" in w for w in section["warnings"]))
        self.assertEqual(row(section, "landing", "/")["registrations"], 18)

    def test_poor_page_requires_traffic_and_relative_underperformance(self):
        section = build()
        flags = {(f["kind"], f["key"]) for f in section["poor_pages"]}
        # /blog/b/ has 300 visitors, 0 registrations and 3 CTA clicks against healthy peers.
        self.assertIn(("registration", "/blog/b/"), flags)
        self.assertIn(("cta", "/blog/b/"), flags)
        # Healthy pages and the low-traffic nl article are not flagged.
        self.assertNotIn(("registration", "/"), flags)
        self.assertFalse([f for f in section["poor_pages"] if f["key"] == "c"])

    def test_nothing_flagged_without_enough_visitors(self):
        small = {k: [(key, max(1, v // 20)) for key, v in rows] for k, rows in FIXTURE.items()}
        section = build(client=FakePlausible(small, totals={k: v // 20 for k, v in TOTALS.items()}))
        self.assertEqual(section["poor_pages"], [])
        self.assertTrue(all(r["evidence"] == "insufficient" for r in section["tables"]["landing"]))
        findings = conv.build_conversion_findings(section, [])
        self.assertIn("conversion_insufficient_evidence", {f["id"] for f in findings})
        text = "\n".join(conv.render_conversion_markdown(section))
        self.assertIn("insufficient", text)
        self.assertIn("Make no conclusions", text)

    def test_topics_need_activated_gyms_for_a_conclusion(self):
        section = build(kpi_fetcher=lambda a, b: kpis())
        topics = {(t["dimension"], t["key"]): t for t in section["topics"]}
        self.assertTrue(topics[("article", "a")]["conclusion"])
        self.assertFalse(topics[("landing", "/")]["conclusion"])
        self.assertEqual(section["topics"][0]["key"], "a")

    def test_markdown_lists_unavailable_internal_kpis(self):
        text = "\n".join(conv.render_conversion_markdown(build()))
        self.assertIn("Internal KPIs unavailable", text)
        self.assertIn("do not infer", text)
        self.assertIn("### Pages with traffic but poor conversion", text)


class KpiFetchTests(unittest.TestCase):
    def test_default_fetcher_skips_without_token(self):
        self.assertIsNone(conv.default_kpi_fetcher("https://app.retaingym.com", {}))
        self.assertIsNone(conv.default_kpi_fetcher("https://app.retaingym.com", {"ADMIN_API_TOKEN": "  "}))
        self.assertIsNotNone(conv.default_kpi_fetcher("https://app.retaingym.com", {"ADMIN_API_TOKEN": "t"}))

    def test_request_shape_and_validation(self):
        seen = {}

        def opener(request, timeout):
            seen["url"] = request.full_url
            seen["auth"] = request.get_header("Authorization")
            return io.BytesIO(json.dumps(kpis()).encode())

        data = conv.fetch_internal_kpis("https://app.example/", "secret", "2026-11-01", "2026-11-28", opener=opener)
        self.assertEqual(seen["url"], "https://app.example/api/admin/kpis?from=2026-11-01&to=2026-11-28")
        self.assertEqual(seen["auth"], "Bearer secret")
        self.assertIn("acquisition", data)
        with self.assertRaises(conv.ConversionError):
            conv.fetch_internal_kpis("http://app.example", "secret", "a", "b", opener=opener)
        with self.assertRaises(conv.ConversionError):
            conv.fetch_internal_kpis("https://app.example", "secret", "a", "b", opener=lambda r, timeout: io.BytesIO(b"[]"))

        def http_error(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 401, "no", {}, None)

        with self.assertRaises(conv.ConversionError) as ctx:
            conv.fetch_internal_kpis("https://app.example", "secret", "a", "b", opener=http_error)
        self.assertNotIn("secret", str(ctx.exception))


EXPERIMENTS = """# Experiments

| Date | Page | Change | Hypothesis | Primary KPI | Baseline (28 days) | Baseline conversions | Check on | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-05 | /blog/a/ | Added CTA | More clicks | registration rate | 40 impr | 300 visitors, 3 reg | 2026-11-02 | pending |
| 2026-10-12 | /virtuagym/ | Retitle | More | registration rate | - | - | 2026-11-09 | pending |
| 2026-11-16 | /blog/b/ | Intro | More | registration rate | - | - | 2026-12-14 | pending |
| 2026-10-19 | site-wide | Links | More | registration rate | - | - | 2026-11-16 | pending |
| 2026-09-01 | /old/ | Done | x | registration rate | - | - | 2026-09-29 | kept |

## Decisions with no page change
"""

LEGACY = """| Date | Page | Change | Hypothesis | Baseline (28 days) | Check on | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-10-05 | /blog/a/ | x | y | 10 impr | 2026-11-02 | pending |
"""


class ExperimentTests(unittest.TestCase):
    def test_parse_new_and_legacy_tables(self):
        rows = conv.parse_experiments(EXPERIMENTS)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["baseline_conversions"], "300 visitors, 3 reg")
        legacy = conv.parse_experiments(LEGACY)
        self.assertEqual(legacy[0]["baseline_conversions"] if "baseline_conversions" in legacy[0] else "", "")
        self.assertEqual(legacy[0]["outcome"], "pending")

    def test_only_merged_and_complete_windows_are_compared(self):
        merges = {dt.date(2026, 10, 5): dt.date(2026, 10, 6), dt.date(2026, 11, 16): dt.date(2026, 11, 17)}

        def metrics(path, start, end):
            before = end < dt.date(2026, 10, 6)
            return {"visitors": 200, "cta_clicks": 20, "registrations": 10 if before else 20, "connected": 1, "activated": None}

        results = conv.monitor_experiments(
            EXPERIMENTS,
            today=dt.date(2026, 12, 7),
            thresholds=TH,
            merge_lookup=lambda day: merges.get(day),
            metrics_fetcher=metrics,
        )
        by_page = {r["page"]: r for r in results}
        self.assertEqual(len(results), 4)  # the kept row is not monitored
        self.assertEqual(by_page["/blog/a/"]["status"], "up")
        self.assertAlmostEqual(by_page["/blog/a/"]["change_ratio"], 1.0)
        self.assertEqual(by_page["/virtuagym/"]["status"], "not_merged")
        self.assertEqual(by_page["/blog/b/"]["status"], "too_early")
        self.assertEqual(by_page["/blog/b/"]["comparable_from"], "2026-12-16")
        self.assertEqual(by_page["site-wide"]["status"], "no_page")

    def test_small_windows_are_inconclusive_not_compared(self):
        results = conv.monitor_experiments(
            EXPERIMENTS,
            today=dt.date(2026, 12, 7),
            thresholds=TH,
            merge_lookup=lambda day: dt.date(2026, 10, 6) if day == dt.date(2026, 10, 5) else None,
            metrics_fetcher=lambda p, s, e: {"visitors": 30, "cta_clicks": 1, "registrations": 1},
        )
        first = next(r for r in results if r["page"] == "/blog/a/")
        self.assertEqual(first["status"], "inconclusive")
        self.assertNotIn("change_ratio", first)

    def test_limited_registrations_are_inconclusive(self):
        results = conv.monitor_experiments(
            EXPERIMENTS,
            today=dt.date(2026, 12, 7),
            thresholds=TH,
            merge_lookup=lambda day: dt.date(2026, 10, 6) if day == dt.date(2026, 10, 5) else None,
            metrics_fetcher=lambda p, s, e: {"visitors": 500, "cta_clicks": 30, "registrations": 3},
        )
        first = next(r for r in results if r["page"] == "/blog/a/")
        self.assertEqual(first["status"], "inconclusive")
        self.assertIn("Too few registrations", first["note"])

    def test_window_metrics_uses_page_filters(self):
        client = FakePlausible({})
        metrics = conv.window_metrics(client, "x", "/blog/a/", dt.date(2026, 11, 1), dt.date(2026, 11, 28), GOALS, lambda a, b: kpis())
        self.assertEqual(metrics["activated"], 3)
        self.assertEqual(metrics["registrations"], 12)
        self.assertTrue(all(["is", "event:page", ["/blog/a/"]] in c["filters"] or ["is", "event:props:landing", ["/blog/a/"]] in c["filters"] for c in client.calls))


class ReportIntegrationTests(unittest.TestCase):
    def test_build_report_adds_conversion_and_markdown(self):
        site = {
            "conversion": {"label": "Registrations", "goal_terms": ["Registration Completed"]},
            "conversion_goals": GOALS,
            "app_url": "https://app.example",
        }
        built = report.build_report(
            today=dt.date(2026, 12, 7),
            thresholds={**report.DEFAULT_THRESHOLDS, **TH},
            base_url="https://x.example",
            gsc_site="sc-domain:x.example",
            plausible_site="x.example",
            content_dir=Path("/nonexistent"),
            gsc_client_factory=lambda: None,
            plausible_client_factory=lambda: FakePlausible(),
            http_text_fetcher=lambda url: "",
            http_status_fetcher=lambda url: 200,
            indexing_client_factory=lambda: None,
            site_config={**report.organic_config.DEFAULT_SITE, **site},
            experiments_markdown=LEGACY,
            merge_lookup=lambda day: None,
            kpi_fetcher=lambda a, b: kpis(),
        )
        self.assertEqual(built["conversion"]["status"], "ok")
        self.assertEqual(built["conversion"]["experiments"][0]["status"], "not_merged")
        self.assertIn("conversion_funnel", built["headline"])
        markdown = report.render_markdown(built)
        self.assertIn("## Conversion (registration to activated gym)", markdown)
        self.assertLess(markdown.index("## Conversion"), markdown.index("## Findings"))


if __name__ == "__main__":
    unittest.main()
