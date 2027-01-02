#!/usr/bin/env python3
"""Deterministic gate between the organic agent and git.

The agent only edits files. This script decides whether those edits may be committed, and
whether they are site changes (pull request) or notes only (commit straight to main).
It runs outside the agent, so the limits cannot be argued away in a prompt.

Conversion runs (lane enabled and a new `conversion` experiment row, a `lane.paths` file or a
`lane.markers` line) may merge automatically when `conversion.lane.merge_mode` is `auto`, but
only with a complete `## Conversion changes` section in the pull request body.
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
import organic_lifecycle  # noqa: E402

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


def _row_key(line: str) -> tuple[str, str]:
    cells = [cell.strip().casefold() for cell in line.strip().strip("|").split("|")]
    return (cells[0] if cells else "", cells[1] if len(cells) > 1 else "")


def new_conversion_rows(root: Path, files: dict[str, str]) -> list[str]:
    """New `conversion` rows in organic/EXPERIMENTS.md (an edited row, such as a filled-in outcome, is not new).

    Content edits (copy near a call to action) carry no marker a regex can see, so the experiment
    row is the signal. A new row with that lane makes the run a conversion run.
    """
    path = f"{organic_config.ORGANIC_DIR}/EXPERIMENTS.md"
    if path not in files or files[path] == "D":
        return []
    try:
        lines = added_lines(root, path, files[path])
        removed = removed_lines(root, path) if files[path] == "M" else []
    except (UnicodeDecodeError, GuardError):
        return []
    existing = {_row_key(line) for line in removed if DECLARED_CONVERSION_ROW.match(line)}
    return [line for line in lines if DECLARED_CONVERSION_ROW.match(line) and _row_key(line) not in existing]


def declared_conversion(root: Path, files: dict[str, str]) -> bool:
    return bool(new_conversion_rows(root, files))


# `## Conversion changes`: one block per change, each starting with `Page:`.
CONVERSION_SECTION = "Conversion changes"
CHANGE_FIELDS: dict[str, tuple[str, ...]] = {
    "page": ("page or component", "page/component", "component", "page"),
    "kpi": ("kpi id", "kpi"),
    "change": ("what changed", "change"),
    "hypothesis": ("hypothesis",),
    "read": ("read on", "read after", "check on", "read"),
    "revert": ("how to revert", "revert"),
}
FIELD_TITLES = {"page": "Page", "kpi": "KPI", "change": "Change", "hypothesis": "Hypothesis", "read": "Read on", "revert": "Revert"}
_FIELD_LINE = re.compile(
    r"^(?P<label>" + "|".join(re.escape(alias) for aliases in CHANGE_FIELDS.values() for alias in aliases) + r")\s*:\s*(?P<value>.*)$",
    re.IGNORECASE,
)
_PLACEHOLDER_WORDS = re.compile(r"^(?:todo|tbd|n/?a)$", re.IGNORECASE)
NOTHING = re.compile(r"^(?:none|nothing|no conversion change)", re.IGNORECASE)


def is_placeholder(value: str) -> bool:
    """Empty, a template slot such as `<before> -> <after>`, or TODO/TBD/n/a."""
    text = re.sub(r"<[^<>]*>", "", value).strip()
    return not re.search(r"[A-Za-z0-9]", text) or bool(_PLACEHOLDER_WORDS.match(text))


def section_lines(body: str, heading: str) -> list[str] | None:
    match = re.search(rf"^## {re.escape(heading)}\s*$", body, re.MULTILINE)
    if not match:
        return None
    rest = body[match.end() :]
    following = re.search(r"\n## ", rest)
    return [line.rstrip() for line in (rest[: following.start()] if following else rest).splitlines()]


def _field_of(label: str) -> str:
    label = label.casefold()
    return next(field for field, aliases in CHANGE_FIELDS.items() if label in aliases)


def parse_conversion_changes(body: str) -> list[dict[str, str]] | None:
    """Changes listed under `## Conversion changes` as {field: text}, None when the section is missing.

    Lines may be bullets, numbered or bold (`- **Page:** /x`). A line without a label continues the
    previous field. A field before the first `Page:` starts an unnamed change (reported as incomplete).
    """
    lines = section_lines(body, CONVERSION_SECTION)
    if lines is None:
        return None
    changes: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    last = ""
    for raw in lines:
        text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", raw).replace("**", "").replace("__", "").strip()
        if not text or text.startswith("#"):
            continue
        match = _FIELD_LINE.match(text)
        if match:
            field = _field_of(match.group("label"))
            if current is None or field == "page" or field in current:
                current = {}
                changes.append(current)
            current[field] = match.group("value").strip()
            last = field
        elif current is not None and last:
            current[last] = f"{current[last]} {text}".strip()
        else:
            changes.append({"_text": text})
            current, last = None, ""
    return changes


def validate_conversion_changes(body: str, kpi_ids: list[str]) -> list[str]:
    """The owner must see exactly what a conversion run changed, for which KPI and how to undo it."""
    changes = parse_conversion_changes(body)
    where = f"PR body section '## {CONVERSION_SECTION}'"
    if changes is None:
        return [f"{where} is missing: a conversion run must list every conversion change"]
    real = [change for change in changes if "_text" not in change]
    loose = [change["_text"] for change in changes if "_text" in change]
    if not real:
        if not loose or all(NOTHING.match(text) or is_placeholder(text) for text in loose):
            return [f"{where} is empty or a placeholder: list every conversion change (Page, KPI, Change, Hypothesis, Read on, Revert)"]
        return [f"{where} has no change in the expected format: start each change with 'Page:'"]
    problems: list[str] = []
    id_pattern = re.compile(r"(?<![\w-])(" + "|".join(re.escape(kpi_id) for kpi_id in kpi_ids) + r")(?![\w-])") if kpi_ids else None
    for number, change in enumerate(real, 1):
        name = f"Conversion change {number}" + (f" ({change['page'][:60]})" if change.get("page") else "")
        missing = [FIELD_TITLES[field] for field in CHANGE_FIELDS if is_placeholder(change.get(field, ""))]
        if missing:
            problems.append(f"{name}: missing or placeholder {', '.join(missing)}")
            continue
        kpi = change["kpi"]
        if id_pattern is None or not id_pattern.search(kpi):
            problems.append(f"{name}: KPI must name a configured KPI id ({', '.join(kpi_ids) or 'none configured'})")
        if not re.search(r"\d+(?:[.,]\d+)?\s?%", kpi):
            problems.append(f"{name}: KPI needs the baseline rate, for example 1.4%")
        if not re.search(r"\d{4}-\d{2}-\d{2}|\d+\s*days?\b", kpi, re.IGNORECASE):
            problems.append(f"{name}: KPI needs the baseline window, for example 2026-11-16 to 2026-12-13")
        if "->" not in change["change"] and "\u2192" not in change["change"]:
            problems.append(f"{name}: Change must read before -> after")
        if not re.search(r"\d{4}-\d{2}-\d{2}", change["read"]):
            problems.append(f"{name}: Read on needs the date the result is read (YYYY-MM-DD)")
    return problems


def conversion_files(root: Path, files: dict[str, str], lane: dict[str, Any]) -> list[str]:
    """Changed files that belong to the conversion lane: they match `paths` or add a line matching `markers`."""
    markers = [re.compile(pattern) for pattern in lane["markers"]]
    found: list[str] = []
    for path, status in sorted(files.items()):
        if path.startswith(f"{organic_config.ORGANIC_DIR}/"):
            continue
        if matches_any(path, lane["paths"]):
            found.append(path)
            continue
        if markers and status != "D":
            try:
                lines = added_lines(root, path, status)
            except UnicodeDecodeError:
                continue
            if any(marker.search(line) for line in lines for marker in markers):
                found.append(path)
    return found


def conversion_touched(root: Path, files: dict[str, str], lane: dict[str, Any]) -> bool:
    return declared_conversion(root, files) or bool(conversion_files(root, files, lane))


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
    content = str(site.get("content_dir") or "").rstrip("/")
    if content and site.get("article", {}).get("enabled"):
        for path, status in sorted(files.items()):
            if status == "A" and path.startswith(f"{content}/") and path.endswith((".md", ".mdx")):
                problems.append(f"New articles come from the article writer, not the weekly run: {path}")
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
    locked: list[str] = []
    if touched:
        # The page lock protects the pages a conversion change touches. SEO edits in the same pull
        # request (titles, llms.txt, articles) must not lock it. A conversion run that only declares
        # itself in EXPERIMENTS.md, without a detectable conversion file, keeps the whole-diff lock.
        lockable = {path: files[path] for path in conversion_files(root, files, lane)} or files
        locked = locked_files(root, lockable, int(lane["page_lock_days"]))
    review_reasons: list[str] = []
    kpi_ids = [kpi["id"] for kpi in organic_config.conversion_kpis(conversion)]
    if lane["enabled"] and touched:
        body_path = root / PR_DIR / "body.md"
        if body_path.is_file():
            problems.extend(validate_conversion_changes(body_path.read_text(encoding="utf-8"), kpi_ids))
        if lane["merge_mode"] != "auto":
            review_reasons.append("it changes conversion elements and this site's conversion lane is set to manual review")
        if locked:
            review_reasons.append(
                f"it changes files that an earlier organic pull request changed within {lane['page_lock_days']} days: "
                + ", ".join(locked[:5])
            )
    site_changes = sorted(
        path for path in files if not path.startswith(f"{organic_config.ORGANIC_DIR}/")
    )
    lifecycle = site["lifecycle"]
    if lifecycle["enabled"]:
        blocked, reasons = organic_lifecycle.check(
            root, files, lifecycle, f"{organic_config.ORGANIC_DIR}/reports/latest.json"
        )
        problems.extend(blocked)
        review_reasons.extend(reasons)
    return {
        "ok": not problems,
        "problems": problems,
        "files": len(files),
        "new_files": new_files,
        "changed_lines": lines,
        "site_changes": site_changes,
        "quiet": not site_changes,
        "conversion_touched": touched,
        "conversion_kpis": kpi_ids,
        "locked_files": locked,
        "needs_review": bool(review_reasons),
        "review_reasons": review_reasons,
        # Whether the workflow will merge on its own once the site checks pass.
        "auto_merge": not problems and not review_reasons and site["merge"]["mode"] == "auto",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=organic_config.default_root())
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
            handle.write(f"auto_merge={'true' if result['auto_merge'] else 'false'}\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
