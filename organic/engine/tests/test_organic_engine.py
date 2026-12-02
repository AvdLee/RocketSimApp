import datetime as dt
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


class NotifyTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
