import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import organic_lifecycle as lifecycle  # noqa: E402

LANE = {"enabled": True, "emails_dir": "lifecycle/emails", "report_command": "python3 report.py"}
REPORT = "organic/reports/latest.json"
PATH = "lifecycle/emails/stalled.md"
OTHER = "lifecycle/emails/halfway.md"
EMAIL = """---
subject: "Pick up where you left off"
preview: "Your progress is saved."
---
Hi {{ subscriber.first_name | strip | default: "developer" }},

Open one lesson.

[[Continue]](https://courses.avanderlee.com/courses/3002510)
"""


class Guard(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.write(PATH, EMAIL)
        self.write(OTHER, EMAIL)
        self.eligible([PATH, OTHER])
        for args in (["init", "-q"], ["add", "-A"], ["-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "base"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True)

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def eligible(self, paths):
        emails = [{"file": path, "eligible_for_rewrite": True} for path in paths]
        self.write(REPORT, json.dumps({"lifecycle": {"status": "ok", "emails": emails}}))

    def check(self, new, files=None):
        self.write(PATH, new)
        return lifecycle.check(self.root, files or {PATH: "M"}, LANE, REPORT)

    def test_eligible_copy_edit_passes(self):
        self.assertEqual(self.check(EMAIL.replace("Open one lesson.", "Start with one short lesson.")), ([], []))

    def test_too_early_rewrite_is_blocked(self):
        self.eligible([])
        problems, _ = self.check(EMAIL.replace("Open one lesson.", "Open a lesson."))
        self.assertIn("28 days and 100 recipients", problems[0])

    def test_changed_links_numbers_prices_urgency_and_quotes_are_blocked(self):
        for replacement in (
            "Open [this](https://example.com).",
            "Join 500 developers.",
            "It only costs $.",
            "Hurry, open one lesson.",
            "One lesson \u2014 today.",
            'A student said "great".',
        ):
            problems, _ = self.check(EMAIL.replace("Open one lesson.", replacement))
            self.assertTrue(problems, replacement)

    def test_one_rewrite_per_run(self):
        changed = EMAIL.replace("Open one lesson.", "Open a lesson.")
        self.write(OTHER, changed)
        problems, _ = self.check(changed, {PATH: "M", OTHER: "M"})
        self.assertIn("at most one", problems[-1])

    def test_pausing_and_new_emails_need_a_person(self):
        self.eligible([])
        problems, reasons = self.check(EMAIL.replace('saved."\n', 'saved."\npaused: true\n'))
        self.assertEqual((problems, len(reasons)), ([], 1))
        _, reasons = lifecycle.check(self.root, {"lifecycle/emails/new.md": "A"}, LANE, REPORT)
        self.assertEqual(len(reasons), 1)


class Report(unittest.TestCase):
    def test_command_failure_is_reported_as_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            section = lifecycle.build_section(Path(directory), LANE)
        self.assertEqual(section["status"], "unavailable")
        self.assertEqual(lifecycle.render_markdown(section), [])

    def test_old_report_counts_as_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "report.py").write_text('print(\'{"status": "ok", "generated_on": "2020-01-01"}\')', encoding="utf-8")
            section = lifecycle.build_section(Path(directory), LANE)
        self.assertIn("not reported since 2020-01-01", section["reason"])

    def test_renders_counts(self):
        lines = "\n".join(
            lifecycle.render_markdown(
                {
                    "status": "ok",
                    "students": {"enrolled": 3},
                    "failed_steps": ["sync-students"],
                    "emails": [
                        {"journey": "stalled", "recipients": 120, "clicks": 9, "unsubscribes": 2, "recipients_since_change": 110,
                         "eligible_for_rewrite": True, "pause_suggested": True, "paused": False, "in_kit": False}
                    ],
                    "nudges": [
                        {"journey": "stalled", "sent": 80, "sent_active_within_14d": 20, "holdout": 20, "holdout_active_within_14d": 2}
                    ],
                }
            )
        )
        self.assertIn("stalled (pause suggested) (not in Kit yet) | 120 | 9 | 2", lines)
        self.assertIn("| stalled | 80 | 20 | 20 | 2 |", lines)
        self.assertIn("job failed:** sync-students", lines)


if __name__ == "__main__":
    unittest.main()
