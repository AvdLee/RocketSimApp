"""Course lifecycle email lane.

The product repo owns sending and measuring. Its report command prints counts as JSON; this module adds that
to the weekly report and guards what the agent may change in the email files.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shlex
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

REPORT_TIMEOUT = 900
STALE_AFTER_DAYS = 8
URL = re.compile(r"https?://[^\s)>\]\"']+")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
FORBIDDEN = (
    (re.compile(r"[$€£]|\b(?:USD|EUR)\b"), "a price"),
    (
        re.compile(r"\b(?:last chance|hurry|limited time|expires?|ends (?:today|tonight|soon)|only today|act now|don't miss)\b", re.I),
        "urgency wording",
    ),
    (re.compile(r"[—–]"), "a dash character"),
    (re.compile(r"[\"“”]"), "quoted text, which reads as a testimonial or quote"),
)


def build_section(root: Path, lane: dict[str, Any]) -> dict[str, Any]:
    try:
        result = subprocess.run(
            shlex.split(lane["report_command"]),
            cwd=root,
            capture_output=True,
            text=True,
            timeout=REPORT_TIMEOUT,
            check=False,
        )
        if result.returncode != 0:
            lines = result.stderr.strip().splitlines()
            return {"status": "unavailable", "reason": lines[-1][:200] if lines else f"exit {result.returncode}"}
        section = json.loads(result.stdout)
        if not isinstance(section, dict):
            raise ValueError("the report command did not print a JSON object")
        generated = section.get("generated_on")
        if generated and (dt.date.today() - dt.date.fromisoformat(generated)).days > STALE_AFTER_DAYS:
            return {"status": "unavailable", "reason": f"the course email job has not reported since {generated}"}
        return section
    except (OSError, subprocess.TimeoutExpired, ValueError) as error:
        return {"status": "unavailable", "reason": f"{type(error).__name__}: {error}"[:200]}


def render_markdown(section: Any) -> list[str]:
    if not isinstance(section, dict) or section.get("status") != "ok":
        return []
    students = section.get("students", {})
    lines = [
        "",
        "## Course emails",
        "",
        "Students: " + ", ".join(f"{name.replace('_', ' ')} {value}" for name, value in students.items()),
        "",
        *([f"**The course email job failed:** {', '.join(section['failed_steps'])}", ""] if section.get("failed_steps") else []),
        "| Email | Recipients | Clicks | Unsubscribes | Since last change | May rewrite |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for email in section.get("emails", []):
        note = " (pause suggested)" if email.get("pause_suggested") else ""
        note += " (paused)" if email.get("paused") else ""
        note += " (not in Kit yet)" if email.get("in_kit") is False else ""
        lines.append(
            f"| {email['journey']}{note} | {email['recipients']} | {email['clicks']} | {email['unsubscribes']} "
            f"| {email['recipients_since_change']} | {'yes' if email['eligible_for_rewrite'] else 'no'} |"
        )
    lines += ["", "| Nudge | Sent | Active within 14 days | Held out | Active within 14 days |", "| --- | ---: | ---: | ---: | ---: |"]
    for row in section.get("nudges", []):
        lines.append(
            f"| {row['journey']} | {row['sent']} | {row['sent_active_within_14d']} "
            f"| {row['holdout']} | {row['holdout_active_within_14d']} |"
        )
    stops = section.get("stopped_after_lecture", [])
    if stops:
        lines += ["", "Where stalled students stopped:"]
        lines += [f"- {row['lecture']}: {row['students']}" for row in stops]
    return lines


def _split(text: str) -> tuple[dict[str, str], str]:
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not match:
        return {}, text
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    return meta, match.group(2)


def _previous(root: Path, path: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), "show", f"HEAD:{path}"], capture_output=True, text=True, check=True
    ).stdout


def _eligible(root: Path, report_path: str) -> set[str]:
    try:
        section = json.loads((root / report_path).read_text(encoding="utf-8")).get("lifecycle", {})
        return {email["file"] for email in section.get("emails", []) if email.get("eligible_for_rewrite")}
    except (OSError, ValueError, AttributeError, KeyError):
        return set()


def check(root: Path, files: dict[str, str], lane: dict[str, Any], report_path: str) -> tuple[list[str], list[str]]:
    """Return (problems that block the run, reasons a person must merge it)."""
    prefix = lane["emails_dir"].rstrip("/") + "/"
    problems: list[str] = []
    reasons: list[str] = []
    rewritten: list[str] = []
    eligible = _eligible(root, report_path)
    for path, status in sorted(files.items()):
        if not path.startswith(prefix):
            continue
        if status != "M":
            reasons.append(f"it adds or removes a course email: {path}")
            continue
        old_meta, old_body = _split(_previous(root, path))
        new_meta, new_body = _split((root / path).read_text(encoding="utf-8"))
        if old_meta.get("paused") != new_meta.get("paused"):
            reasons.append(f"it pauses or resumes a course email: {path}")
        old = "\n".join([old_meta.get("subject", ""), old_meta.get("preview", ""), old_body.strip()])
        new = "\n".join([new_meta.get("subject", ""), new_meta.get("preview", ""), new_body.strip()])
        if old == new:
            continue
        rewritten.append(path)
        if path not in eligible:
            problems.append(f"{path} has not had 28 days and 100 recipients since its last change")
        if Counter(URL.findall(old)) != Counter(URL.findall(new)):
            problems.append(f"Links must stay exactly the same in {path}")
        old_text, new_text = URL.sub("", old), URL.sub("", new)
        # Liquid such as `default: "developer"` is not copy.
        old_text, new_text = (re.sub(r"\{\{.*?\}\}", "", t) for t in (old_text, new_text))
        added_numbers = set(NUMBER.findall(new_text)) - set(NUMBER.findall(old_text))
        if added_numbers:
            problems.append(f"New numbers in {path}: {', '.join(sorted(added_numbers))}")
        for pattern, label in FORBIDDEN:
            if len(pattern.findall(new_text)) > len(pattern.findall(old_text)):
                problems.append(f"{path} adds {label}")
    if len(rewritten) > 1:
        problems.append("Rewrite at most one course email per run: " + ", ".join(rewritten))
    return problems, reasons
