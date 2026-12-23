import datetime as dt
import os
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock



# These tests describe the default layout (`organic/`), whatever the workflow sets for a site in a monorepo.
os.environ["ORGANIC_DIR"] = "organic"
os.environ["ORGANIC_BRANCH_PREFIX"] = "organic"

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

    def test_collect_published_urls_from_a_single_sitemap(self):
        fetched: list[str] = []

        def fetch_text(url: str) -> str:
            fetched.append(url)
            return SAMPLE_SITEMAP_0

        urls, lastmods = organic.collect_published_urls(fetch_text, "https://rocketq.app", "/sitemap.xml")
        self.assertEqual(urls, ["https://videocompression.app/blog/example/"])
        self.assertIn("https://videocompression.app/blog/example/", lastmods)
        self.assertEqual(fetched, ["https://rocketq.app/sitemap.xml"])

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

    def _write_articles(self, directory, articles):
        for slug, front_matter in articles.items():
            (Path(directory) / f"{slug}.md").write_text(f"---\n{front_matter}\n---\nBody\n", encoding="utf-8")

    def test_drafts_section_flags_overdue_and_close_drafts(self):
        now = dt.datetime(2026, 12, 14, 5, 30, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as directory:
            self._write_articles(
                directory,
                {
                    "live": "published: true\nscheduledFor: 2026-11-16T08:15:00Z\npublishedAt: '2026-11-20T08:00:00.000Z'",
                    "overdue": "published: false\nscheduledFor: 2026-11-23T08:15:00Z",
                    "next": "published: false\nscheduledFor: 2026-11-30T08:15:00Z",
                    "close": "published: false\nscheduledFor: 2026-12-01T08:15:00Z",
                    "future": "published: false\nscheduledFor: 2026-12-21T08:15:00Z",
                },
            )
            section = organic.build_drafts_section(Path(directory), now, organic.DEFAULT_THRESHOLDS)
        self.assertEqual(section["status"], "ok")
        self.assertEqual(section["draft_count"], 4)
        self.assertEqual([item["slug"] for item in section["overdue"]], ["overdue", "next", "close"])
        self.assertEqual(
            section["gap_violations"], [{"slug": "close", "previous": "next", "gap_days": 1.0}]
        )
        findings = organic.build_findings({"drafts": section}, organic.DEFAULT_THRESHOLDS)
        self.assertEqual(
            sorted(f["id"] for f in findings), ["draft_cadence", "overdue_draft", "overdue_draft", "overdue_draft"]
        )
        self.assertTrue(all(f["severity"] == "problem" for f in findings))

    def test_drafts_section_quiet_for_healthy_queue(self):
        now = dt.datetime(2026, 12, 14, 5, 30, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as directory:
            self._write_articles(
                directory,
                {
                    "live": "published: true\nscheduledFor: 2026-12-07T08:15:00Z\npublishedAt: 2026-12-07T08:30:00Z",
                    "monday": "published: false\nscheduledFor: 2026-12-14T08:15:00Z",
                    "thursday": "published: false\nscheduledFor: 2026-12-17T12:00:00Z",
                    "no-front-matter-flag": "title: Not an article",
                },
            )
            section = organic.build_drafts_section(Path(directory), now, organic.DEFAULT_THRESHOLDS)
        self.assertEqual(section["draft_count"], 2)
        self.assertEqual(section["overdue"], [])
        self.assertEqual(section["gap_violations"], [])
        self.assertEqual(organic.build_findings({"drafts": section}, organic.DEFAULT_THRESHOLDS), [])

    def test_mdx_articles_with_draft_flag_and_date(self):
        now = dt.datetime(2026, 12, 14, 5, 30, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as directory:
            for name, front_matter in {
                "live.mdx": "title: Live\ndate: 2026-12-01\ndraft: false",
                "undated-flag.mdx": "title: Live too\ndate: 2026-12-10",
                "sample.mdx": "title: Sample\ndate: 2026-11-01\ndraft: true",
                "scheduled.mdx": "title: Later\ndate: 2026-12-20\ndraft: false",
                "plain.md": "title: Markdown\ndate: 2026-12-12",
                "ignored.txt": "title: no\ndate: 2026-12-12",
            }.items():
                (Path(directory) / name).write_text(f"---\n{front_matter}\n---\nBody\n", encoding="utf-8")
            section = organic.build_drafts_section(Path(directory), now, organic.DEFAULT_THRESHOLDS)
            published = organic.load_blog_published_map(Path(directory))
        # A draft and a future dated article are counted, but they are the owner's decision or publish by themselves.
        self.assertEqual(section["draft_count"], 2)
        self.assertEqual(section["overdue"], [])
        self.assertEqual(section["gap_violations"], [])
        self.assertEqual(organic.build_findings({"drafts": section}, organic.DEFAULT_THRESHOLDS), [])
        self.assertEqual(sorted(published), ["live", "plain", "scheduled", "undated-flag"])
        self.assertNotIn("sample", published)

    def test_drafts_section_unavailable_without_content_dir(self):
        section = organic.build_drafts_section(
            Path("/nonexistent-content"), dt.datetime.now(dt.timezone.utc), organic.DEFAULT_THRESHOLDS
        )
        self.assertNotEqual(section["status"], "ok")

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


class BurstFilterTests(unittest.TestCase):
    CFG = organic.DEFAULT_THRESHOLDS["burst"]
    PAGE = "https://example.com/post/"

    def _page(self, impressions, position, ctr=0.003):
        return {"page": self.PAGE, "impressions": impressions, "clicks": round(impressions * ctr),
                "ctr": ctr, "position": position, "prev_impressions": impressions}

    def _desktop(self, impressions, position, clicks):
        return [{"keys": [self.PAGE], "impressions": impressions, "clicks": clicks, "position": position}]

    def test_flags_page_with_far_ranked_non_desktop_impressions(self):
        # 1000 desktop at pos 6 + 4000 other at pos 36 -> blended pos 30, CTR 0.4%
        pages = [self._page(5000, 30.0, 0.004)]
        flagged = organic.mark_burst_pages(pages, self._desktop(1000, 6.0, 20), self.CFG)
        self.assertEqual(flagged, 1)
        self.assertTrue(pages[0]["burst_suspected"])
        self.assertEqual(organic.clean_metrics(pages[0]), (1000, 6.0, 0.02))

    def test_keeps_genuinely_mobile_heavy_page(self):
        # mobile ranks about as well as desktop: no burst
        pages = [self._page(5000, 7.0, 0.01)]
        flagged = organic.mark_burst_pages(pages, self._desktop(1500, 6.5, 30), self.CFG)
        self.assertEqual(flagged, 0)
        self.assertFalse(pages[0]["burst_suspected"])
        self.assertEqual(organic.clean_metrics(pages[0])[0], 5000)

    def test_page_without_desktop_data_is_never_flagged(self):
        pages = [self._page(5000, 30.0)]
        self.assertEqual(organic.mark_burst_pages(pages, [], self.CFG), 0)

    def test_ctr_opportunity_uses_desktop_numbers_for_burst_pages(self):
        # blended: pos 30 (not an opportunity); desktop: pos 6, CTR 0.5% (a real opportunity)
        pages = [self._page(5000, 30.0, 0.004)]
        organic.mark_burst_pages(pages, self._desktop(1000, 6.0, 5), self.CFG)
        report = {"gsc": {"status": "ok", "pages": pages, "queries": [], "summary": {"current": {}, "previous": {}}}}
        findings = organic.build_findings(report, organic.DEFAULT_THRESHOLDS)
        ids = [f["id"] for f in findings]
        self.assertEqual(ids.count("ctr_opportunity"), 1)
        self.assertIn("Desktop numbers", findings[ids.index("ctr_opportunity")]["detail"])

    def test_blended_good_ctr_burst_page_is_not_an_opportunity(self):
        # blended says pos 9, CTR 0.5% -> would be flagged; desktop is pos 3 -> not an opportunity
        pages = [self._page(4000, 9.0, 0.005)]
        pages[0]["burst_suspected"] = True
        pages[0].update(desktop_impressions=600, desktop_position=3.0, desktop_ctr=0.05)
        report = {"gsc": {"status": "ok", "pages": pages, "queries": [], "summary": {"current": {}, "previous": {}}}}
        ids = [f["id"] for f in organic.build_findings(report, organic.DEFAULT_THRESHOLDS)]
        self.assertNotIn("ctr_opportunity", ids)

    def test_burst_page_impression_drop_is_ignored(self):
        pages = [self._page(500, 30.0)]
        pages[0]["prev_impressions"] = 5000
        pages[0]["burst_suspected"] = True
        report = {"gsc": {"status": "ok", "pages": pages, "queries": [], "summary": {"current": {}, "previous": {}}}}
        ids = [f["id"] for f in organic.build_findings(report, organic.DEFAULT_THRESHOLDS)]
        self.assertNotIn("traffic_drop", ids)

    def test_queries_on_burst_pages_keep_only_desktop_rows(self):
        queries = [
            {"query": "real", "page": self.PAGE, "impressions": 900, "clicks": 0, "ctr": 0.0, "position": 34.0},
            {"query": "spam", "page": self.PAGE, "impressions": 900, "clicks": 0, "ctr": 0.0, "position": 38.0},
            {"query": "other", "page": "https://example.com/b/", "impressions": 50, "clicks": 1, "ctr": 0.02, "position": 9.0},
        ]
        desktop = [{"keys": ["real", self.PAGE], "impressions": 100, "clicks": 4, "ctr": 0.04, "position": 7.0}]
        out = organic.filter_burst_queries(queries, desktop, {self.PAGE})
        self.assertEqual([q["query"] for q in out], ["real", "other"])
        self.assertEqual(out[0]["position"], 7.0)

    def test_gsc_section_survives_failing_device_split(self):
        class Client:
            def search_analytics(self, site, start, end, dimensions=None, row_limit=1000, filters=None):
                if filters:
                    raise organic.OrganicReportError("boom")
                if dimensions == ["page"]:
                    return [{"keys": [OrganicBurst.PAGE], "impressions": 10, "clicks": 1, "ctr": 0.1, "position": 3.0}]
                return []

        OrganicBurst = BurstFilterTests
        windows = organic.compute_windows(dt.date(2026, 12, 14))
        section = organic.build_gsc_section(Client(), site="sc", windows=windows)
        self.assertEqual(section["status"], "ok")
        self.assertTrue(section["burst"]["status"].startswith("unavailable"))
        # A client without the generativeAi scope must not break the section either.
        self.assertIsNone(section["generative_ai"])


class BurstDayTests(unittest.TestCase):
    CFG = organic.DEFAULT_THRESHOLDS["burst"]

    @staticmethod
    def _rows(spec):
        """spec: {date: (desktop_impressions, desktop_clicks, desktop_pos, other_impressions, other_clicks, other_pos)}"""
        rows = []
        for day, (d_imp, d_clk, d_pos, o_imp, o_clk, o_pos) in spec.items():
            rows.append({"keys": [day, "DESKTOP"], "impressions": d_imp, "clicks": d_clk, "position": d_pos})
            rows.append({"keys": [day, "MOBILE"], "impressions": o_imp, "clicks": o_clk, "position": o_pos})
        return rows

    def _series(self, burst_days=()):
        start = dt.date(2026, 11, 2)
        spec = {}
        for offset in range(40):
            day = (start + dt.timedelta(days=offset)).isoformat()
            spec[day] = (8000, 200, 8.0, 1500, 20, 9.0)
            if day in burst_days:
                spec[day] = (8000, 200, 8.0, 15000, 20, 36.0)
        return spec

    def test_flags_only_the_scraper_days(self):
        days = organic.split_daily_device_rows(self._rows(self._series({"2026-11-20", "2026-11-21"})))
        self.assertEqual(organic.detect_burst_days(days, self.CFG), ["2026-11-20", "2026-11-21"])

    def test_more_mobile_impressions_that_rank_well_are_not_a_burst(self):
        spec = self._series()
        spec["2026-11-20"] = (8000, 200, 8.0, 5000, 90, 8.5)  # real mobile demand: ranks like desktop
        days = organic.split_daily_device_rows(self._rows(spec))
        self.assertEqual(organic.detect_burst_days(days, self.CFG), [])

    def test_disabled_flags_nothing(self):
        days = organic.split_daily_device_rows(self._rows(self._series({"2026-11-20"})))
        self.assertEqual(organic.detect_burst_days(days, {**self.CFG, "enabled": False}), [])

    def test_device_section_leaves_burst_days_out_of_the_clean_numbers(self):
        days = organic.split_daily_device_rows(self._rows(self._series({"2026-12-01", "2026-12-02"})))
        windows = {"current": ["2026-11-20", "2026-12-10"], "previous": ["2026-11-02", "2026-11-19"]}
        section = organic.build_device_section(days, windows, self.CFG)
        current = section["current"]
        self.assertEqual(section["burst_days"], ["2026-12-01", "2026-12-02"])
        self.assertEqual(current["burst_days"], ["2026-12-01", "2026-12-02"])
        self.assertEqual(current["days"], 21)
        # 19 clean days of 9500 impressions each, no matter what the burst days did
        self.assertEqual(current["clean"]["impressions"], 19 * 9500)
        self.assertEqual(current["clean"]["position"], round((8.0 * 8000 + 9.0 * 1500) / 9500, 4))
        self.assertGreater(current["other"]["impressions"], 2 * 15000)
        self.assertEqual(current["desktop"]["impressions"], 21 * 8000)
        self.assertEqual(section["previous"]["burst_days"], [])

    def test_per_day_average_is_weighted_by_weekday_mix(self):
        # 2026-11-02 is a Monday. Weekend days carry half the impressions; dropping them must not lift the average.
        spec = {}
        for offset in range(14):
            day = dt.date(2026, 11, 2) + dt.timedelta(days=offset)
            impressions = 500 if day.weekday() >= 5 else 1000
            spec[day.isoformat()] = (impressions, 10, 8.0, 0, 0, 0.0)
        days = organic.split_daily_device_rows(self._rows(spec))
        full = organic._weekday_balanced_per_day(sorted(days), days)
        only_weekdays_missing_weekend = organic._weekday_balanced_per_day(
            [day for day in sorted(days) if dt.date.fromisoformat(day).weekday() != 6], days
        )
        self.assertEqual(full[0], round((5 * 1000 + 2 * 500) / 7, 1))
        # One weekend day left out still averages like a normal week
        self.assertEqual(only_weekdays_missing_weekend[0], full[0])

    def test_headline_and_markdown_carry_desktop_and_clean_rows(self):
        days = organic.split_daily_device_rows(self._rows(self._series({"2026-12-01"})))
        windows = {"current": ["2026-11-20", "2026-12-10"], "previous": ["2026-11-02", "2026-11-19"]}
        report = {
            "report_week": "2026-W51",
            "windows": windows,
            "gsc": {
                "status": "ok",
                "summary": {"current": {"impressions": 1, "clicks": 1, "position": 2.0}, "previous": {"impressions": 1, "clicks": 1, "position": 2.0}},
                "devices": organic.build_device_section(days, windows, self.CFG),
                "pages": [],
                "queries": [],
            },
        }
        headline = organic.build_headline(report)
        self.assertEqual(headline["burst_days"], 1)
        self.assertEqual(headline["burst_days_prev"], 0)
        self.assertEqual(headline["desktop_impressions"], 21 * 8000)
        self.assertEqual(headline["clean_impressions_per_day"], 9500.0)
        report["headline"] = headline
        markdown = organic.render_markdown(report)
        self.assertIn("Impressions per day, burst days excluded", markdown)
        self.assertIn("Burst days (a scraper-like jump", markdown)
        self.assertIn("2026-12-01", markdown)

    def test_gsc_section_adds_devices_and_survives_a_failing_device_query(self):
        class Client:
            def __init__(self, fail):
                self.fail = fail

            def search_analytics(self, site, start, end, dimensions=None, row_limit=1000, filters=None, scope=None):
                if dimensions == ["date", "device"]:
                    if self.fail:
                        raise organic.OrganicReportError("boom")
                    return BurstDayTests._rows({"2026-12-10": (100, 5, 8.0, 50, 1, 9.0)})
                return []

        windows = organic.compute_windows(dt.date(2026, 12, 14))
        ok = organic.build_gsc_section(Client(False), site="sc", windows=windows)
        self.assertEqual(ok["devices"]["status"], "ok")
        self.assertEqual(ok["devices"]["current"]["desktop"]["impressions"], 100)
        failed = organic.build_gsc_section(Client(True), site="sc", windows=windows)
        self.assertEqual(failed["status"], "ok")
        self.assertTrue(failed["devices"]["status"].startswith("unavailable"))


class SeoExperimentReadoutTests(unittest.TestCase):
    EXPERIMENTS = (
        "| Date | Page | Lane | Change | Hypothesis | Baseline (28 days) | Check on | Outcome |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| 2026-11-10 | `/swift/post/` | seo | retitle | ctr | 100 imp | 2026-12-08 | pending |\n"
        "| 2026-11-10 | `/swift/conv/` | conversion | cta | rate | store: 3% | 2026-12-08 | pending |\n"
        "| 2026-11-10 | `/swift/old/` | seo | retitle | ctr | 100 imp | 2026-12-08 | kept |\n"
    )

    def _client(self, burst_day):
        spec_site, spec_page = {}, {}
        start = dt.date(2026, 10, 1)
        for offset in range(80):
            day = (start + dt.timedelta(days=offset)).isoformat()
            spec_site[day] = (8000, 200, 8.0, 1500, 20, 9.0)
            after = day > "2026-11-10"
            spec_page[day] = (400, 12 if after else 8, 7.0, 100, 1, 9.0)
        spec_site[burst_day] = (8000, 200, 8.0, 40000, 20, 36.0)
        spec_page[burst_day] = (400, 12, 7.0, 4000, 0, 38.0)
        rows = BurstDayTests._rows

        class Client:
            calls = []

            def search_analytics(self, site, start, end, dimensions=None, row_limit=1000, filters=None, scope=None):
                self.calls.append(filters)
                spec = spec_page if filters else spec_site
                chosen = {day: values for day, values in spec.items() if start <= day <= end}
                return rows(chosen)

        return Client()

    def test_reads_pending_seo_rows_without_burst_days(self):
        client = self._client("2026-11-20")
        results = organic.build_seo_experiments(
            client,
            site="sc",
            base_url="https://example.com",
            experiments_markdown=self.EXPERIMENTS,
            today=dt.date(2026, 12, 14),
            merge_lookup=lambda _day: dt.date(2026, 11, 10),
            burst_cfg=organic.DEFAULT_THRESHOLDS["burst"],
        )
        self.assertEqual([item["path"] for item in results], ["/swift/post/"])
        item = results[0]
        self.assertEqual(item["status"], "final")
        self.assertEqual(item["page_numbers"]["after"]["burst_days_excluded"], ["2026-11-20"])
        # The burst day's 4,000 far-down mobile impressions are not in the clean numbers
        self.assertEqual(item["page_numbers"]["after"]["clean"]["impressions"], 27 * 500)
        self.assertEqual(item["page_numbers"]["after"]["desktop"]["impressions"], 28 * 400)
        self.assertEqual(client.calls[-1][0]["expression"], "https://example.com/swift/post/")
        # Page clicks per 500 impressions rose from 9 to 13 (+44%), the site did not move
        self.assertAlmostEqual(item["clean_ctr_change_vs_site"], 13 / 9 - 1, places=3)

    def test_not_merged_and_too_early_are_not_compared(self):
        client = self._client("2026-11-20")
        unmerged = organic.build_seo_experiments(
            client, site="sc", base_url="https://example.com", experiments_markdown=self.EXPERIMENTS,
            today=dt.date(2026, 12, 14), merge_lookup=lambda _day: None, burst_cfg=organic.DEFAULT_THRESHOLDS["burst"],
        )
        self.assertEqual(unmerged[0]["status"], "not_merged")
        early = organic.build_seo_experiments(
            client, site="sc", base_url="https://example.com", experiments_markdown=self.EXPERIMENTS,
            today=dt.date(2026, 12, 14), merge_lookup=lambda _day: dt.date(2026, 12, 11), burst_cfg=organic.DEFAULT_THRESHOLDS["burst"],
        )
        self.assertEqual(early[0]["status"], "too_early")
        self.assertNotIn("page_numbers", early[0])


class BotDayTests(unittest.TestCase):
    CFG = organic.DEFAULT_THRESHOLDS["bot_days"]

    @staticmethod
    def _rows(overrides=None):
        rows = []
        for offset in range(40):
            day = (dt.date(2026, 11, 20) + dt.timedelta(days=offset)).isoformat()
            rows.append((day, 1000.0, 100.0))
        overrides = overrides or {}
        return [(day, *overrides.get(day, (visitors, duration))) for day, visitors, duration in rows]

    def test_flags_a_spike_whose_visit_duration_collapses(self):
        rows = self._rows({"2026-12-12": (3200.0, 15.0)})
        self.assertEqual(organic.detect_bot_days(rows, self.CFG), ["2026-12-12"])

    def test_a_real_traffic_spike_keeps_its_visit_duration(self):
        rows = self._rows({"2026-12-12": (3200.0, 95.0)})  # viral post: lots of readers
        self.assertEqual(organic.detect_bot_days(rows, self.CFG), [])

    def test_a_small_bump_is_not_a_bot_day(self):
        rows = self._rows({"2026-12-12": (1400.0, 20.0)})
        self.assertEqual(organic.detect_bot_days(rows, self.CFG), [])

    def test_small_sites_never_trip_the_extra_visitors_floor(self):
        rows = [(day, 20.0, 100.0) for day, _v, _d in self._rows()]
        rows[10] = (rows[10][0], 90.0, 5.0)
        self.assertEqual(organic.detect_bot_days(rows, self.CFG), [])

    def test_disabled_flags_nothing(self):
        rows = self._rows({"2026-12-12": (3200.0, 15.0)})
        self.assertEqual(organic.detect_bot_days(rows, {**self.CFG, "enabled": False}), [])

    def test_split_date_range_skips_the_excluded_days(self):
        self.assertEqual(
            organic.split_date_range(["2026-11-14", "2026-12-11"], {"2026-11-26", "2026-11-27", "2026-12-11", "2027-01-01"}),
            [("2026-11-14", "2026-11-25"), ("2026-11-28", "2026-12-10")],
        )
        self.assertIsNone(organic.split_date_range(["2026-11-14", "2026-12-11"], {"2026-12-12"}))
        self.assertIsNone(organic.split_date_range("30d", {"2026-12-12"}))
        self.assertEqual(organic.split_date_range(["2026-12-12", "2026-12-12"], {"2026-12-12"}), [])

    def test_client_sums_the_segments_around_a_bot_day_and_leaves_other_queries_alone(self):
        calls = []

        class Client(organic.PlausibleClient):
            def _request(self, body):
                calls.append(body)
                first, last = body["date_range"]
                days = (dt.date.fromisoformat(last) - dt.date.fromisoformat(first)).days + 1
                # homepage and one article, 10 and 5 visitors per day
                return {"results": [{"dimensions": ["/"], "metrics": [10 * days]}, {"dimensions": ["/a/"], "metrics": [5 * days]}]}

        client = Client("key")
        client.exclude_days = {"2026-12-12"}
        body = {"site_id": "x", "metrics": ["visitors"], "dimensions": ["event:page"], "date_range": ["2026-12-10", "2026-12-14"]}
        merged = client.query(body)
        self.assertEqual([call["date_range"] for call in calls], [["2026-12-10", "2026-12-11"], ["2026-12-13", "2026-12-14"]])
        self.assertEqual(merged["results"], [{"dimensions": ["/"], "metrics": [40]}, {"dimensions": ["/a/"], "metrics": [20]}])
        calls.clear()
        client.query({**body, "metrics": ["bounce_rate"]})  # not additive: untouched
        client.query({**body, "date_range": ["2026-11-01", "2026-11-05"]})  # no excluded day inside
        self.assertEqual(len(calls), 2)

    def test_fetch_bot_days_reads_the_daily_series_and_keeps_days_inside_the_windows(self):
        class Plausible:
            exclude_days = set()
            seen = []

            def query(self, body):
                if body.get("dimensions") == ["time:day"]:
                    return {
                        "results": [
                            {"dimensions": [day], "metrics": [visitors, duration]}
                            for day, visitors, duration in BotDayTests._rows({"2026-12-05": (3200.0, 15.0)})
                        ]
                    }
                Plausible.seen.append((sorted(self.exclude_days), body.get("date_range")))
                return {"results": []}

        client = Plausible()
        windows = {"current": ["2026-11-24", "2026-12-21"], "previous": ["2026-10-27", "2026-11-23"]}
        found = organic.fetch_bot_days(client, "x", windows, self.CFG)
        self.assertEqual(found, ["2026-12-05"])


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


CURRENT = ["2026-09-24", "2026-10-21"]
PREVIOUS = ["2026-08-27", "2026-09-23"]
GOAL = "App Store Click"
# page -> (visitors, goal visitors) per window
PAGES_NOW = {"/": (1000, 140), "/pricing": (400, 20), "/blog/a": (300, 45), "/tiny": (20, 0)}
PAGES_BEFORE = {"/": (900, 126), "/pricing": (380, 50), "/blog/a": (300, 45)}


class FakeConversionClient:
    """Answers the Plausible queries of the conversion section from fixed tables."""

    def __init__(self, fail_dimension: str | None = None):
        self.queries: list[dict] = []
        self.fail_dimension = fail_dimension

    def query(self, body):
        self.queries.append(body)
        dimensions = body.get("dimensions") or []
        if dimensions and dimensions[0] == self.fail_dimension:
            raise organic.OrganicReportError("boom")
        if dimensions == ["event:page"]:
            table = PAGES_NOW if body["date_range"] == CURRENT else PAGES_BEFORE
            index = 1 if body.get("filters") else 0
            return {"results": [{"dimensions": [page], "metrics": [vals[index]]} for page, vals in table.items()]}
        if dimensions == ["event:props:placement"]:
            return {"results": [{"dimensions": ["hero"], "metrics": [30, 35]}, {"dimensions": ["footer"], "metrics": [5, 5]}]}
        return {"results": []}


class ConversionReportTests(unittest.TestCase):
    GOALS = [{"goal": GOAL, "visitors": 200, "events": 230}, {"goal": "Signup", "visitors": 10, "events": 10}]
    GOALS_PREVIOUS = [{"goal": GOAL, "visitors": 150, "events": 160}]

    def section(self, client=None, **overrides):
        args = dict(
            site_id="demo.example", current=CURRENT, previous=PREVIOUS, goals=self.GOALS,
            goals_previous=self.GOALS_PREVIOUS, visitors_current=1720, visitors_previous=1580,
            primary_terms=("app store",), secondary=[{"label": "Signups", "goal_terms": ["signup"]}],
            breakdown_props=["placement"], primary_label="App Store taps", min_page_visitors=100,
        )
        args.update(overrides)
        return organic.build_conversion_section(client or FakeConversionClient(), **args)

    def test_required_sample_per_arm(self):
        sample = organic.required_sample_per_arm(0.14)
        self.assertTrue(4000 <= sample <= 11000, sample)
        self.assertGreater(organic.required_sample_per_arm(0.07), sample)
        self.assertLess(organic.required_sample_per_arm(0.14, relative_lift=0.3), sample)
        self.assertGreater(organic.required_sample_per_arm(0.14, power=0.9), sample)
        self.assertIsNone(organic.required_sample_per_arm(0.0))
        self.assertIsNone(organic.required_sample_per_arm(1.0))

    def test_site_rates_pages_and_breakdowns(self):
        client = FakeConversionClient()
        section = self.section(client)
        self.assertEqual(section["primary"]["label"], "App Store taps")
        self.assertEqual(section["primary"]["rate"], round(200 / 1720, 4))
        self.assertEqual(section["primary"]["rate_previous"], round(150 / 1580, 4))
        self.assertEqual(section["secondary"][0]["goal_visitors"], 10)
        self.assertEqual(section["goal_names"], [GOAL])
        pages = {row["page"]: row for row in section["pages"]}
        self.assertNotIn("/tiny", pages)
        self.assertEqual(pages["/"]["rate"], 0.14)
        self.assertEqual(pages["/pricing"]["rate"], 0.05)
        self.assertEqual(pages["/pricing"]["rate_previous"], round(50 / 380, 4))
        self.assertEqual([row["page"] for row in section["pages"]], ["/", "/pricing", "/blog/a"])
        self.assertEqual(section["breakdowns"], [{"prop": "placement", "rows": [
            {"value": "hero", "visitors": 30, "events": 35}, {"value": "footer", "visitors": 5, "events": 5}]}])
        filtered = [q for q in client.queries if q.get("filters")]
        self.assertTrue(filtered)
        self.assertTrue(all(q["filters"] == [["is", "event:goal", [GOAL]]] for q in filtered))
        feasibility = section["test_feasibility"]
        self.assertEqual(feasibility["weekly_visitors"], 430)
        self.assertGreater(feasibility["weeks_for_one_test"], 10)

    def test_no_matching_goal_skips_page_and_breakdown_queries(self):
        client = FakeConversionClient()
        section = self.section(client, goals=[{"goal": "Signup", "visitors": 1}], goals_previous=[])
        self.assertEqual((section["pages"], section["breakdowns"]), ([], []))
        self.assertEqual(client.queries, [])
        self.assertEqual(section["primary"]["goal_visitors"], 0)

    def test_failing_subqueries_degrade_to_empty_lists(self):
        section = self.section(FakeConversionClient(fail_dimension="event:page"))
        self.assertEqual(section["pages"], [])
        self.assertEqual(len(section["breakdowns"]), 1)
        section = self.section(FakeConversionClient(fail_dimension="event:props:placement"))
        self.assertEqual(section["breakdowns"], [{"prop": "placement", "rows": []}])
        self.assertTrue(section["pages"])

    def test_findings_gap_and_drop(self):
        section = self.section()
        data = {"plausible": {"status": "ok", "ai_sources": [], "conversion": section}}
        findings = organic.build_findings(data, organic.DEFAULT_THRESHOLDS)
        gaps = [item for item in findings if item["id"] == "conversion_gap"]
        drops = [item for item in findings if item["id"] == "conversion_drop"]
        # Site rate 11.6%: /pricing (5.0%) is under 60% of it, /blog/a (15%) and / (14%) are not.
        self.assertEqual([item["url"] for item in gaps], ["/pricing"])
        self.assertIn("400 visitors", gaps[0]["detail"])
        self.assertIn("5.0%", gaps[0]["detail"])
        self.assertIn("11.6%", gaps[0]["detail"])
        # /pricing fell from 13.2% to 5.0%, significant; / and /blog/a did not fall.
        self.assertEqual([item["url"] for item in drops], ["/pricing"])
        self.assertEqual(gaps[0]["severity"], "attention")
        self.assertIn("z =", drops[0]["detail"])

    def test_drop_needs_volume_size_and_significance(self):
        base = {"page": "/p", "visitors": 120, "goal_visitors": 8, "rate": 0.0667,
                "visitors_previous": 120, "goal_visitors_previous": 12, "rate_previous": 0.1}
        conversion = {"primary": {"rate": 0.0667}, "pages": [base]}
        thresholds = organic.DEFAULT_THRESHOLDS
        self.assertEqual(organic._conversion_findings(conversion, thresholds), [])  # drop is not significant
        significant = {**base, "visitors": 1000, "goal_visitors": 67, "visitors_previous": 1000, "goal_visitors_previous": 100}
        found = organic._conversion_findings({"primary": {"rate": 0.0667}, "pages": [significant]}, thresholds)
        self.assertEqual([item["id"] for item in found], ["conversion_drop"])
        small = {**significant, "visitors_previous": 50}
        self.assertEqual(organic._conversion_findings({"primary": {"rate": 0.0667}, "pages": [small]}, thresholds), [])
        loose = {"conversion_drop": {"min_previous_visitors": 100, "drop_ratio": 0.5}}
        self.assertEqual(organic._conversion_findings({"primary": {"rate": 0.0667}, "pages": [significant]}, loose), [])
        self.assertTrue(organic._conversion_findings({"primary": {"rate": 0.0667}, "pages": [significant]}, {}))

    def test_build_plausible_section_adds_conversion_only_with_goal_terms(self):
        class Client(FakeConversionClient):
            def query(self, body):
                if body.get("dimensions") == ["event:goal"]:
                    rows = [["App Store Click", 200, 230, 11.6]]
                    return {"results": [{"dimensions": [r[0]], "metrics": r[1:]} for r in rows]}
                if not body.get("dimensions") and body["metrics"] == ["visitors"]:
                    return {"results": [{"metrics": [1720]}]}
                return super().query(body)

        conversion = {"secondary": [], "breakdown_props": [], "lane": {"min_page_visitors": 100}}
        with_terms = organic.build_plausible_section(
            Client(), site_id="d", current=CURRENT, previous=PREVIOUS,
            conversion_terms=("app store",), conversion=conversion,
        )
        self.assertEqual(with_terms["conversion"]["primary"]["goal_visitors"], 200)
        without = organic.build_plausible_section(
            Client(), site_id="d", current=CURRENT, previous=PREVIOUS, conversion=conversion
        )
        self.assertNotIn("conversion", without)
        legacy = organic.build_plausible_section(
            Client(), site_id="d", current=CURRENT, previous=PREVIOUS, conversion_terms=("app store",)
        )
        self.assertNotIn("conversion", legacy)

    def test_markdown_and_headline(self):
        section = self.section()
        data = {
            "report_week": "2026-W43", "windows": {"current": CURRENT, "previous": PREVIOUS},
            "gsc": {"status": "unavailable"}, "index": {"status": "unavailable"},
            "plausible": {"status": "ok", "visitors": {"current": 1720, "previous": 1580}, "ai_sources": [],
                          "sources": [], "goals": self.GOALS, "conversion": section},
            "findings": [],
        }
        headline = organic.build_headline(data, ("app store",), "App Store taps")
        self.assertEqual(headline["conversion_rate"], round(200 / 1720, 4))
        self.assertEqual(headline["conversion_rate_prev"], round(150 / 1580, 4))
        self.assertEqual(headline["conversion_visitors"], 200)
        markdown = organic.render_markdown({**data, "headline": headline})
        self.assertIn("## Conversion", markdown)
        self.assertIn("| App Store taps | 200 | 1720 | 11.6% | 9.5% |", markdown)
        self.assertIn("| /pricing | 400 | 20 | 5.0% | 13.2% |", markdown)
        self.assertIn("(visitors / events)", markdown)
        self.assertIn("| hero | 30 / 35 |", markdown)
        self.assertIn("weekly before/after is mostly noise", markdown)
        plain = organic.build_headline({"plausible": {"status": "unavailable"}, "gsc": {}, "index": {}})
        self.assertIsNone(plain["conversion_rate"])
        self.assertNotIn("## Conversion", organic.render_markdown({**data, "plausible": {**data["plausible"], "conversion": None}, "headline": headline}))


PURCHASED = ["is", "event:page", ["/purchased-ai-fundamentals", "/purchased-ai-fundamentals/"]]
NEWSLETTER = ["is", "event:goal", ["Newsletter Form Conversion"]]
WAITLIST = ["is", "event:goal", ["Waitlist Signup"]]
ROCKETSIM = ["is", "event:goal", ["Go To RocketSim"]]
# filter -> (current, previous) unique goal visitors
KPI_TOTALS = {
    json.dumps(NEWSLETTER): (77, 70),
    json.dumps(ROCKETSIM): (50, 40),
    json.dumps(PURCHASED): (12, 6),
    json.dumps(["or", [WAITLIST, PURCHASED]]): (40, 30),
}
SWIFTLEE_GOALS = [
    {"goal": "Inline Newsletter Form Impression", "visitors": 11789},
    {"goal": "Newsletter Form Conversion", "visitors": 77},
    {"goal": "Inline RocketSim Banner Impression", "visitors": 225},
    {"goal": "Go To RocketSim", "visitors": 50},
    {"goal": "Waitlist Signup", "visitors": 30},
]
SWIFTLEE_GOALS_PREVIOUS = [{"goal": "Newsletter Form Conversion", "visitors": 70}, {"goal": "Go To RocketSim", "visitors": 40}]
SWIFTLEE_KPIS = [
    {"id": "newsletter", "label": "Newsletter signups", "goal_terms": ["Newsletter Form Conversion"], "page_paths": [], "primary": True, "match": "exact"},
    {"id": "rocketsim_banner", "label": "RocketSim banner clicks", "goal_terms": ["go to rocketsim", "Go To RocketSim Sticky"], "page_paths": [], "primary": False, "match": "exact"},
    {"id": "purchase", "label": "AI Fundamentals purchases", "goal_terms": [], "page_paths": ["/purchased-ai-fundamentals"], "primary": False, "match": "exact"},
    {"id": "ai_fundamentals", "label": "Waitlist or purchase", "goal_terms": ["Waitlist Signup"], "page_paths": ["/purchased-ai-fundamentals/"], "primary": False, "match": "exact"},
]


class FakeKpiClient:
    def __init__(self):
        self.queries: list[dict] = []

    def query(self, body):
        self.queries.append(body)
        now = body["date_range"] == CURRENT
        dimensions = body.get("dimensions") or []
        if dimensions in (["event:page"], ["visit:entry_page"]):
            visitors = {"/blog/a/": 2000, "/blog/b/": 900, "/tiny/": 10}
            if not body.get("filters"):
                return {"results": [{"dimensions": [page], "metrics": [count]} for page, count in visitors.items()]}
            goal = {"/blog/a/": 60 if now else 20, "/blog/b/": 2}
            return {"results": [{"dimensions": [page], "metrics": [count]} for page, count in goal.items()]}
        if not dimensions and body.get("filters"):
            current, previous = KPI_TOTALS[json.dumps(body["filters"][-1])]
            return {"results": [{"metrics": [current if now else previous]}]}
        return {"results": []}


class KpiReportTests(unittest.TestCase):
    def section(self, client=None, kpis=SWIFTLEE_KPIS, **overrides):
        args = dict(
            site_id="swiftlee.com", current=CURRENT, previous=PREVIOUS, goals=SWIFTLEE_GOALS,
            goals_previous=SWIFTLEE_GOALS_PREVIOUS, visitors_current=29074, visitors_previous=29207,
            primary_terms=(), secondary=[], breakdown_props=[], primary_label="unused", min_page_visitors=100, kpis=kpis,
        )
        args.update(overrides)
        return organic.build_conversion_section(client or FakeKpiClient(), **args)

    def test_every_kpi_gets_its_own_block_with_exact_goal_and_page_filters(self):
        client = FakeKpiClient()
        section = self.section(client)
        blocks = {block["id"]: block for block in section["kpis"]}
        self.assertEqual(list(blocks), ["newsletter", "rocketsim_banner", "purchase", "ai_fundamentals"])
        newsletter = blocks["newsletter"]
        self.assertEqual((newsletter["goal_visitors"], newsletter["goal_visitors_previous"]), (77, 70))
        self.assertEqual(newsletter["rate"], round(77 / 29074, 4))
        self.assertEqual(newsletter["goal_names"], ["Newsletter Form Conversion"])  # impressions never count
        rocketsim = blocks["rocketsim_banner"]
        self.assertEqual(rocketsim["goal_names"], ["Go To RocketSim"])
        self.assertEqual(rocketsim["missing_goal_terms"], ["Go To RocketSim Sticky"])
        self.assertTrue(any("Go To RocketSim Sticky" in warning for warning in section["warnings"]))
        self.assertEqual((blocks["purchase"]["goal_visitors"], blocks["purchase"]["rate_previous"]), (12, round(6 / 29207, 4)))
        self.assertEqual(blocks["ai_fundamentals"]["goal_visitors"], 40)
        totals = [q["filters"] for q in client.queries if not q.get("dimensions")]
        self.assertIn([NEWSLETTER], totals)
        self.assertIn([PURCHASED], totals)
        self.assertIn([["or", [WAITLIST, PURCHASED]]], totals)
        # Goal events are attributed to the page they fire on, page visits to the entry page.
        self.assertEqual(newsletter["page_dimension"], "event:page")
        self.assertEqual(blocks["purchase"]["page_dimension"], "visit:entry_page")
        pages = {row["page"]: row for row in newsletter["pages"]}
        self.assertEqual(list(pages), ["/blog/a/", "/blog/b/"])
        self.assertEqual((pages["/blog/a/"]["rate"], pages["/blog/a/"]["rate_previous"]), (0.03, 0.01))
        self.assertTrue(newsletter["test_feasibility"]["required_sample_per_arm"])
        # Headline-compatible fields describe the primary KPI.
        self.assertEqual(section["primary"]["id"], "newsletter")
        self.assertEqual(section["primary"]["goal_visitors"], 77)
        self.assertEqual(section["pages"], newsletter["pages"])
        self.assertEqual(section["goal_names"], ["Newsletter Form Conversion"])

    def test_legacy_terms_prefer_exact_names_over_substrings(self):
        section = self.section(kpis=None, primary_terms=("Newsletter Form Conversion", "newsletter"), primary_label="Newsletter signups")
        self.assertEqual(section["primary"]["goal_visitors"], 77)
        self.assertEqual(section["kpis"][0]["id"], "primary")
        self.assertEqual(section["kpis"][0]["missing_goal_terms"], ["newsletter"])
        self.assertEqual(organic.legacy_goal_names(SWIFTLEE_GOALS, ("newsletter",)), [])
        self.assertEqual(organic.legacy_goal_names(SWIFTLEE_GOALS, ("waitlist",)), ["Waitlist Signup"])

    def test_failed_kpi_total_is_none_not_zero(self):
        class Failing(FakeKpiClient):
            def query(self, body):
                if not body.get("dimensions") and body.get("filters") == [PURCHASED]:
                    raise organic.OrganicReportError("boom")
                return super().query(body)

        section = self.section(Failing())
        purchase = next(block for block in section["kpis"] if block["id"] == "purchase")
        self.assertIsNone(purchase["goal_visitors"])
        self.assertIsNone(purchase["rate"])
        self.assertTrue(any("purchase" in warning for warning in section["warnings"]))

    def test_findings_markdown_and_headline_cover_every_kpi(self):
        section = self.section()
        page = {"page": "/pricing/", "visitors": 400, "goal_visitors": 1, "rate": 0.0025, "visitors_previous": 0, "goal_visitors_previous": 0, "rate_previous": None}
        findings = organic._conversion_findings({"kpis": [
            {"id": "newsletter", "primary": True, "label": "Newsletter signups", "rate": 0.004, "pages": [page]},
            {"id": "purchase", "primary": False, "label": "AI Fundamentals purchases", "rate": 0.01, "pages": [page]},
        ]}, organic.DEFAULT_THRESHOLDS)
        self.assertEqual([(item["id"], item["kpi"]) for item in findings], [("conversion_gap", "purchase")])
        self.assertEqual(findings[0]["title"], "Page converts below the site average (AI Fundamentals purchases)")
        self.assertIn("KPI `purchase`", findings[0]["detail"])
        data = {
            "report_week": "2026-W51", "windows": {"current": CURRENT, "previous": PREVIOUS},
            "gsc": {"status": "unavailable"}, "index": {"status": "unavailable"},
            "plausible": {"status": "ok", "visitors": {"current": 29074, "previous": 29207}, "ai_sources": [], "sources": [],
                          "goals": [{**row, "events": row["visitors"]} for row in SWIFTLEE_GOALS],
                          "conversion_visitors_previous": 70, "conversion": section},
            "findings": [],
        }
        headline = organic.build_headline(data, (), "Newsletter signups")
        self.assertEqual((headline["conversion_visitors"], headline["conversion_visitors_prev"]), (77, 70))
        self.assertEqual(headline["plausible_visitors"], 29074)
        self.assertEqual(headline["conversion_kpi_id"], "newsletter")
        self.assertEqual([row["id"] for row in headline["conversion_kpis"]], ["newsletter", "rocketsim_banner", "purchase", "ai_fundamentals"])
        markdown = organic.render_markdown({**data, "headline": headline})
        self.assertIn("| Newsletter signups | 77 | 29074 | 0.3% | 0.2% | `newsletter` (primary) |", markdown)
        self.assertIn("| AI Fundamentals purchases | 12 | 29074 |", markdown)
        self.assertIn("- `purchase` counts visits to /purchased-ai-fundamentals", markdown)
        self.assertIn("not found in Plausible: 'Go To RocketSim Sticky'", markdown)
        self.assertIn("### Conversion per page by entry page: AI Fundamentals purchases (`purchase`)", markdown)
        self.assertIn("### Conversion per page: RocketSim banner clicks (`rocketsim_banner`)", markdown)
        self.assertIn("- `rocketsim_banner`: about", markdown)

    def test_plausible_section_with_kpis_counts_channel_conversions_with_the_kpi_filter(self):
        class Client(FakeKpiClient):
            def query(self, body):
                filters = body.get("filters") or []
                if body.get("dimensions") == ["event:goal"] and not filters:
                    rows = SWIFTLEE_GOALS if body["date_range"] == CURRENT else SWIFTLEE_GOALS_PREVIOUS
                    return {"results": [{"dimensions": [r["goal"]], "metrics": [r["visitors"], 0, 0]} for r in rows]}
                if filters and filters[0][1] == "visit:channel":
                    if len(filters) == 2:
                        self.queries.append(body)
                        return {"results": [{"metrics": [7 if body["date_range"] == CURRENT else 5]}]}
                    return {"results": [{"metrics": [100]}]}
                if not body.get("dimensions") and not filters:
                    return {"results": [{"metrics": [29074 if body["date_range"] == CURRENT else 29207]}]}
                return super().query(body)

        client = Client()
        conversion = {"label": "x", "goal_terms": [], "kpis": [
            {"id": "newsletter", "label": "Newsletter signups", "goal_terms": ["Newsletter Form Conversion"], "primary": True}],
            "secondary": [], "breakdown_props": [], "lane": {"min_page_visitors": 100}}
        section = organic.build_plausible_section(client, site_id="d", current=CURRENT, previous=PREVIOUS, conversion=conversion)
        self.assertEqual(section["channels"]["organic_search"]["conversion_visitors"], {"current": 7, "previous": 5})
        channel_query = next(q for q in client.queries if (q.get("filters") or [[None, None]])[0][1] == "visit:channel")
        self.assertEqual(channel_query["filters"][1], NEWSLETTER)
        self.assertEqual(section["conversion"]["primary"]["goal_visitors"], 77)
        self.assertEqual(section["conversion_visitors_previous"], 70)


class ChannelReportTests(unittest.TestCase):
    def test_channel_section_filters_by_channel_and_counts_conversion(self):
        class Client:
            def __init__(self):
                self.bodies = []

            def query(self, body):
                self.bodies.append(body)
                channel = body["filters"][0][2][0]
                base = 100 if channel == "Organic Search" else 10
                if body.get("dimensions") == ["visit:source"]:
                    now = body["date_range"] == CURRENT
                    return {"results": [{"dimensions": ["ChatGPT"], "metrics": [8 if now else 9]}, {"dimensions": ["Claude"], "metrics": [2 if now else 0]}]}
                if body.get("dimensions") == ["event:goal"]:
                    return {"results": [{"dimensions": ["App Store Install"], "metrics": [base // 10]}]}
                return {"results": [{"dimensions": [], "metrics": [base * (2 if body["date_range"] == CURRENT else 1)]}]}

        client = Client()
        channels = organic.build_channel_section(
            client, site_id="d", current=CURRENT, previous=PREVIOUS, conversion_terms=("app store install",)
        )
        self.assertEqual(channels["organic_search"]["visitors"], {"current": 200, "previous": 100})
        self.assertEqual(channels["ai_assistants"]["visitors"], {"current": 20, "previous": 10})
        self.assertEqual(channels["organic_search"]["conversion_visitors"], {"current": 10, "previous": 10})
        self.assertTrue(all(body["filters"][0][1] == "visit:channel" for body in client.bodies))
        self.assertEqual(
            channels["ai_assistants"]["sources"],
            [
                {"source": "ChatGPT", "visitors": 8, "visitors_previous": 9},
                {"source": "Claude", "visitors": 2, "visitors_previous": 0},
            ],
        )

    def test_generative_ai_section_uses_the_scope_and_counts_missing_rows_as_zero(self):
        class Client:
            def __init__(self):
                self.calls = []

            def search_analytics(self, site, start, end, *, dimensions=None, row_limit=1000, filters=None, scope=None):
                self.calls.append((start, dimensions, scope))
                if dimensions == ["page"]:
                    if start == CURRENT[0]:
                        return [{"keys": ["https://x.example/a"], "clicks": 5, "impressions": 100}]
                    return [{"keys": ["https://x.example/a"], "clicks": 1, "impressions": 40}]
                if start == CURRENT[0]:
                    return [{"clicks": 5, "impressions": 100}]
                return []

        client = Client()
        section = organic.build_generative_ai_section(
            client, site="sc-domain:x.example", windows={"current": CURRENT, "previous": PREVIOUS}
        )
        self.assertTrue(all(call[2] == "generativeAi" for call in client.calls))
        self.assertEqual(section["current"], {"clicks": 5, "impressions": 100})
        self.assertEqual(section["previous"], {"clicks": 0, "impressions": 0})
        self.assertEqual(section["pages"][0]["prev_impressions"], 40)
        headline = organic.build_headline(
            {"gsc": {"status": "ok", "summary": {"current": {}, "previous": {}}, "generative_ai": section}}
        )
        self.assertEqual((headline["ai_impressions"], headline["ai_impressions_prev"], headline["ai_clicks"]), (100, 0, 5))

    def test_failing_channel_is_skipped_and_headline_uses_channel_numbers(self):
        class Client:
            def query(self, body):
                if body["filters"][0][2][0] == "AI Assistants":
                    raise organic.OrganicReportError("boom")
                return {"results": [{"dimensions": [], "metrics": [7]}]}

        channels = organic.build_channel_section(Client(), site_id="d", current=CURRENT, previous=PREVIOUS)
        self.assertEqual(list(channels), ["organic_search"])
        self.assertNotIn("conversion_visitors", channels["organic_search"])
        headline = organic.build_headline(
            {"plausible": {"status": "ok", "visitors": {"current": 9, "previous": 8}, "channels": channels}}
        )
        self.assertEqual(headline["organic_visitors"], 7)
        self.assertIsNone(headline["ai_conversion_visitors"])


class BotClusterAndOsHeadlineTests(unittest.TestCase):
    """Synthetic numbers: a bot source that lands for a second inside the report window."""

    GOAL = "App Store Click"
    ROWS = [  # [day, source], [visitors, visit duration]
        (["2026-12-01", "bot-farm"], [400, 1]),
        (["2026-12-02", "bot-farm"], [300, 0]),
        (["2026-12-05", "bot-farm"], [3000, 1]),  # an excluded bot day: no longer counted
        (["2026-12-03", "Google"], [500, 90]),  # many visitors who stay
        (["2026-12-03", "tiny"], [100, 1]),  # not more than 100
        (["2026-12-03", "quick"], [200, 5]),  # not under 5 seconds
    ]

    class Client:
        exclude_days: set = set()

        def __init__(self):
            self.queries = []

        def query(self, body):
            self.queries.append(body)
            dimensions = body.get("dimensions")
            if dimensions == ["time:day", "visit:source"]:
                rows = BotClusterAndOsHeadlineTests.ROWS
                return {"results": [{"dimensions": d, "metrics": m} for d, m in rows]}
            if dimensions == ["time:day"]:
                rows = BotDayTests._rows({"2026-12-05": (3200.0, 1.0)})
                return {"results": [{"dimensions": [day], "metrics": [v, d]} for day, v, d in rows]}
            if dimensions == ["event:goal"]:
                return {"results": [{"dimensions": [BotClusterAndOsHeadlineTests.GOAL], "metrics": [60, 70, 3.0]}]}
            if dimensions:
                return {"results": []}
            filters = body.get("filters") or []
            mac = ["is", "visit:os", ["Mac"]] in filters
            goal = any(item[1] == "event:goal" for item in filters)
            return {"results": [{"metrics": [(40 if mac else 60) if goal else (200 if mac else 2000)]}]}

    def report(self, os_name):
        conversion = {
            "kpis": [{"id": "click", "label": "App Store clicks", "goal_terms": [self.GOAL], "primary": True}],
            "secondary": [], "breakdown_props": [], "lane": {"min_page_visitors": 100},
        }
        if os_name:
            conversion["os"] = os_name
        client = self.Client()
        report = organic.build_report(
            today=dt.date(2026, 12, 23), thresholds=organic.DEFAULT_THRESHOLDS, base_url="https://demo.example",
            gsc_site="sc-domain:demo.example", plausible_site="demo.example", content_dir=Path("/nonexistent"),
            gsc_client_factory=lambda: None, plausible_client_factory=lambda: client,
            http_text_fetcher=lambda url: SAMPLE_SITEMAP_0 if "sitemap-0" in url else SAMPLE_SITEMAP_INDEX,
            http_status_fetcher=lambda _url: 200, site_config={"conversion": conversion},
        )
        return report, client

    def test_bot_cluster_is_warned_about(self):
        report, _client = self.report(None)
        self.assertEqual(report["bot_days"], ["2026-12-05"])
        self.assertEqual(report["bot_clusters"], [{
            "source": "bot-farm", "days": ["2026-12-01", "2026-12-02"], "peak_visitors": 400, "max_visit_duration": 1.0,
        }])
        self.assertIn("bot_clusters", [item["id"] for item in report["findings"] if item["severity"] == "attention"])
        markdown = organic.render_markdown(report)
        self.assertIn("**Warning, bot cluster", markdown)
        self.assertIn("bot-farm: 2 day(s) (2026-12-01 to 2026-12-02), up to 400 visitors a day", markdown)

    def test_os_filter_adds_headline_fields_and_keeps_all_traffic_ones(self):
        report, _client = self.report("Mac")
        headline = report["headline"]
        self.assertEqual((headline["os_visitors"], headline["os_conversion_visitors"], headline["os_conversion_rate"]), (200, 40, 0.2))
        self.assertEqual(headline["os_conversion_rate_prev"], 0.2)
        self.assertEqual((headline["plausible_visitors"], headline["conversion_visitors"], headline["conversion_rate"]), (2000, 60, 0.03))
        markdown = organic.render_markdown(report)
        self.assertIn("| **Mac conversion rate** | 20.0% | 20.0% |", markdown)
        self.assertLess(markdown.index("**Mac visitors**"), markdown.index("GSC impressions"))

    def test_without_os_filter_nothing_changes(self):
        report, client = self.report(None)
        self.assertFalse([key for key in report["headline"] if key.startswith("os_")])
        self.assertNotIn("os", report["plausible"])
        self.assertNotIn("visit:os", json.dumps(client.queries))


if __name__ == "__main__":
    unittest.main()
