import datetime as dt
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPT_PATH = Path(__file__).parents[1] / "organic_report.py"
SPEC = importlib.util.spec_from_file_location("organic_report", SCRIPT_PATH)
assert SPEC and SPEC.loader
organic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(organic)


SAMPLE_SITEMAP_INDEX = """<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap><loc>https://videocompression.app/sitemap-0.xml</loc></sitemap>
</sitemapindex>
"""

SAMPLE_SITEMAP_0 = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://videocompression.app/blog/example/</loc>
    <lastmod>2026-09-01T10:00:00+00:00</lastmod>
  </url>
</urlset>
"""


class OrganicReportTests(unittest.TestCase):
    def test_compute_windows_and_iso_week(self):
        today = dt.date(2026, 10, 23)
        windows = organic.compute_windows(today)
        self.assertEqual(windows["current"], ["2026-09-23", "2026-10-20"])
        self.assertEqual(windows["previous"], ["2026-08-26", "2026-09-22"])
        self.assertEqual(organic.iso_week_label(today), "2026-W43")

    def test_iso_week_year_boundary(self):
        self.assertEqual(organic.iso_week_label(dt.date(2025, 12, 29)), "2026-W01")
        self.assertEqual(organic.iso_week_label(dt.date(2026, 1, 1)), "2026-W01")

    def test_percentage_change_zero_previous(self):
        self.assertIsNone(organic.percentage_change(0, 0))
        self.assertEqual(organic.percentage_change(5, 0), 100.0)
        self.assertEqual(organic.percentage_change(10, 20), -50.0)

    def test_aggregate_weekly_impression_weighted_position(self):
        rows = [
            {"keys": ["2026-10-06"], "clicks": 1, "impressions": 10, "position": 8.0},
            {"keys": ["2026-10-07"], "clicks": 2, "impressions": 30, "position": 4.0},
        ]
        weekly = organic.aggregate_gsc_weekly(rows)
        self.assertEqual(len(weekly), 1)
        self.assertEqual(weekly[0]["week_start"], "2026-10-05")
        self.assertEqual(weekly[0]["impressions"], 40)
        self.assertAlmostEqual(weekly[0]["position"], 5.0)

    def test_parse_sitemap_index_and_child(self):
        children = organic.parse_url_locs(SAMPLE_SITEMAP_INDEX)
        self.assertEqual(children, ["https://videocompression.app/sitemap-0.xml"])
        pages = organic.parse_url_locs(SAMPLE_SITEMAP_0)
        self.assertEqual(pages, ["https://videocompression.app/blog/example/"])

    def test_collect_published_urls(self):
        def fetch_text(url: str) -> str:
            if url.endswith("sitemap-index.xml"):
                return SAMPLE_SITEMAP_INDEX
            return SAMPLE_SITEMAP_0

        urls, lastmods = organic.collect_published_urls(fetch_text, "https://videocompression.app")
        self.assertEqual(urls, ["https://videocompression.app/blog/example/"])
        self.assertIn("https://videocompression.app/blog/example/", lastmods)

    def test_front_matter_published_parsing(self):
        quoted = '---\npublishedAt: "2026-08-01T12:00:00Z"\n---\n'
        unquoted = "---\npublishedAt: 2026-08-02T12:00:00+00:00\n---\n"
        missing = "---\ntitle: Example\n---\n"
        self.assertEqual(
            organic.parse_front_matter_published(quoted).isoformat(),
            "2026-08-01T12:00:00+00:00",
        )
        self.assertEqual(
            organic.parse_front_matter_published(unquoted).date().isoformat(),
            "2026-08-02",
        )
        self.assertIsNone(organic.parse_front_matter_published(missing))

    def test_ai_source_matching(self):
        self.assertTrue(organic.is_ai_source("chatgpt.com"))
        self.assertTrue(organic.is_ai_source("Perplexity"))
        self.assertFalse(organic.is_ai_source("google"))

    def test_ctr_opportunity_positive_and_negative(self):
        report = {
            "gsc": {
                "status": "ok",
                "pages": [
                    {
                        "page": "https://videocompression.app/blog/a/",
                        "impressions": 100,
                        "position": 10.0,
                        "ctr": 0.01,
                    },
                    {
                        "page": "https://videocompression.app/blog/b/",
                        "impressions": 100,
                        "position": 3.0,
                        "ctr": 0.01,
                    },
                ],
                "queries": [],
                "summary": {"current": {}, "previous": {}},
            }
        }
        findings = organic.build_findings(report, organic.DEFAULT_THRESHOLDS)
        ids = [item["id"] for item in findings]
        self.assertIn("ctr_opportunity", ids)
        self.assertEqual(sum(1 for item in findings if item["id"] == "ctr_opportunity"), 1)

    def test_striking_distance_positive_and_negative(self):
        report = {
            "gsc": {
                "status": "ok",
                "pages": [],
                "queries": [
                    {
                        "query": "compress video",
                        "page": "https://videocompression.app/",
                        "impressions": 20,
                        "position": 12.0,
                    },
                    {
                        "query": "other",
                        "page": "https://videocompression.app/",
                        "impressions": 20,
                        "position": 5.0,
                    },
                ],
                "summary": {"current": {}, "previous": {}},
            }
        }
        findings = organic.build_findings(report, organic.DEFAULT_THRESHOLDS)
        self.assertEqual(
            [item["id"] for item in findings if item["id"] == "striking_distance"],
            ["striking_distance"],
        )

    def test_content_gap_positive_and_negative(self):
        report = {
            "gsc": {
                "status": "ok",
                "pages": [],
                "queries": [
                    {
                        "query": "gap",
                        "page": "https://videocompression.app/",
                        "impressions": 15,
                        "position": 35.0,
                    },
                    {
                        "query": "fine",
                        "page": "https://videocompression.app/",
                        "impressions": 15,
                        "position": 10.0,
                    },
                ],
                "summary": {"current": {}, "previous": {}},
            }
        }
        findings = organic.build_findings(report, organic.DEFAULT_THRESHOLDS)
        self.assertEqual(len([f for f in findings if f["id"] == "content_gap"]), 1)

    def test_not_indexed_age_rule(self):
        report = {
            "index": {
                "status": "ok",
                "urls": [
                    {
                        "url": "https://videocompression.app/blog/old/",
                        "verdict": "FAIL",
                        "coverage_state": "Crawled - currently not indexed",
                        "age_days": 20,
                    },
                    {
                        "url": "https://videocompression.app/blog/new/",
                        "verdict": "FAIL",
                        "coverage_state": "Crawled - currently not indexed",
                        "age_days": 5,
                    },
                    {
                        "url": "https://videocompression.app/blog/indexed/",
                        "verdict": "PASS",
                        "coverage_state": "Submitted and indexed",
                        "age_days": 30,
                        "canonical_matches": True,
                    },
                ],
            }
        }
        findings = organic.build_findings(report, organic.DEFAULT_THRESHOLDS)
        self.assertEqual([f["id"] for f in findings if f["id"] == "not_indexed"], ["not_indexed"])

    def test_traffic_drop_positive_and_negative(self):
        report = {
            "gsc": {
                "status": "ok",
                "pages": [
                    {
                        "page": "https://videocompression.app/blog/drop/",
                        "impressions": 20,
                        "prev_impressions": 100,
                    },
                    {
                        "page": "https://videocompression.app/blog/stable/",
                        "impressions": 80,
                        "prev_impressions": 100,
                    },
                ],
                "queries": [],
                "summary": {
                    "current": {"impressions": 100, "clicks": 10},
                    "previous": {"impressions": 200, "clicks": 10},
                },
            }
        }
        findings = organic.build_findings(report, organic.DEFAULT_THRESHOLDS)
        traffic = [f for f in findings if f["id"] == "traffic_drop"]
        self.assertGreaterEqual(len(traffic), 1)
        self.assertTrue(any("Page impressions dropped" in f["title"] for f in traffic))

    def test_http_error_and_ai_referral_findings(self):
        report = {
            "http": {
                "status": "ok",
                "checks": [{"url": "https://videocompression.app/x", "status_code": 404, "ok": False}],
            },
            "plausible": {
                "status": "ok",
                "ai_sources": [{"source": "chatgpt.com", "visitors": 3}],
            },
        }
        findings = organic.build_findings(report, organic.DEFAULT_THRESHOLDS)
        ids = {f["id"] for f in findings}
        self.assertIn("http_error", ids)
        self.assertIn("ai_referral", ids)

    def test_skips_findings_when_section_unavailable(self):
        report = {
            "gsc": organic.unavailable_section("missing"),
            "index": organic.unavailable_section("missing"),
            "http": organic.unavailable_section("missing"),
            "plausible": organic.unavailable_section("missing"),
        }
        self.assertEqual(organic.build_findings(report, organic.DEFAULT_THRESHOLDS), [])

    def test_markdown_lists_unavailable_section(self):
        report = {
            "report_week": "2026-W44",
            "windows": {"current": ["2026-09-01", "2026-09-28"], "previous": ["2026-08-04", "2026-08-31"]},
            "headline": {},
            "findings": [],
            "gsc": organic.unavailable_section("credentials missing"),
            "index": {"status": "ok", "urls": []},
            "http": {"status": "ok", "checks": []},
            "plausible": organic.unavailable_section("PLAUSIBLE_API_KEY is not set"),
        }
        markdown = organic.render_markdown(report)
        self.assertIn("## Unavailable sections", markdown)
        self.assertIn("gsc: credentials missing", markdown)
        self.assertIn("plausible: PLAUSIBLE_API_KEY is not set", markdown)

    def test_credentials_never_appear_in_output(self):
        secret = "private-key: super-secret-material"
        report = organic.build_report(
            today=dt.date(2026, 10, 23),
            thresholds=organic.DEFAULT_THRESHOLDS,
            base_url="https://videocompression.app",
            gsc_site="sc-domain:videocompression.app",
            plausible_site="videocompression.app",
            content_dir=Path("/nonexistent"),
            gsc_client_factory=lambda: (_ for _ in ()).throw(
                organic.OrganicReportError(secret)
            ),
            plausible_client_factory=lambda: None,
            http_text_fetcher=lambda _url: SAMPLE_SITEMAP_INDEX,
            http_status_fetcher=lambda _url: 200,
        )
        serialized = json.dumps(report)
        markdown = organic.render_markdown(report)
        self.assertNotIn(secret, serialized)
        self.assertNotIn(secret, markdown)
        self.assertEqual(report["gsc"]["reason"], "request failed")
        with mock.patch.dict("os.environ", {"PLAUSIBLE_API_KEY": "token-abc123"}, clear=False):
            report2 = organic.build_report(
                today=dt.date(2026, 10, 23),
                thresholds=organic.DEFAULT_THRESHOLDS,
                base_url="https://videocompression.app",
                gsc_site="sc-domain:videocompression.app",
                plausible_site="videocompression.app",
                content_dir=Path("/nonexistent"),
                gsc_client_factory=lambda: None,
                plausible_client_factory=lambda: (_ for _ in ()).throw(
                    organic.OrganicReportError("token-abc123 leaked")
                ),
                http_text_fetcher=lambda url: SAMPLE_SITEMAP_0 if "sitemap-0" in url else SAMPLE_SITEMAP_INDEX,
                http_status_fetcher=lambda _url: 200,
            )
        self.assertNotIn("token-abc123", json.dumps(report2))

    def test_write_report_files(self):
        report = {
            "report_week": "2026-W44",
            "schema_version": 1,
            "generated_at": "2026-10-23T00:00:00Z",
            "windows": {"current": ["a", "b"], "previous": ["c", "d"]},
            "findings": [],
            "headline": {},
        }
        markdown = "# Organic report 2026-W44\n"
        with tempfile.TemporaryDirectory() as directory:
            out_dir = Path(directory)
            organic.write_report_files(out_dir, report, markdown)
            self.assertTrue((out_dir / "2026-W44.json").exists())
            self.assertTrue((out_dir / "latest.md").exists())
            self.assertEqual((out_dir / "latest.json").read_text(), (out_dir / "2026-W44.json").read_text())


class FakeIndexingClient:
    def __init__(self, fail_with=None):
        self.requested = []
        self.fail_with = fail_with

    def request_indexing(self, url):
        if self.fail_with:
            raise organic.OrganicReportError(self.fail_with)
        self.requested.append(url)
        return {}


class IndexingSectionTests(unittest.TestCase):
    SETTINGS = {"after_days": 1, "cooldown_days": 7, "max_attempts": 3, "max_per_run": 10}

    def _index(self):
        return {
            "status": "ok",
            "urls": [
                {"url": "https://videocompression.app/blog/a/", "verdict": "NEUTRAL", "coverage_state": "URL is unknown to Google", "age_days": 28},
                {"url": "https://videocompression.app/blog/b/", "verdict": "PASS", "coverage_state": "Submitted and indexed", "age_days": 40},
                {"url": "https://videocompression.app/blog/c/", "verdict": "NEUTRAL", "coverage_state": "URL is unknown to Google", "age_days": 0},
            ],
        }

    def _run(self, client, log, today=dt.date(2026, 11, 2)):
        return organic.build_indexing_section(
            client, index_section=self._index(), previous_log=log, today=today, settings=self.SETTINGS
        )

    def test_requests_only_old_enough_unindexed_urls(self):
        client = FakeIndexingClient()
        section = self._run(client, {})
        self.assertEqual(client.requested, ["https://videocompression.app/blog/a/"])
        self.assertEqual(section["requested"], [{"url": "https://videocompression.app/blog/a/", "attempt": 1}])
        self.assertEqual(section["log"]["https://videocompression.app/blog/a/"]["requests"], ["2026-11-02"])

    def test_undated_unindexed_page_is_requested(self):
        url = "https://www.stock-analyzer.app/glossary/roic/"
        index = {"status": "ok", "urls": [{"url": url, "verdict": "NEUTRAL", "coverage_state": "Discovered - currently not indexed", "age_days": None}]}
        client = FakeIndexingClient()
        section = organic.build_indexing_section(
            client, index_section=index, previous_log={}, today=dt.date(2026, 11, 18), settings=self.SETTINGS
        )
        self.assertEqual(client.requested, [url])
        self.assertEqual(section["log"][url]["requests"], ["2026-11-18"])

    def test_cooldown_and_give_up(self):
        url = "https://videocompression.app/blog/a/"
        client = FakeIndexingClient()
        waiting = self._run(client, {url: {"requests": ["2026-10-30"]}})
        self.assertEqual(client.requested, [])
        self.assertEqual(waiting["waiting"][0]["url"], url)
        gave_up = self._run(client, {url: {"requests": ["2026-10-01", "2026-10-10", "2026-10-20"]}})
        self.assertEqual(client.requested, [])
        self.assertEqual(gave_up["gave_up"][0]["attempts"], 3)

    def test_indexed_url_leaves_the_log_and_is_reported(self):
        client = FakeIndexingClient()
        section = self._run(client, {"https://videocompression.app/blog/b/": {"requests": ["2026-10-20"]}})
        self.assertEqual(section["indexed_since_request"], ["https://videocompression.app/blog/b/"])
        self.assertNotIn("https://videocompression.app/blog/b/", section["log"])

    def test_setup_error_makes_section_unavailable_and_keeps_log(self):
        url = "https://videocompression.app/blog/old/"
        client = FakeIndexingClient(fail_with="GSC request failed with HTTP 403: PERMISSION_DENIED")
        section = self._run(client, {url: {"requests": ["2026-10-01"]}})
        self.assertEqual(section["status"], "unavailable")
        self.assertIn("HTTP 403", section["reason"])
        self.assertEqual(section["log"][url]["requests"], ["2026-10-01"])

    def test_summarize_indexing(self):
        client = FakeIndexingClient()
        summary = organic.summarize_indexing(self._run(client, {}))
        self.assertEqual(summary["requested"], ["https://videocompression.app/blog/a/"])
        self.assertEqual(organic.summarize_indexing({"status": "unavailable", "reason": "x"})["reason"], "x")

    def test_plausible_rows_tolerate_null_metrics(self):
        rows = organic.plausible_rows_to_metrics(
            [{"dimensions": ["Signup"], "metrics": [3, None, None]}], dimension_name="goal"
        )
        self.assertEqual(rows, [{"goal": "Signup", "visitors": 3, "events": 0, "conversion_rate": 0.0}])


if __name__ == "__main__":
    unittest.main()
