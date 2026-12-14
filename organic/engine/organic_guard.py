#!/usr/bin/env python3
"""Deterministic gate between the organic agent and git.

The agent only edits files. This script decides whether those edits may be committed, and
whether they are site changes (pull request) or notes only (commit straight to main).
It runs outside the agent, so the limits cannot be argued away in a prompt.
"""

from __future__ import annotations

import argparse
from collections import Counter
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


def _rule_globs(rule: dict[str, Any]) -> list[str]:
    glob = rule.get("globs", rule.get("glob", []))
    return [glob] if isinstance(glob, str) else list(glob)


def _normalise_token(token: str) -> str:
    return " ".join(token.casefold().split())


def token_exists_in_repo(root: Path, token: str, paths: list[str]) -> bool:
    """Whether a token already appears in the committed files under `paths` (fixed string, case-insensitive)."""
    result = subprocess.run(
        ["git", "grep", "-F", "-i", "-q", "-e", token, "HEAD", "--", *paths],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0


def forbidden_additions(root: Path, files: dict[str, str], rules: list[dict[str, Any]]) -> list[str]:
    """Content rules a path glob cannot express, such as never adding `published: true`.

    Rule keys: `glob` (string) or `globs` (list), `pattern` (regex), `reason`.
    Optional `allow_existing`: a match is tolerated when the same text already exists in the
    committed files under `existing_in` (default `["."]`), so existing numbers and phrases may be
    kept or moved but never invented.
    """
    problems: list[str] = []
    for rule in rules:
        matcher = re.compile(rule["pattern"])
        allow_existing = bool(rule.get("allow_existing", False))
        existing_in = list(rule.get("existing_in", ["."]))
        for path, status in sorted(files.items()):
            if status == "D" or not matches_any(path, _rule_globs(rule)):
                continue
            for line in added_lines(root, path, status):
                hits = [match.group(0) for match in matcher.finditer(line)]
                if allow_existing:
                    hits = [hit for hit in hits if not token_exists_in_repo(root, hit, existing_in)]
                if hits:
                    problems.append(f"Forbidden addition in {path}: {rule.get('reason', rule['pattern'])}")
                    break
    return problems


def removed_lines(root: Path, path: str) -> list[str]:
    diff = run_git(root, "diff", "-U0", "HEAD", "--", path)
    return [line[1:] for line in diff.splitlines() if line.startswith("-") and not line.startswith("---")]


def forbidden_removals(root: Path, files: dict[str, str], rules: list[dict[str, Any]]) -> list[str]:
    """Locked wording: text matching `pattern` may not disappear from the files under `glob`.

    By default a match removed from a line is tolerated when the same text is still among the
    file's added lines (the line was edited around it or moved). With `strict: true` any removed
    line that matches blocks the change. Weakening that keeps the matched words (adding "unless")
    cannot be detected here, so locked pages stay owner-reviewed in `manual` merge mode.
    """
    problems: list[str] = []
    for rule in rules:
        matcher = re.compile(rule["pattern"])
        strict = bool(rule.get("strict", False))
        for path, status in sorted(files.items()):
            if status == "A" and not run_git(root, "ls-files", "--", path).strip():
                continue
            if not matches_any(path, _rule_globs(rule)):
                continue
            removed = removed_lines(root, path)
            kept = {_normalise_token(m.group(0)) for line in added_lines(root, path, "M") for m in matcher.finditer(line)}
            lost = False
            for line in removed:
                for match in matcher.finditer(line):
                    if strict or _normalise_token(match.group(0)) not in kept:
                        lost = True
            if lost:
                problems.append(f"Locked wording removed in {path}: {rule.get('reason', rule['pattern'])}")
    return problems


def tracking_matches(text: str, patterns: list[str]) -> Counter[str]:
    found: Counter[str] = Counter()
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            found[match.group(0)] += 1
    return found


def protected_tracking(root: Path, files: dict[str, str], patterns: list[str]) -> list[str]:
    """The measuring instrument must survive: every HEAD match stays at least as often. Additions are fine."""
    problems: list[str] = []
    if not patterns:
        return problems
    for path, status in sorted(files.items()):
        if status == "A":
            continue
        try:
            before = run_git(root, "show", f"HEAD:{path}")
            after = "" if status == "D" else (root / path).read_text(encoding="utf-8")
        except (GuardError, UnicodeDecodeError):
            continue
        except OSError:
            after = ""
        now = tracking_matches(after, patterns)
        for match, count in sorted(tracking_matches(before, patterns).items()):
            if now[match] < count:
                problems.append(f"Tracking changed in {path}: {match} removed or altered")
    return problems


DECLARED_CONVERSION_ROW = re.compile(r"^\|[^|]*\|[^|]*\|\s*conversion\s*\|", re.IGNORECASE)


def declared_conversion(root: Path, files: dict[str, str]) -> bool:
    """The agent logs every conversion experiment in organic/EXPERIMENTS.md with Lane `conversion`.

    Content edits (copy near a call to action) carry no marker a regex can see, so the experiment
    row is the signal. A new row with that lane makes the run a conversion run.
    """
    path = f"{organic_config.ORGANIC_DIR}/EXPERIMENTS.md"
    if path not in files or files[path] == "D":
        return False
    try:
        lines = added_lines(root, path, files[path])
    except UnicodeDecodeError:
        return False
    return any(DECLARED_CONVERSION_ROW.match(line) for line in lines)


def conversion_touched(root: Path, files: dict[str, str], lane: dict[str, Any]) -> bool:
    if declared_conversion(root, files):
        return True
    markers = [re.compile(pattern) for pattern in lane["markers"]]
    for path, status in sorted(files.items()):
        if path.startswith(f"{organic_config.ORGANIC_DIR}/"):
            continue
        if matches_any(path, lane["paths"]):
            return True
        if markers and status != "D":
            try:
                lines = added_lines(root, path, status)
            except UnicodeDecodeError:
                continue
            if any(marker.search(line) for line in lines for marker in markers):
                return True
    return False


def locked_files(root: Path, files: dict[str, str], days: int) -> list[str]:
    """Current changes to files that earlier organic commits (weekly PR squash or log commits) changed recently."""
    log = run_git(
        root, "log", f"--since={days}.days", "--format=", "--name-only", "-E", "--grep=^(Organic|organic-log)"
    )
    recent = {line for line in log.splitlines() if line}
    return sorted(
        path for path in files if not path.startswith(f"{organic_config.ORGANIC_DIR}/") and path in recent
    )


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
    problems.extend(forbidden_removals(root, files, agent.get("forbidden_removals", [])))
    conversion = site["conversion"]
    lane = conversion["lane"]
    problems.extend(protected_tracking(root, files, lane["protected_tracking"]))
    problems.extend(validate_pr_files(root))
    touched = conversion_touched(root, files, lane)
    locked = locked_files(root, files, int(lane["page_lock_days"])) if touched else []
    review_reasons: list[str] = []
    if lane["enabled"] and touched:
        if lane["merge_mode"] != "auto":
            review_reasons.append("it changes conversion elements, which the owner reviews before merging")
        if locked:
            review_reasons.append(
                f"it changes files that an earlier organic pull request changed within {lane['page_lock_days']} days: "
                + ", ".join(locked[:5])
            )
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
        "conversion_touched": touched,
        "locked_files": locked,
        "needs_review": bool(review_reasons),
        "review_reasons": review_reasons,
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
            handle.write(f"conversion={'true' if result['conversion_touched'] else 'false'}\n")
            handle.write(f"needs_review={'true' if result['needs_review'] else 'false'}\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
