"""Tests for the article writer: the gates, the script checks, the log and the summary email."""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import importlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["ORGANIC_DIR"] = "organic"
os.environ["ORGANIC_BRANCH_PREFIX"] = "organic"

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import organic_article  # noqa: E402
import organic_config  # noqa: E402
import organic_guard  # noqa: E402
import organic_notify  # noqa: E402
import organic_visual  # noqa: E402

TODAY = dt.date(2027, 1, 4)
CONTENT = "site/content"


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args], cwd=root, check=True, capture_output=True)


def site_config(root: Path, **article: object) -> dict:
    path = root / organic_config.SITE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "id": "t",
                "name": "Test",
                "base_url": "https://example.test",
                "gsc_site": "sc-domain:example.test",
                "plausible_site": "example.test",
                "content_dir": CONTENT,
                "agent": {"writable": [f"{organic_config.ORGANIC_DIR}/**", "site/**"]},
                "article": {"enabled": True, "merge_mode": "auto", "seeds": ["agents"], "min_words": 20, "forbidden": [{"pattern": "\u2014", "reason": "No em dashes"}], **article},
            }
        ),
        encoding="utf-8",
    )
    return organic_config.load_site_config(path)


def article_text(**overrides: str) -> str:
    values = {
        "title": "Context rot in long sessions",
        "description": "Context rot shows up as lost rules and repeated mistakes. Spot it and reset without losing progress.",
        "date": TODAY.isoformat(),
        "body": "Context rot makes long sessions worse. " + "Start a fresh session with a short note. " * 4,
        **overrides,
    }
    return (
        f"---\ntitle: '{values['title']}'\ndescription: '{values['description']}'\n"
        f"datePublished: {values['date']}\ndateModified: {values['date']}\n---\n\n{values['body']}\n"
    )


class Repo(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.site = site_config(self.root)
        (self.root / CONTENT).mkdir(parents=True)
        (self.root / CONTENT / "old-page.md").write_text(article_text(title="Old page"), encoding="utf-8")
        (self.root / ".gitignore").write_text(".organic-pr/\n", encoding="utf-8")
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "base")
        self.selected = {"slug": "context-rot", "keyword": "context rot", "volume": 1600, "kd": 31, "related": [], "sources": ["a", "b"], "shared_results": 0, "title": "Context rot"}

    def write_article(self, **overrides: str) -> None:
        (self.root / CONTENT / "context-rot.md").write_text(article_text(**overrides), encoding="utf-8")

    def problems(self) -> list[str]:
        return organic_article.problems_with(self.root, self.site, self.selected, TODAY)


class ScriptChecks(Repo):
    def test_a_good_article_passes(self) -> None:
        self.write_article()
        self.assertEqual(self.problems(), [])

    def test_touching_anything_else_fails(self) -> None:
        self.write_article()
        (self.root / CONTENT / "old-page.md").write_text("changed", encoding="utf-8")
        self.assertIn("exactly one new file", self.problems()[0])

    def test_date_description_keyword_and_forbidden_text(self) -> None:
        self.write_article(date="2027-01-01", description="short", title="Something else", body="Nothing about it \u2014 " * 10)
        found = " ".join(self.problems())
        for expected in ("datePublished", "description must be", "context", "No em dashes"):
            self.assertIn(expected, found)

    def test_a_table_wider_than_the_site_allows_fails(self) -> None:
        self.site["article"]["max_table_columns"] = 2
        self.write_article(body="Context rot, compared.\n\n| a | b | c |\n| --- | --- | --- |\n" + "word " * 30)
        self.assertIn("3 columns", self.problems()[0])

    def test_a_dead_external_link_fails(self) -> None:
        self.write_article(body="Context rot is real. [source](https://example.test/gone) " + "more words here " * 10)
        with mock.patch.object(organic_article, "fetch", return_value=(404, "")):
            self.assertIn("does not load", self.problems()[0])

    def test_internal_links_and_anchors_against_the_build(self) -> None:
        self.write_article(body="Context rot. [a](/articles/old-page/#here) [b](/articles/missing/) " + "word " * 30)
        dist = self.root / "dist" / "articles"
        for slug in ("old-page", "context-rot"):
            (dist / slug).mkdir(parents=True)
            (dist / slug / "index.html").write_text('<h2 id="other">x</h2>', encoding="utf-8")
        found = organic_article.broken_links(self.root, self.site, self.selected)
        self.assertEqual(len(found), 2)

    def test_the_weekly_run_cannot_add_an_article(self) -> None:
        self.write_article()
        problems = organic_guard.evaluate(self.root, self.site)["problems"]
        self.assertTrue(any("article writer" in problem for problem in problems), problems)


class Gates(Repo):
    def choose(self, shortlist: list, serps: dict) -> tuple:
        config = self.site["article"]
        candidates = [{"keyword": "context rot", "volume": 1600, "kd": 31}, {"keyword": "agent memory", "volume": 300, "kd": 10}]
        context = {"pages": [{"slug": "old-page"}], "siblings": ["the-agent-memory-guide"]}
        with mock.patch.object(organic_article, "serp_titles", side_effect=lambda keyword, _: serps.get(keyword, set())):
            return organic_article.choose(self.root, config, shortlist, candidates, context)

    def topic(self, **overrides: object) -> dict:
        return {"keyword": "context rot", "slug": "context-rot", "sources": [f"{CONTENT}/old-page.md", ".gitignore"], **overrides}

    def test_the_first_topic_that_passes_wins(self) -> None:
        serps = {"context rot": set("abcde"), "old page": {"a"}}
        chosen, rejected = self.choose([self.topic(keyword="unknown"), self.topic(related=["agent memory", "made up", "context rot"])], serps)
        self.assertEqual((chosen["volume"], chosen["shared_results"]), (1600, 1))
        self.assertEqual(chosen["related"], [{"keyword": "agent memory", "volume": 300}])
        self.assertIn("demand is unknown", rejected[0])

    def test_overlap_sources_and_other_sites_reject(self) -> None:
        same = set("abcde")
        cases = [
            (self.topic(), {"context rot": same, "old page": same}, "update that page"),
            (self.topic(), {}, "not enough search results"),
            (self.topic(sources=["missing.md", ".gitignore"]), {}, "does not exist"),
            (self.topic(sources=[".gitignore"]), {}, "fewer than two"),
            (self.topic(keyword="agent memory", slug="agent-memory"), {}, "already targets it"),
        ]
        for topic, serps, expected in cases:
            chosen, rejected = self.choose([topic], serps)
            self.assertIsNone(chosen)
            self.assertIn(expected, rejected[0])


class LogAndDigest(Repo):
    ROW = {"date": "2027-01-04", "page": "/articles/context-rot/", "title": "Context rot", "keyword": "context rot", "volume": "1600", "kd": "31", "related": ""}

    def log(self) -> list[dict[str, str]]:
        organic_article.append_row(organic_article.log_path(self.root), [self.ROW[field] for field in organic_article.LOG_FIELDS], organic_article.LOG_HEADER)
        return organic_article.read_log(organic_article.log_path(self.root))

    def test_one_article_per_iso_week(self) -> None:
        rows = self.log()
        self.assertIsNotNone(organic_article.published_this_week(rows, dt.date(2027, 1, 10)))
        self.assertIsNone(organic_article.published_this_week(rows, dt.date(2027, 1, 11)))

    def test_experiment_row_follows_the_table_columns(self) -> None:
        table = self.root / "EXPERIMENTS.md"
        table.write_text("| Date | Page | Lane | Change | Hypothesis | Baseline | Check on | Outcome |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n", encoding="utf-8")
        organic_article.append_experiment(table, self.ROW, TODAY)
        cells = [cell.strip() for cell in table.read_text(encoding="utf-8").splitlines()[-1].strip("|").split("|")]
        self.assertEqual((cells[0], cells[1], cells[2], cells[6]), ("2027-01-04", self.ROW["page"], "seo", "2027-02-01"))

    def test_summary_email_names_the_article_its_keyword_and_potential(self) -> None:
        blocks = organic_article.digest_blocks(self.log(), None, "success", self.site["base_url"], TODAY)
        subject, html_body, text = organic_notify.build_summary_email(
            site_name="Test", status="merged", report_week="2027-W01", email_summary="- x", needs_you=[], headline={}, link="https://example.test/pr", articles=blocks
        )
        self.assertIn("new article", subject)
        for expected in ("https://example.test/articles/context-rot/", "Focus keyword: context rot", "1,600 searches a month", "32 to 160 clicks"):
            self.assertIn(expected, text)
        self.assertIn("context-rot", html_body)

    def test_summary_says_why_there_is_no_article_or_that_one_waits(self) -> None:
        none = organic_article.digest_blocks([], {"status": "none", "reason": "nothing passed"}, "success", "https://x", TODAY)
        self.assertEqual((none[0]["title"], none[0]["lines"]), ("No new article this week", ["nothing passed"]))
        waiting = organic_article.digest_blocks([], {"status": "waiting", "pr_url": "https://pr", "reason": "visual", "row": self.ROW}, "success", "https://x", TODAY)
        self.assertEqual(waiting[0]["url"], "https://pr")
        failed = organic_article.digest_blocks([], None, "failure", "https://x", TODAY)
        self.assertIn("failed", failed[0]["title"])
        self.assertEqual(organic_article.digest_blocks([], None, "success", "https://x", TODAY), [])


class VisualRules(Repo):
    def test_article_runs_add_their_own_visual_rules(self) -> None:
        with mock.patch.dict(os.environ, {"ORGANIC_VISUAL_RULES": "ARTICLE_VISUAL.md"}):
            self.assertIn("This change is a new article", organic_visual.review_prompt(self.root, []))
        self.assertNotIn("This change is a new article", organic_visual.review_prompt(self.root, []))


class Parsed(Exception):
    pass


def workflow_files() -> list[Path]:
    engine = Path(__file__).resolve().parents[1]
    canonical = engine.parent / "workflows"
    if canonical.is_dir():
        return sorted(canonical.glob("*.yml"))
    for parent in engine.parents:  # installed in a site: <repo>/.github/workflows
        if (parent / ".github" / "workflows").is_dir():
            return sorted((parent / ".github" / "workflows").glob("organic-*.yml"))
    return []


def engine_calls(text: str) -> list[tuple[str, list[str]]]:
    """(script, argv) for every engine call, including the `article` and `get` shell helpers."""
    helpers = {"article": "article", "get": "config"}
    found: list[tuple[str, list[str]]] = []
    arrays: list[str] = []
    for line in text.replace("\\\n", " ").splitlines():
        array = re.search(r"\bargs(\+?)=\(([^)]*)\)", line)
        if array:
            arrays = (arrays if array[1] else []) + array[2].split()
        if re.match(r"\s*(article|get)\(\)", line):
            continue
        for call in re.finditer(r"engine/organic_(\w+)\.py|(?:^\s*|\$\()(article|get) ", line):
            rest = re.sub(r"\$\{\{.*?\}\}", "X", line[call.end() :])
            count = 1
            while count:
                rest, count = re.subn(r"\$\([^()]*\)", "X", rest)
            rest = re.sub(r"\$\{\w+:-([^}]*)\}", r"\1", rest)
            lexer = shlex.shlex(rest, posix=True, punctuation_chars=True)
            lexer.whitespace_split = True
            argv: list[str] = ["get"] if call[2] == "get" else []
            for token in lexer:
                if token and set(token) <= set("();<>|&"):  # "" is a real argument
                    break
                argv += arrays if token == "${args[@]}" else [token]
            found.append((call[1] or helpers[call[2]], argv))
    return found


class WorkflowCalls(Repo):
    def check(self, script: str, argv: list[str]) -> None:
        module = importlib.import_module(f"organic_{script}")
        if script == "config":
            with mock.patch.object(module, "default_config_path", return_value=self.root / organic_config.SITE_FILE):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(module.main(["organic_config.py", *argv]), 0)
            return
        parse = argparse.ArgumentParser.parse_args

        def parse_only(parser, args=None, namespace=None):
            raise Parsed(parse(parser, args, namespace))

        with mock.patch.object(argparse.ArgumentParser, "parse_args", parse_only), mock.patch.object(sys, "argv", [script, *argv]):
            with contextlib.redirect_stderr(io.StringIO()) as errors:
                try:
                    module.main(argv) if script != "report" else module.main()
                except Parsed as parsed:
                    args = parsed.args[0]
                except SystemExit:
                    self.fail(errors.getvalue())
        if getattr(args, "command", "") == "status" and script == "article":
            self.assertIsNotNone(args.status)

    def test_every_engine_call_in_the_workflows_parses(self) -> None:
        files = workflow_files()
        self.assertTrue(files, "no organic workflows found")
        calls = [(path.name, *call) for path in files for call in engine_calls(path.read_text(encoding="utf-8"))]
        self.assertIn("status", [argv[0] for _, script, argv in calls if script == "article"])
        for name, script, argv in calls:
            with self.subTest(workflow=name, script=script, argv=argv):
                self.check(script, argv)


class Secrets(unittest.TestCase):
    def test_agents_only_get_the_cursor_key(self) -> None:
        with mock.patch.dict(os.environ, {"DATAFORSEO_PASSWORD": "p", "RESEND_API_KEY": "r", "AGENT_KEY": "c", "KEY": "k", "SOME_TOKEN": "t"}):
            env = organic_article.agent_env()
        self.assertEqual(env["CURSOR_API_KEY"], "c")
        for name in ("DATAFORSEO_PASSWORD", "RESEND_API_KEY", "AGENT_KEY", "SOME_TOKEN"):
            self.assertNotIn(name, env)


if __name__ == "__main__":
    unittest.main()
