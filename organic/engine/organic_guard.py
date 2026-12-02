#!/usr/bin/env python3
"""Deterministic gate between the organic agent and git.

The agent only edits files. This script decides whether those edits may be committed, and
whether they are site changes (pull request) or notes only (commit straight to main).
It runs outside the agent, so the limits cannot be argued away in a prompt.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import organic_config  # noqa: E402

PR_DIR = ".organic-pr"


class GuardError(RuntimeError):
    """Raised when the working tree cannot be inspected."""


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """`**` crosses directories, `*` and `?` stay inside one path segment."""
    out = ""
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if pattern.startswith("**/", index):
            out += "(?:.*/)?"
            index += 3
        elif pattern.startswith("**", index):
            out += ".*"
            index += 2
        elif char == "*":
            out += "[^/]*"
            index += 1
        elif char == "?":
            out += "[^/]"
            index += 1
        else:
            out += re.escape(char)
            index += 1
    return re.compile(f"^{out}$")


def matches_any(path: str, patterns: list[str]) -> bool:
    return any(glob_to_regex(pattern).match(path) for pattern in patterns)


def run_git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise GuardError(f"git {' '.join(args)} failed: {result.stderr.strip()[:200]}")
    return result.stdout


def changed_files(root: Path) -> dict[str, str]:
    """Map path to status (`A` added or untracked, `M` modified, `D` deleted)."""
    output = run_git(root, "status", "--porcelain", "--untracked-files=all", "-z")
    result: dict[str, str] = {}
    entries = [entry for entry in output.split("\0") if entry]
    index = 0
    while index < len(entries):
        entry = entries[index]
        code, path = entry[:2], entry[3:]
        if code[0] in "RC":
            # Renames list the old path as the next entry: treat as delete plus add.
            result[entries[index + 1]] = "D"
            index += 1
            result[path] = "A"
        elif "D" in code:
            result[path] = "D"
        elif "?" in code or "A" in code:
            result[path] = "A"
        else:
            result[path] = "M"
        index += 1
    return result


def changed_line_count(root: Path, files: dict[str, str]) -> int:
    total = 0
    numstat = run_git(root, "diff", "--numstat", "HEAD")
    tracked = set()
    for line in numstat.splitlines():
        added, removed, path = line.split("\t", 2)
        tracked.add(path)
        if added != "-":
            total += int(added) + int(removed)
    for path, status in files.items():
        if status == "A" and path not in tracked:
            try:
                total += len((root / path).read_text(encoding="utf-8").splitlines())
            except (OSError, UnicodeDecodeError):
                total += 1
    return total


def added_lines(root: Path, path: str, status: str) -> list[str]:
    """Lines the agent added to one file (all lines for a new file)."""
    if status == "A" and not run_git(root, "ls-files", "--", path).strip():
        try:
            return (root / path).read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            return []
    diff = run_git(root, "diff", "-U0", "HEAD", "--", path)
    return [line[1:] for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++")]


def forbidden_additions(root: Path, files: dict[str, str], rules: list[dict[str, str]]) -> list[str]:
    """Content rules a path glob cannot express, such as never adding `published: true`."""
    problems: list[str] = []
    for rule in rules:
        matcher = re.compile(rule["pattern"])
        for path, status in sorted(files.items()):
            if status == "D" or not matches_any(path, [rule["glob"]]):
                continue
            if any(matcher.search(line) for line in added_lines(root, path, status)):
                problems.append(f"Forbidden addition in {path}: {rule.get('reason', rule['pattern'])}")
    return problems


def validate_pr_files(root: Path) -> list[str]:
    problems: list[str] = []
    title = root / PR_DIR / "title.txt"
    body = root / PR_DIR / "body.md"
    if not title.is_file() or not title.read_text(encoding="utf-8").strip():
        problems.append(f"Missing {PR_DIR}/title.txt")
    if not body.is_file():
        problems.append(f"Missing {PR_DIR}/body.md")
        return problems
    text = body.read_text(encoding="utf-8")
    if not text.lstrip().startswith("## Email summary"):
        problems.append("PR body must start with '## Email summary'")
    if "## Needs you" not in text:
        problems.append("PR body needs a '## Needs you' section")
    return problems


def evaluate(root: Path, site: dict[str, Any]) -> dict[str, Any]:
    agent = site["agent"]
    files = {
        path: status
        for path, status in changed_files(root).items()
        if not path.startswith(f"{PR_DIR}/")
    }
    problems: list[str] = []
    for path, status in sorted(files.items()):
        if matches_any(path, agent["protected"]):
            problems.append(f"Protected path changed: {path}")
        elif not matches_any(path, agent["writable"]):
            problems.append(f"Path outside the writable list changed: {path}")
        if status == "D" and not path.startswith(f"{organic_config.ORGANIC_DIR}/") and not agent.get("allow_delete", False):
            problems.append(f"Deleting site files is not allowed: {path}")
    new_files = sum(1 for status in files.values() if status == "A")
    lines = changed_line_count(root, files) if files else 0
    if len(files) > agent["max_files"]:
        problems.append(f"Too many files changed: {len(files)} > {agent['max_files']}")
    if new_files > agent["max_new_files"]:
        problems.append(f"Too many new files: {new_files} > {agent['max_new_files']}")
    if lines > agent["max_changed_lines"]:
        problems.append(f"Too many changed lines: {lines} > {agent['max_changed_lines']}")
    problems.extend(forbidden_additions(root, files, agent.get("forbidden_additions", [])))
    problems.extend(validate_pr_files(root))
    site_changes = sorted(
        path for path in files if not path.startswith(f"{organic_config.ORGANIC_DIR}/")
    )
    return {
        "ok": not problems,
        "problems": problems,
        "files": len(files),
        "new_files": new_files,
        "changed_lines": lines,
        "site_changes": site_changes,
        "quiet": not site_changes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--github-output", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        site = organic_config.load_site_config(args.root / organic_config.SITE_FILE)
        result = evaluate(args.root, site)
    except (organic_config.ConfigError, GuardError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    if args.github_output:
        with args.github_output.open("a", encoding="utf-8") as handle:
            handle.write(f"quiet={'true' if result['quiet'] else 'false'}\n")
            handle.write(f"ok={'true' if result['ok'] else 'false'}\n")
            handle.write(f"files={result['files']}\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
