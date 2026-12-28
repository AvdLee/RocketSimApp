import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["ORGANIC_DIR"] = "organic"
os.environ["ORGANIC_BRANCH_PREFIX"] = "organic"

ENGINE = Path(__file__).parents[1]
sys.path.insert(0, str(ENGINE))
spec = importlib.util.spec_from_file_location("organic_visual", ENGINE / "organic_visual.py")
assert spec and spec.loader
visual = importlib.util.module_from_spec(spec)
spec.loader.exec_module(visual)

SITE = {
    "id": "demo",
    "name": "Demo",
    "base_url": "https://demo.example",
    "gsc_site": "sc-domain:demo.example",
    "plausible_site": "demo.example",
    "agent": {"writable": ["src/**", "organic/**"]},
    "checks": {"commands": ["true"]},
    "smoke_urls": ["/", "/llms.txt"],
}


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root, check=True, capture_output=True)


class VisualTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.write("organic/site.json", json.dumps(SITE))
        self.write(".gitignore", ".organic-pr/\n")
        self.write("src/pages/features/index.astro", "<p>one</p>\n")
        self.write("src/content/blog/post/index.md", "Prose.\n")
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "base")
        self.site = visual.organic_config.load_site_config(self.root / "organic/site.json")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path: str, text: str) -> None:
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text, encoding="utf-8")

    def test_prose_is_not_visual_markup_is(self):
        self.write("src/content/blog/post/index.md", "Better prose.\n")
        self.assertEqual(visual.visual_files(self.root, self.site), [])
        self.write("src/content/blog/post/index.md", "Prose.\n\n<a class='btn'>Get it</a>\n")
        self.write("src/pages/features/index.astro", "<p>two</p>\n")
        self.assertEqual(
            visual.visual_files(self.root, self.site),
            ["src/content/blog/post/index.md", "src/pages/features/index.astro"],
        )

    def test_pages_come_from_routes_and_the_agent_and_shared_files_add_smoke_pages(self):
        self.assertEqual(visual.pages_for(self.root, self.site, ["src/pages/features/index.astro"]), ["/features/"])
        self.write(".organic-pr/pages.txt", "/blog/post/\n")
        self.assertEqual(visual.pages_for(self.root, self.site, ["src/components/Cta.astro"]), ["/blog/post/", "/"])
        self.assertIsNone(visual.static_route("src/pages/blog/[slug].astro"))

    def test_a_smaller_gap_counts_as_a_change(self):
        before = [[0, 300], [7, 20], [0, 900], [9, 50]]
        after = [[0, 300], [7, 20], [0, 100], [9, 50]]
        self.assertEqual(visual.changed_ranges(before, after), [(320, 420)])
        tiles = [{"file": f"t-{n}.png", "y": n * 700} for n in range(4)]
        self.assertEqual([t["y"] for t in visual.select_tiles(tiles, [(1500, 1600)], 900)], [0, 700, 1400])

    def test_overflow_and_missing_named_page_are_problems(self):
        shot = {"status": 200, "overflow": 0, "rows": [[1, 10]], "boxes": [], "width": 390, "tiles": [{"file": "p1-mobile-after-01.png", "y": 0}], "height": 844}
        results = [
            {"path": "/a/", "viewport": "mobile", "before": shot, "after": {**shot, "overflow": 40}},
            {"path": "/b/", "viewport": "mobile", "before": shot, "after": {**shot, "status": 404}},
        ]
        _, problems = visual.plan_review(results, ["/b/"])
        self.assertEqual([p["page"] for p in problems], ["/a/", "/b/"])

    def test_a_broken_capture_is_not_read_as_a_new_page(self):
        shot = {"status": 200, "overflow": 0, "rows": [], "boxes": [], "width": 390, "tiles": [], "height": 844}
        results = [{"path": "/", "viewport": "mobile", "before": {**shot, "status": 0, "error": "blocked"}, "after": shot}]
        with self.assertRaisesRegex(visual.VisualError, "blocked"):
            visual.plan_review(results, ["/"])

    def test_new_crowding_fails_without_a_reviewer(self):
        def box(cls, top, bottom, parent, surface):
            return {"tag": "p", "cls": cls, "text": cls, "parent": parent, "surface": surface,
                    "top": top, "bottom": bottom, "left": 20, "right": 370}

        card = box("card", 500, 600, 1, True)
        caption = box("caption", 480, 500, 2, False)
        self.assertEqual(list(visual.crowded([caption, card], 390).values()),
                         ['<p> "caption" and <p> "card" are only 0px apart'])
        self.assertEqual(visual.crowded([{**caption, "top": 420, "bottom": 440}, card], 390), {})
        self.assertEqual(visual.crowded([{**caption, "parent": 1}, card], 390), {})
        self.assertEqual(visual.new_gaps([card], [caption, card], 390), ['<p> "caption": 0px below (<p> "card")'])

    def test_tables_lists_and_captions_are_not_crowding(self):
        cell = {"tag": "td", "cls": "", "text": "a", "parent": 1, "group": 0, "surface": True,
                "top": 0, "bottom": 20, "left": 0, "right": 100}
        below = {**cell, "text": "b", "parent": 2, "top": 20, "bottom": 40}
        self.assertEqual(visual.crowded([cell, below], 390), {})
        self.assertEqual(len(visual.crowded([cell, {**below, "group": None}], 390)), 1)

    def test_only_new_problems_count_however_many_old_ones_there_are(self):
        def box(cls, top, parent, **extra):
            return {"tag": "p", "cls": cls, "text": cls, "parent": parent, "surface": True,
                    "top": top, "bottom": top + 20, "left": 20, "right": 370, **extra}

        old = [box(f"old{i}", i * 20, i) for i in range(8)]
        new = [box("new", 160, 99), box("heading", 900, 100, surface=False, plain=True)]
        shot = {"status": 200, "overflow": 0, "rows": [], "width": 390, "tiles": [], "height": 844}
        results = [{"path": "/", "viewport": "mobile", "before": {**shot, "boxes": old}, "after": {**shot, "boxes": old + new}}]
        _, problems = visual.plan_review(results, ["/"])
        self.assertEqual([p["problem"] for p in problems],
                         ['<p> "old7" and <p> "new" are only 0px apart', '<p> "heading" looks like body text'])

    def test_needed_runs_on_a_default_config(self):
        self.write("src/pages/features/index.astro", "<p>two</p>\n")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(visual.main(["needed", "--root", str(self.root)]), 0)
        self.assertEqual(out.getvalue().strip(), "true")

    def test_removed_markup_is_visual(self):
        self.write("src/content/blog/post/index.md", "Prose.\n\n<img src='a.png'>\n")
        git(self.root, "commit", "-qam", "image")
        self.write("src/content/blog/post/index.md", "Prose.\n")
        self.assertEqual(visual.visual_files(self.root, self.site), ["src/content/blog/post/index.md"])

    def test_broken_known_page_and_ignored_elements(self):
        def box(text, top, parent):
            return {"tag": "p", "cls": text, "text": text, "parent": parent, "surface": True,
                    "top": top, "bottom": top + 20, "left": 20, "right": 370}

        shot = {"status": 200, "overflow": 0, "rows": [], "boxes": [], "width": 390, "tiles": [], "height": 844}
        results = [
            {"path": "/gone/", "viewport": "mobile", "before": shot, "after": {**shot, "status": 404}},
            {"path": "/new/", "viewport": "mobile", "before": {**shot, "status": 404},
             "after": {**shot, "boxes": [box("Copy as Markdown", 0, 1), box("Title", 28, 2)]}},
        ]
        _, problems = visual.plan_review(results, [], ["Copy as Markdown"])
        self.assertEqual([p["page"] for p in problems], ["/gone/"])
        self.assertEqual(len(visual.plan_review(results, [])[1]), 2)

    def test_before_screenshots_must_be_opened_too(self):
        views = [{"before": ["b.png"], "after": ["a.png"]}]
        with self.assertRaises(visual.VisualError):
            visual.judge({"verdict": "pass", "canary": "1", "images_viewed": ["a.png"], "issues": []}, views, "1")

    def test_verdict_is_only_trusted_when_the_images_were_seen(self):
        views = [{"after": ["a.png"]}]
        good = {"verdict": "pass", "canary": "123", "images_viewed": [".organic-pr/screenshots/a.png"], "issues": []}
        self.assertEqual(visual.judge(visual.parse_verdict("text {\"x\": 1}\n" + json.dumps(good)), views, "123"), [])
        for bad in (None, {**good, "canary": "000"}, {**good, "images_viewed": []}):
            with self.assertRaises(visual.VisualError):
                visual.judge(bad, views, "123")
        self.assertEqual(len(visual.judge({**good, "verdict": "fail"}, views, "123")), 1)

    def test_check_fixes_then_passes_and_fails_closed(self):
        self.write("src/pages/features/index.astro", "<p>two</p>\n")
        issue = {"page": "/features/", "viewport": "mobile", "problem": "no gap", "fix": ""}
        with mock.patch.object(visual, "review", side_effect=[(["/features/"], [issue]), (["/features/"], [])]), \
                mock.patch.object(visual, "fix", return_value=True):
            outcome = visual.check(self.root, self.site)
        self.assertEqual((outcome["result"], len(outcome["fixed"])), ("pass", 1))
        with mock.patch.object(visual, "review", return_value=(["/features/"], [issue])), \
                mock.patch.object(visual, "fix", return_value=True):
            self.assertIn("no gap", visual.check(self.root, self.site)["reason"])
        with mock.patch.object(visual, "review", side_effect=visual.VisualError("boom")):
            self.assertEqual(visual.check(self.root, self.site)["result"], "fail")

    def test_a_fix_that_breaks_the_guard_is_undone(self):
        self.write("src/pages/features/index.astro", "<p>two</p>\n")
        self.write("src/pages/new.astro", "<p>new</p>\n")

        def agent(root, prompt, permissions):
            self.write("src/pages/features/index.astro", "<p>broken</p>\n")
            self.write("outside.txt", "not writable\n")
            return ""

        with mock.patch.object(visual, "run_agent", side_effect=agent):
            self.assertFalse(visual.fix(self.root, self.site, []))
        self.assertEqual((self.root / "src/pages/features/index.astro").read_text(), "<p>two</p>\n")
        self.assertTrue((self.root / "src/pages/new.astro").exists())
        self.assertFalse((self.root / "outside.txt").exists())


if __name__ == "__main__":
    unittest.main()
