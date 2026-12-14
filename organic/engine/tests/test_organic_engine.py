import contextlib
import datetime as dt
import io
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ENGINE = Path(__file__).parents[1]


def load(name: str):
    import sys

    sys.path.insert(0, str(ENGINE))
    spec = importlib.util.spec_from_file_location(name, ENGINE / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


config = load("organic_config")
report = load("organic_report")
guard = load("organic_guard")
notify = load("organic_notify")

SITE = {
    "id": "demo",
    "name": "Demo",
    "base_url": "https://demo.example/",
    "gsc_site": "sc-domain:demo.example",
    "plausible_site": "demo.example",
    "agent": {"writable": ["src/content/**", "organic/**"], "max_files": 3, "max_changed_lines": 50},
}


def write_site(root: Path, extra: dict | None = None) -> None:
    (root / "organic").mkdir(exist_ok=True)
    (root / "organic" / "site.json").write_text(json.dumps({**SITE, **(extra or {})}))


class ConfigTests(unittest.TestCase):
    def test_defaults_merge_and_engine_paths_are_protected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_site(root)
            site = config.load_site_config(root / "organic" / "site.json")
        self.assertEqual(site["base_url"], "https://demo.example")
        self.assertEqual(site["merge"]["mode"], "manual")
        self.assertEqual(site["agent"]["max_new_files"], 20)
        self.assertIn("organic/engine/**", site["agent"]["protected"])
        self.assertIn(".github/**", site["agent"]["protected"])

    def test_missing_required_key_and_bad_merge_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "organic").mkdir()
            (root / "organic" / "site.json").write_text(json.dumps({"id": "x"}))
            with self.assertRaises(config.ConfigError):
                config.load_site_config(root / "organic" / "site.json")
            write_site(root, {"merge": {"mode": "yolo"}})
            with self.assertRaises(config.ConfigError):
                config.load_site_config(root / "organic" / "site.json")


class ConversionConfigTests(unittest.TestCase):
    def load(self, conversion: dict):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_site(root, {"conversion": conversion})
            return config.load_site_config(root / "organic" / "site.json")

    def test_lane_defaults_keep_old_site_json_working(self):
        site = self.load({"label": "Taps", "goal_terms": ["app store"]})
        self.assertEqual(site["conversion"]["goal_terms"], ["app store"])
        self.assertEqual(site["conversion"]["secondary"], [])
        self.assertEqual(site["conversion"]["breakdown_props"], [])
        lane = site["conversion"]["lane"]
        self.assertFalse(lane["enabled"])
        self.assertEqual((lane["merge_mode"], lane["min_page_visitors"], lane["page_lock_days"]), ("manual", 100, 28))

    def test_lane_validation(self):
        with self.assertRaisesRegex(config.ConfigError, "merge_mode"):
            self.load({"lane": {"merge_mode": "yolo"}})
        with self.assertRaisesRegex(config.ConfigError, "invalid regex"):
            self.load({"lane": {"markers": ["ok", "(unclosed"]}})
        with self.assertRaisesRegex(config.ConfigError, "protected_tracking"):
            self.load({"lane": {"protected_tracking": ["[bad"]}})
        with self.assertRaisesRegex(config.ConfigError, "secondary"):
            self.load({"secondary": [{"label": "x"}]})
        site = self.load({"secondary": [{"label": "Signup", "goal_terms": ["signup"]}], "lane": {"merge_mode": "auto"}})
        self.assertEqual(site["conversion"]["lane"]["merge_mode"], "auto")

    def test_shipped_template_is_valid(self):
        template_path = ENGINE.parent / "templates" / "site.json"
        if not template_path.is_file():
            self.skipTest("templates/ only exists in Mission Control, not in a site repo")
        template = json.loads(template_path.read_text())
        site = self.load(template["conversion"])
        self.assertFalse(site["conversion"]["lane"]["enabled"])
        self.assertEqual(len(site["conversion"]["lane"]["protected_tracking"]), 3)


class InspectionTests(unittest.TestCase):
    def urls(self):
        base = "https://demo.example"
        return [f"{base}/", f"{base}/blog/a/"] + [f"{base}/stock/S{i:03d}/" for i in range(100)]

    def test_groups_are_sampled_and_ungrouped_always_kept(self):
        inspection = {"max_urls": 60, "groups": [{"pattern": "^/stock/", "sample": 5}]}
        chosen = report.select_inspection_urls(self.urls(), inspection, dt.date(2026, 11, 16))
        self.assertIn("https://demo.example/", chosen)
        self.assertIn("https://demo.example/blog/a/", chosen)
        self.assertEqual(len([u for u in chosen if "/stock/" in u]), 5)

    def test_sample_rotates_by_week(self):
        inspection = {"max_urls": 60, "groups": [{"pattern": "^/stock/", "sample": 5}]}
        week_a = report.select_inspection_urls(self.urls(), inspection, dt.date(2026, 11, 16))
        week_b = report.select_inspection_urls(self.urls(), inspection, dt.date(2026, 11, 23))
        self.assertNotEqual(week_a, week_b)

    def test_no_groups_inspects_everything_up_to_max(self):
        chosen = report.select_inspection_urls(self.urls(), {"max_urls": 10, "groups": []}, dt.date(2026, 11, 16))
        self.assertEqual(len(chosen), 10)


class ConversionTests(unittest.TestCase):
    def test_goal_matching_and_headline(self):
        self.assertTrue(report.goal_matches("Outbound Link: Click", ("outbound link",)))
        self.assertFalse(report.goal_matches("Form: Submission", ("outbound link",)))
        self.assertFalse(report.goal_matches("Anything", ()))
        data = {
            "gsc": {"status": "unavailable"},
            "index": {"status": "unavailable"},
            "plausible": {
                "status": "ok",
                "visitors": {"current": 10, "previous": 5},
                "ai_sources": [],
                "conversion_visitors_previous": 2,
                "goals": [
                    {"goal": "Outbound Link: Click", "visitors": 4},
                    {"goal": "Form: Submission", "visitors": 9},
                ],
            },
        }
        headline = report.build_headline(data, ("outbound link",), "App Store taps")
        self.assertEqual(headline["conversion_visitors"], 4)
        self.assertEqual(headline["conversion_visitors_prev"], 2)
        self.assertEqual(headline["conversion_label"], "App Store taps")

    def test_http_section_skips_markdown_twins_by_default(self):
        seen: list[str] = []

        def fetch(url: str) -> int:
            seen.append(url)
            return 200

        report.build_http_section(
            base_url="https://demo.example",
            published_urls=["https://demo.example/blog/a/"],
            status_fetcher=fetch,
        )
        self.assertNotIn("https://demo.example/blog/a.md", seen)
        report.build_http_section(
            base_url="https://demo.example",
            published_urls=["https://demo.example/blog/a/"],
            status_fetcher=fetch,
            markdown_twins=True,
        )
        self.assertIn("https://demo.example/blog/a.md", seen)


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "t@example.com")
        git(self.root, "config", "user.name", "t")
        write_site(self.root)
        (self.root / "src/content").mkdir(parents=True)
        (self.root / "src/content/old.md").write_text("old\n")
        (self.root / "src/app.ts").write_text("export {}\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "init")
        self.site = config.load_site_config(self.root / "organic" / "site.json")

    def tearDown(self):
        self.directory.cleanup()

    def write_pr(self, body="## Email summary\n- x\n\n## Needs you\n- Nothing."):
        (self.root / ".organic-pr").mkdir(exist_ok=True)
        (self.root / ".organic-pr/title.txt").write_text("Organic 2026-W47: test")
        (self.root / ".organic-pr/body.md").write_text(body)

    def test_glob_semantics(self):
        self.assertTrue(guard.matches_any("src/content/a/b.md", ["src/content/**"]))
        self.assertFalse(guard.matches_any("src/content", ["src/content/**"]))
        self.assertTrue(guard.matches_any("a/.env.local", ["**/.env*"]))
        self.assertFalse(guard.matches_any("src/a/b.md", ["src/*.md"]))

    def test_forbidden_addition_blocks_published_true(self):
        self.site["agent"]["forbidden_additions"] = [
            {"glob": "src/content/**", "pattern": r"^published:\s*true", "reason": "drafts only"}
        ]
        (self.root / "src/content/draft.md").write_text("---\npublished: false\n---\n")
        (self.root / "src/content/live.md").write_text("---\npublished: true\n---\n")
        (self.root / "src/content/old.md").write_text("old\npublished: true\n")
        self.write_pr()
        result = guard.evaluate(self.root, self.site)
        self.assertFalse(result["ok"])
        problems = "\n".join(result["problems"])
        self.assertIn("src/content/live.md", problems)
        self.assertIn("src/content/old.md", problems)
        self.assertNotIn("draft.md", problems)

    def commit_file(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "seed")

    def test_allow_existing_tolerates_known_numbers_but_blocks_new_ones(self):
        self.site["agent"]["forbidden_additions"] = [
            {"globs": ["src/content/**"], "pattern": r"\d+(?:[.,]\d+)?\s?%", "allow_existing": True,
             "existing_in": ["src"], "reason": "no new numbers"}
        ]
        self.commit_file("src/content/facts.md", "53% of members left\n")
        (self.root / "src/content/facts.md").write_text("53% of members left\nSee 53% again\n")
        (self.root / "src/content/new.md").write_text("Up 77% now\n")
        self.write_pr()
        problems = "\n".join(guard.evaluate(self.root, self.site)["problems"])
        self.assertNotIn("facts.md", problems)
        self.assertIn("src/content/new.md", problems)

    def test_forbidden_removals_lock_wording(self):
        self.site["agent"]["forbidden_removals"] = [
            {"glob": "src/content/**", "pattern": r"(?i)no credit card", "reason": "trial promise"},
            {"glob": "src/content/strings.ts", "pattern": r"^\s*trialNote:", "strict": True, "reason": "locked key"},
        ]
        self.commit_file("src/content/a.md", "Free. No credit card. Start now\n")
        self.commit_file("src/content/b.md", "Free. No credit card. Start now\n")
        self.commit_file("src/content/strings.ts", '  trialNote: "60 days free",\n  other: "x",\n')
        (self.root / "src/content/a.md").write_text("Free. No credit card, really. Begin now\n")
        (self.root / "src/content/b.md").write_text("Free. Start now\n")
        (self.root / "src/content/strings.ts").write_text('  trialNote: "60 days free!",\n  other: "x",\n')
        self.write_pr()
        problems = "\n".join(guard.evaluate(self.root, self.site)["problems"])
        self.assertNotIn("a.md", problems)
        self.assertIn("src/content/b.md", problems)
        self.assertIn("src/content/strings.ts", problems)

    def test_site_change_in_writable_path_passes(self):
        (self.root / "src/content/new.md").write_text("new\n")
        self.write_pr()
        result = guard.evaluate(self.root, self.site)
        self.assertTrue(result["ok"], result["problems"])
        self.assertFalse(result["quiet"])
        self.assertEqual(result["site_changes"], ["src/content/new.md"])

    def test_notes_only_week_is_quiet(self):
        (self.root / "organic/BACKLOG.md").write_text("- item\n")
        self.write_pr()
        result = guard.evaluate(self.root, self.site)
        self.assertTrue(result["ok"], result["problems"])
        self.assertTrue(result["quiet"])

    def test_blocks_protected_outside_deleted_and_oversized(self):
        (self.root / "organic/engine").mkdir()
        (self.root / "organic/engine/x.py").write_text("x\n")
        (self.root / "src/app.ts").write_text("changed\n")
        (self.root / "src/content/old.md").unlink()
        (self.root / "src/content/big.md").write_text("line\n" * 80)
        self.write_pr()
        result = guard.evaluate(self.root, self.site)
        text = "\n".join(result["problems"])
        self.assertFalse(result["ok"])
        self.assertIn("Protected path changed: organic/engine/x.py", text)
        self.assertIn("outside the writable list changed: src/app.ts", text)
        self.assertIn("Deleting site files is not allowed: src/content/old.md", text)
        self.assertIn("Too many changed lines", text)

    def test_pr_files_are_required_and_validated(self):
        (self.root / "organic/BACKLOG.md").write_text("- item\n")
        result = guard.evaluate(self.root, self.site)
        self.assertFalse(result["ok"])
        self.write_pr("Summary only")
        result = guard.evaluate(self.root, self.site)
        self.assertTrue(any("Email summary" in p for p in result["problems"]))
        self.assertTrue(any("Needs you" in p for p in result["problems"]))


class ConversionGuardTests(unittest.TestCase):
    CTA = '<a href="https://apps.apple.com/app/id1?ct=hero" plausible-event-name=App+Store+Click>Get</a>\n'

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "t@example.com")
        git(self.root, "config", "user.name", "t")
        write_site(self.root)
        (self.root / "src/content").mkdir(parents=True)
        (self.root / "src/content/home.md").write_text(self.CTA + "Hero copy\n")
        (self.root / "src/content/other.md").write_text("Other\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "init")
        self.site = config.load_site_config(self.root / "organic" / "site.json")
        (self.root / ".organic-pr").mkdir()
        (self.root / ".organic-pr/title.txt").write_text("Organic 2026-W47: test")
        (self.root / ".organic-pr/body.md").write_text("## Email summary\n- x\n\n## Needs you\n- Nothing.")

    def tearDown(self):
        self.directory.cleanup()

    def lane(self, **values):
        self.site["conversion"]["lane"].update(values)

    def home(self, text: str):
        (self.root / "src/content/home.md").write_text(text)

    def test_everything_is_a_no_op_without_config(self):
        self.home("No tracking left\n")
        result = guard.evaluate(self.root, self.site)
        self.assertTrue(result["ok"], result["problems"])
        self.assertFalse(result["conversion_touched"])
        self.assertFalse(result["needs_review"])
        self.assertEqual((result["locked_files"], result["review_reasons"]), ([], []))

    def test_tracking_removal_and_alteration_are_blocked_additions_allowed(self):
        self.lane(protected_tracking=[r"plausible-event-name=[^\s\"'`>]+", r"apps\.apple\.com/[^\s\"'`)<>]*"])
        self.home(self.CTA + "Hero copy\n" + self.CTA.replace("ct=hero", "ct=footer"))
        result = guard.evaluate(self.root, self.site)
        self.assertTrue(result["ok"], result["problems"])
        self.home(self.CTA.replace("plausible-event-name=App+Store+Click", "") + "Better copy\n")
        problems = "\n".join(guard.evaluate(self.root, self.site)["problems"])
        self.assertIn("Tracking changed in src/content/home.md: plausible-event-name=App+Store+Click removed or altered", problems)
        self.home(self.CTA.replace("ct=hero", "ct=other"))
        problems = "\n".join(guard.evaluate(self.root, self.site)["problems"])
        self.assertIn("apps.apple.com/app/id1?ct=hero removed or altered", problems)
        (self.root / "src/content/home.md").unlink()
        problems = "\n".join(guard.evaluate(self.root, self.site)["problems"])
        self.assertIn("Tracking changed in src/content/home.md", problems)

    def test_duplicate_tracking_needs_the_same_count(self):
        self.lane(protected_tracking=[r"plausible-event-name=[^\s\"'`>]+"])
        self.home(self.CTA + self.CTA)
        git(self.root, "commit", "-qam", "two ctas")
        self.home(self.CTA)
        self.assertFalse(guard.evaluate(self.root, self.site)["ok"])

    def test_binary_files_are_skipped(self):
        self.lane(protected_tracking=["apps"])
        (self.root / "src/content/img.bin").write_bytes(b"\xff\xfe apps \x00")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "binary")
        (self.root / "src/content/img.bin").write_bytes(b"\xff\xfe\x00\x01")
        self.assertTrue(guard.evaluate(self.root, self.site)["ok"])

    def test_conversion_touched_by_path_and_marker(self):
        self.lane(enabled=True, paths=["src/content/home.md"], markers=[r"(?i)get the app\b"])
        self.home(self.CTA + "Changed\n")
        self.assertTrue(guard.evaluate(self.root, self.site)["conversion_touched"])
        self.home(self.CTA + "Hero copy\n")
        (self.root / "src/content/other.md").write_text("Other\nGet the app today\n")
        self.assertTrue(guard.evaluate(self.root, self.site)["conversion_touched"])
        (self.root / "src/content/other.md").write_text("Other\nget the appetite\n")
        self.assertFalse(guard.evaluate(self.root, self.site)["conversion_touched"])
        (self.root / "organic/BACKLOG.md").write_text("- get the app\n")
        self.assertFalse(guard.evaluate(self.root, self.site)["conversion_touched"])

    def test_marker_only_matches_added_lines(self):
        self.lane(enabled=True, markers=["Hero copy"])
        (self.root / "src/content/other.md").write_text("Other\nmore\n")
        self.assertFalse(guard.evaluate(self.root, self.site)["conversion_touched"])

    def test_declared_conversion_row_makes_the_run_a_conversion_run(self):
        self.lane(enabled=True)
        (self.root / "src/content/other.md").write_text("Other\nsofter intro\n")
        header = "| Date | Page | Lane | Change |\n| --- | --- | --- | --- |\n"
        (self.root / "organic/EXPERIMENTS.md").write_text(header + "| 2026-12-14 | `/blog/a/` | seo | Retitled |\n")
        self.assertFalse(guard.evaluate(self.root, self.site)["conversion_touched"])
        (self.root / "organic/EXPERIMENTS.md").write_text(header + "| 2026-12-14 | `/blog/a/` | conversion | CTA copy |\n")
        result = guard.evaluate(self.root, self.site)
        self.assertTrue(result["conversion_touched"])
        self.assertTrue(result["needs_review"])

    def test_needs_review_logic(self):
        self.lane(enabled=True, paths=["src/content/home.md"])
        self.home(self.CTA + "Changed\n")
        result = guard.evaluate(self.root, self.site)
        self.assertTrue(result["ok"], result["problems"])
        self.assertTrue(result["needs_review"])
        self.assertEqual(len(result["review_reasons"]), 1)
        self.lane(merge_mode="auto")
        result = guard.evaluate(self.root, self.site)
        self.assertFalse(result["needs_review"])
        self.assertEqual(result["review_reasons"], [])
        self.lane(enabled=False, merge_mode="manual")
        result = guard.evaluate(self.root, self.site)
        self.assertTrue(result["conversion_touched"])
        self.assertFalse(result["needs_review"])
        self.lane(enabled=True)
        (self.root / "src/content/home.md").write_text(self.CTA + "Hero copy\n")
        (self.root / "src/content/other.md").write_text("Other\nmore\n")
        self.assertFalse(guard.evaluate(self.root, self.site)["needs_review"])

    def test_page_lock_forces_review_even_in_auto_mode(self):
        self.lane(enabled=True, merge_mode="auto", paths=["src/content/*.md"])
        self.home(self.CTA + "Week 46\n")
        git(self.root, "commit", "-qam", "Organic 2026-W46: hero copy")
        (self.root / "src/content/other.md").write_text("Other 2\n")
        git(self.root, "commit", "-qam", "Unrelated human commit")
        self.home(self.CTA + "Week 47\n")
        result = guard.evaluate(self.root, self.site)
        self.assertTrue(result["ok"], result["problems"])
        self.assertEqual(result["locked_files"], ["src/content/home.md"])
        self.assertTrue(result["needs_review"])
        self.assertIn("src/content/home.md", result["review_reasons"][0])
        self.home(self.CTA + "Week 46\n")
        (self.root / "src/content/other.md").write_text("Other 3\n")
        result = guard.evaluate(self.root, self.site)
        self.assertEqual(result["locked_files"], [])
        self.assertFalse(result["needs_review"])

    def test_github_output_has_conversion_and_needs_review(self):
        write_site(self.root, {"conversion": {"lane": {"enabled": True, "paths": ["src/content/home.md"]}}})
        git(self.root, "commit", "-qam", "lane on")
        self.home(self.CTA + "Changed\n")
        out = self.root / "gh-output.txt"
        with contextlib.redirect_stdout(io.StringIO()):
            code = guard.main(["--root", str(self.root), "--github-output", str(out)])
        self.assertEqual(code, 0)
        text = out.read_text()
        self.assertIn("conversion=true", text)
        self.assertIn("needs_review=true", text)


class NotifyTests(unittest.TestCase):
    def test_ready_email_shows_the_review_reason(self):
        args = dict(
            site_name="Demo", status="ready", report_week="2026-W47", email_summary="- x", needs_you=[],
            headline={}, link="https://example.com/pr/1",
        )
        _subject, html_body, text_body = notify.build_summary_email(**args, reason="it changes conversion elements")
        self.assertIn("waits for your merge: it changes conversion elements.", html_body)
        _subject, html_body, _text = notify.build_summary_email(**args, reason="unknown")
        self.assertIn("waits for your merge.", html_body)

    def test_summary_email_per_status(self):
        for status in ("merged", "ready", "blocked", "quiet"):
            subject, html_body, text_body = notify.build_summary_email(
                site_name="Demo",
                status=status,
                report_week="2026-W47",
                email_summary="- Changed a title",
                needs_you=["Nothing this week."],
                headline={"gsc_impressions": 100, "gsc_impressions_prev": 50},
                link="https://github.com/o/r/pull/1",
                reason="checks failed",
            )
            self.assertIn("Demo organic 2026-W47", subject)
            self.assertIn("Changed a title", html_body)
            self.assertNotIn("NEEDS YOU", text_body)

    def test_needs_you_listed_and_quiet_week_without_work_sends_nothing(self):
        subject, html_body, text_body = notify.build_summary_email(
            site_name="Demo",
            status="blocked",
            report_week="2026-W47",
            email_summary="- x",
            needs_you=["Merge https://github.com/o/r/pull/1"],
            headline={},
            link="https://github.com/o/r/pull/1",
            reason="checks failed",
            run_url="https://github.com/o/r/actions/runs/1",
        )
        self.assertIn("NEEDS YOU", text_body)
        self.assertIn("checks failed", text_body)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_site(root)
            body = root / "body.md"
            body.write_text("## Email summary\n- x\n\n## Needs you\n- Nothing this week.")
            site = config.load_site_config(root / "organic" / "site.json")
            sent: list[str] = []
            original = notify.send_email
            notify.send_email = lambda *a, **k: sent.append("sent")
            try:
                code = notify.run_summary(
                    status="quiet",
                    body_file=body,
                    link="x",
                    run_url=None,
                    reason=None,
                    dry_run=False,
                    api_key="k",
                    to="a@b.c",
                    site=site,
                    latest_path=root / "missing.json",
                )
            finally:
                notify.send_email = original
        self.assertEqual(code, 0)
        self.assertEqual(sent, [])

    def test_key_expiry_schedule(self):
        created = dt.date(2026, 1, 1)
        self.assertEqual(notify.key_days_left(created, dt.date(2026, 6, 1)), 29)
        self.assertTrue(notify.should_send_key_reminder(30))
        self.assertFalse(notify.should_send_key_reminder(29))
        self.assertTrue(notify.should_send_key_reminder(-3))


class NumbersTests(unittest.TestCase):
    HEADLINE = {
        "gsc_impressions": 55716, "gsc_impressions_prev": 52000,
        "gsc_clicks": 2693, "gsc_clicks_prev": 3314,
        "avg_position": 8.0, "avg_position_prev": 4.9,
        "plausible_visitors": 11185, "plausible_visitors_prev": 8364,
        "organic_visitors": 2591, "organic_visitors_prev": 2400,
        "ai_visitors": 97, "ai_visitors_prev": 93,
        "conversion_label": "App Store Install visitors",
        "organic_conversion_visitors": 495, "organic_conversion_visitors_prev": 600,
        "ai_conversion_visitors": 12, "ai_conversion_visitors_prev": 8,
        "queries_top20": 968, "indexed_urls": 57, "published_urls": 60, "sitemap_urls": 110,
        "ai_impressions": 17235, "ai_impressions_prev": 9000, "ai_clicks": 395, "ai_clicks_prev": 300,
        "ai_assistant_sources": [
            {"source": "ChatGPT", "visitors": 80, "visitors_previous": 90},
            {"source": "Perplexity", "visitors": 8, "visitors_previous": 0},
        ],
    }

    def test_banner_group_shows_click_through_per_box_and_skips_unpaired_goals(self):
        headline = {
            **self.HEADLINE,
            "conversion_secondary": [
                {"label": "RocketTrace banner views", "goal_visitors": 2000, "goal_visitors_previous": 1000},
                {"label": "RocketTrace banner clicks", "goal_visitors": 40, "goal_visitors_previous": 8},
                {"label": "RocketSim banner views", "goal_visitors": 0, "goal_visitors_previous": 0},
                {"label": "RocketSim banner clicks", "goal_visitors": 0, "goal_visitors_previous": 0},
                {"label": "Newsletter inline form views", "goal_visitors": 500, "goal_visitors_previous": 400},
            ],
        }
        groups = dict(notify._numbers_groups(headline))
        rows = groups["Inline banners (visitors who clicked, of those who saw it)"]
        self.assertEqual(rows, [("RocketTrace (40 of 2,000)", "0.8%", "2.0%", "+1.2 pts")])

    def test_banner_group_is_absent_without_conversion_rows(self):
        self.assertNotIn(
            "Inline banners (visitors who clicked, of those who saw it)",
            dict(notify._numbers_groups(self.HEADLINE)),
        )

    def test_two_groups_read_before_now_change_without_position_or_total_visitors(self):
        groups = dict(notify._numbers_groups(self.HEADLINE))
        self.assertEqual(
            list(groups),
            ["Search (Google)", "AI in Google Search (AI Overviews and AI Mode)", "AI assistants (ChatGPT, Claude, Perplexity)"],
        )
        impressions = groups["Search (Google)"][0]
        self.assertEqual(impressions[:3], ("Impressions", "52,000", "55,716"))
        labels = [row[0] for rows in groups.values() for row in rows]
        self.assertNotIn("Average position", labels)
        self.assertNotIn("Website visitors", labels)
        self.assertIn("App Store Install visitors from AI assistants", labels)
        self.assertEqual(
            [row[0] for row in groups["AI assistants (ChatGPT, Claude, Perplexity)"]],
            [
                "Visitors from AI assistants",
                "\u21b3 ChatGPT",
                "\u21b3 Perplexity",
                "App Store Install visitors from AI assistants",
            ],
        )
        google_ai = groups["AI in Google Search (AI Overviews and AI Mode)"]
        self.assertEqual(google_ai[0][:3], ("Impressions", "9,000", "17,235"))
        self.assertEqual(google_ai[2][:3], ("Share of all impressions", "17%", "31%"))
        self.assertEqual(google_ai[2][3], "+14 pts")

    def test_rows_without_channel_data_are_left_out(self):
        old = {
            k: v for k, v in self.HEADLINE.items()
            if "organic_" not in k and "ai_conversion" not in k and k not in ("ai_impressions", "ai_impressions_prev", "ai_clicks", "ai_clicks_prev", "ai_assistant_sources")
        }
        groups = dict(notify._numbers_groups(old))
        self.assertNotIn("Visitors from organic search", [row[0] for row in groups["Search (Google)"]])
        self.assertEqual(list(groups), ["Search (Google)", "AI assistants (ChatGPT, Claude, Perplexity)"])
        self.assertEqual([row[0] for row in groups["AI assistants (ChatGPT, Claude, Perplexity)"]], ["Visitors from AI assistants"])

    def test_google_ai_group_is_hidden_without_any_ai_impressions(self):
        quiet = {**self.HEADLINE, "ai_impressions": 0, "ai_impressions_prev": 0}
        self.assertNotIn("AI in Google Search (AI Overviews and AI Mode)", dict(notify._numbers_groups(quiet)))

    def test_email_tables_put_before_left_of_now(self):
        html_text, text = notify._numbers_section(self.HEADLINE)
        self.assertLess(html_text.index("Before"), html_text.index("Now"))
        self.assertLess(text.index("52,000"), text.index("55,716"))


class SlackTests(unittest.TestCase):
    def test_mrkdwn_converts_links_bold_and_escapes(self):
        text = notify._mrkdwn("Fixed [the page](https://a.com/x) and **bold** & <b>, see https://b.com/y.")
        self.assertEqual(
            text,
            "Fixed <https://a.com/x|the page> and *bold* &amp; &lt;b&gt;, see <https://b.com/y>.",
        )

    def test_summary_payload_has_header_bullets_numbers_and_buttons(self):
        payload = notify.build_slack_summary(
            site_name="RocketSim",
            status="merged",
            report_week="2026-W49",
            email_summary="- Rewrote the title of [a page](https://rocketsim.app/x).\n- Added an FAQ.",
            needs_you=["Nothing this week."],
            headline={"gsc_impressions": 120, "gsc_impressions_prev": 100},
            link="https://github.com/o/r/pull/1",
            report_url="https://github.com/o/r/blob/main/organic/reports/latest.md",
        )
        blocks = payload["blocks"]
        self.assertEqual(blocks[0]["text"]["text"], "RocketSim organic 2026-W49")
        text = json.dumps(blocks)
        self.assertIn("<https://rocketsim.app/x|a page>", text)
        self.assertNotIn("Needs you", text)
        self.assertIn("Search (Google)", text)
        self.assertIn("Impressions: 100 \\u2192 *120*", text)
        buttons = blocks[-1]["elements"]
        self.assertEqual([b["text"]["text"] for b in buttons], ["View merged pull request", "Open report"])
        self.assertTrue(all(b["url"].startswith("https://") for b in buttons))
        self.assertIn("RocketSim", payload["text"])

    def test_send_slack_posts_json_and_hides_the_webhook_on_error(self):
        calls = []

        def ok(url, data, headers):
            calls.append((url, json.loads(data)))
            return 200, "ok"

        notify.send_slack("https://hooks.slack.com/services/T/B/secret", {"text": "hi"}, post=ok)
        self.assertEqual(calls[0][1], {"text": "hi"})
        with self.assertRaises(notify.NotifyError) as ctx:
            notify.send_slack(
                "https://hooks.slack.com/services/T/B/secret",
                {"text": "hi"},
                post=lambda url, data, headers: (404, "no_service https://hooks.slack.com/services/T/B/secret"),
            )
        self.assertNotIn("secret", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
