#!/usr/bin/env python3
"""Visual check of the organic agent's changes: site checks prove a change builds, not that it looks right.

When a run changes something visible, the affected pages are screenshotted on the live site (before)
and on the local build (after), desktop and mobile. A fresh reviewer agent that did not write the
change judges them. On a failure the writing agent gets two attempts to fix it. A change that still
fails, or that could not be checked, is never merged automatically.

    organic_visual.py needed     prints true when the working tree holds a visual change
    organic_visual.py run        screenshot, review and fix (`--no-fix` only reviews)

`run` expects built output from the site checks. It reads AGENT_KEY (the Cursor key), ORGANIC_AGENT_MODEL,
ORGANIC_PLAYWRIGHT_DIR and, optionally, ORGANIC_AGENT_PROMPT (the run's agent prompt, reused for fixes)
and ORGANIC_GUARD_JSON (rewritten after a successful fix).
"""

from __future__ import annotations

import argparse
import contextlib
import difflib
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Iterator

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
import organic_config  # noqa: E402
import organic_guard  # noqa: E402

SHOTS = f"{organic_guard.PR_DIR}/screenshots"
VISUAL_PATHS = [f"**/*.{ext}" for ext in ("astro", "tsx", "jsx", "vue", "svelte", "css", "scss", "html", "liquid")]
# Markdown is prose unless the added line brings layout: a component, HTML, an image or a table.
MARKDOWN_MARKUP = re.compile(r"^\s*(?:<[A-Za-z/]|!\[|\|)")
TILES_PER_VIEW = 6
FIX_ATTEMPTS = 2
PORT = 4399
MIN_GAP = 12  # CSS pixels between two separate blocks
SECRET_NAME = re.compile(r"(?:^|_)(?:KEY|TOKEN|SECRET|PASSWORD|JSON)$")


class VisualError(RuntimeError):
    """The pages could not be checked. That counts as a failed check."""


def site_files(root: Path) -> dict[str, str]:
    return {
        path: status
        for path, status in organic_guard.changed_files(root).items()
        if not path.startswith((f"{organic_guard.PR_DIR}/", f"{organic_config.ORGANIC_DIR}/", ".cursor/"))
    }


def visual_files(root: Path, site: dict[str, Any]) -> list[str]:
    files = site_files(root)
    patterns = site["visual"]["paths"] or VISUAL_PATHS
    lane = site["conversion"]["lane"]
    found = []
    for path, status in sorted(files.items()):
        if organic_guard.matches_any(path, patterns):
            found.append(path)
            continue
        lifecycle = site["lifecycle"]
        if lifecycle["enabled"] and path.startswith(lifecycle["emails_dir"].rstrip("/") + "/"):
            continue  # Course emails are not pages on the site.
        if path.endswith((".md", ".mdx")) and status != "D":
            changed = organic_guard.added_lines(root, path, status) + organic_guard.removed_lines(root, path)
            if any(MARKDOWN_MARKUP.match(line) for line in changed):
                found.append(path)
                continue
        if lane["enabled"] and not path.endswith(".txt") and organic_guard.conversion_files(root, {path: status}, lane):
            found.append(path)
    return found


def static_route(path: str) -> str | None:
    """`docs/src/pages/features/index.astro` -> `/features/`. None for dynamic routes and error pages."""
    match = re.search(r"(?:^|/)src/pages/(.+)\.(?:astro|mdx?)$", path)
    if not match or "[" in match.group(1) or match.group(1) in ("404", "500"):
        return None
    route = re.sub(r"(^|/)index$", r"\1", match.group(1)).strip("/")
    return f"/{route}/" if route else "/"


def guessed_route(path: str) -> str | None:
    match = re.search(r"(?:^|/)content/blog/([^/]+?)(?:/index)?\.mdx?$", path)
    return f"/blog/{match.group(1)}/" if match else static_route(path)


def smoke_pages(site: dict[str, Any]) -> list[str]:
    return [path for path in site["smoke_urls"] if not re.search(r"\.[a-z]+$", path)]


def declared_pages(root: Path) -> list[str]:
    """Pages the writing agent listed, in pages.txt and in the `Page:` lines of the conversion changes."""
    found: list[str] = []
    listed = root / organic_guard.PR_DIR / "pages.txt"
    if listed.is_file():
        found += listed.read_text(encoding="utf-8").split()
    body = root / organic_guard.PR_DIR / "body.md"
    if body.is_file():
        for change in organic_guard.parse_conversion_changes(body.read_text(encoding="utf-8")) or []:
            found += change.get("page", "").split()[:1]
    return [item.strip("`,") for item in found if item.strip("`,").startswith("/")]


def pages_for(root: Path, site: dict[str, Any], files: list[str]) -> list[str]:
    pages = declared_pages(root) + [route for route in map(guessed_route, files) if route]
    # A shared component or stylesheet shows up on pages nobody named.
    if not pages or any(not guessed_route(path) for path in files):
        pages += smoke_pages(site)
    return list(dict.fromkeys(pages))[: site["visual"]["max_pages"]] or ["/"]


def changed_ranges(before: list[list[int]], after: list[list[int]]) -> list[tuple[int, int]]:
    """Pixel rows of `after` that differ from `before`, from run-length encoded row hashes."""
    starts = [0]
    for _, count in after:
        starts.append(starts[-1] + count)
    matcher = difflib.SequenceMatcher(None, [tuple(run) for run in before], [tuple(run) for run in after], autojunk=False)
    return [(starts[low], starts[high]) for tag, _, _, low, high in matcher.get_opcodes() if tag != "equal"]


def select_tiles(tiles: list[dict[str, Any]], ranges: list[tuple[int, int]], height: int) -> list[dict[str, Any]]:
    """The top of the page plus every tile that shows a change, at most TILES_PER_VIEW."""
    picked = tiles[:1]
    for tile in tiles[1:]:
        if any(start - 40 < tile["y"] + height and end + 40 > tile["y"] for start, end in ranges):
            picked.append(tile)
    return picked[:TILES_PER_VIEW]


def clean_env() -> dict[str, str]:
    """The preview server runs code the agent may have changed: no keys or tokens for it."""
    return {name: value for name, value in os.environ.items() if not SECRET_NAME.search(name)}


def serve_command(root: Path, site: dict[str, Any]) -> str:
    command = site["visual"]["serve"]
    if not command:
        package = root / site["checks"]["working_directory"] / "package.json"
        try:
            data = json.loads(package.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        if "astro" in {**data.get("dependencies", {}), **data.get("devDependencies", {})}:
            command = "npx astro preview --port {port}"
    if not command:
        raise VisualError("this site has no way to preview the build: set visual.serve in site.json")
    return command.replace("{port}", str(PORT))


def answers(url: str) -> bool:
    try:
        urllib.request.urlopen(url, timeout=5).close()
    except urllib.error.HTTPError:
        return True
    except OSError:
        return False
    return True


@contextlib.contextmanager
def preview(root: Path, site: dict[str, Any]) -> Iterator[str]:
    url = f"http://localhost:{PORT}"
    if answers(url):
        raise VisualError(f"port {PORT} is already in use")
    log = root / organic_guard.PR_DIR / "preview.log"
    with log.open("w", encoding="utf-8") as handle:
        process = subprocess.Popen(
            serve_command(root, site), shell=True, cwd=root / site["checks"]["working_directory"],
            env=clean_env(), stdout=handle, stderr=subprocess.STDOUT, start_new_session=True,
        )
        try:
            deadline = time.monotonic() + 90
            while not answers(url):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise VisualError(f"the preview server did not start: {log.read_text(encoding='utf-8')[-300:]}")
                time.sleep(1)
            yield url
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=30)


def capture(root: Path, site: dict[str, Any], pages: list[str], canary: str) -> list[dict[str, Any]]:
    out = root / SHOTS
    out.mkdir(parents=True, exist_ok=True)
    for old in out.iterdir():
        old.unlink()
    config = root / organic_guard.PR_DIR / "screenshot.json"
    with preview(root, site) as url:
        config.write_text(
            json.dumps({"pages": pages, "before": site["base_url"], "after": url, "out": str(out), "canary": canary}),
            encoding="utf-8",
        )
        result = subprocess.run(
            ["node", str(ENGINE / "organic_screenshot.mjs"), str(config)],
            capture_output=True, text=True, env=clean_env(), timeout=900,
        )
    if result.returncode != 0:
        raise VisualError(f"screenshots failed: {result.stderr.strip()[-300:]}")
    return json.loads((out / "index.json").read_text(encoding="utf-8"))


def label(box: dict[str, Any]) -> str:
    return f"<{box['tag']}> \"{box['text']}\""


def stacked(boxes: list[dict[str, Any]], width: int) -> Iterator[tuple[dict[str, Any], dict[str, Any], int]]:
    """(upper, lower, gap) for blocks from different parents that sit above each other."""
    # Full-bleed bands (sections, footers) are meant to touch.
    blocks = [box for box in boxes if not (box["right"] - box["left"] >= width - 2 and box["surface"])]
    for upper in blocks:
        for lower in blocks:
            gap = lower["top"] - upper["bottom"]
            if (
                gap >= -1
                and upper["parent"] != lower["parent"]
                and (upper.get("group") is None or upper.get("group") != lower.get("group"))
                and min(upper["right"], lower["right"]) - max(upper["left"], lower["left"]) > 8
            ):
                yield upper, lower, max(gap, 0)


def crowded(boxes: list[dict[str, Any]], width: int) -> dict[tuple[str, ...], str]:
    """Blocks closer than MIN_GAP where one is a card, button or image. Keyed by markup, so copy edits do not matter."""
    found = {}
    for upper, lower, gap in stacked(boxes, width):
        if gap < MIN_GAP and (upper["surface"] or lower["surface"]):
            key = (upper["tag"], upper["cls"], lower["tag"], lower["cls"])
            found.setdefault(key, f"{label(upper)} and {label(lower)} are only {gap}px apart")
    return found


def new_gaps(before: list[dict[str, Any]], after: list[dict[str, Any]], width: int) -> list[str]:
    """The measured space above and below every block the change added."""
    known = {(box["tag"], box["text"]) for box in before}
    pairs = list(stacked(after, width))
    lines = []
    for box in after:
        if (box["tag"], box["text"]) in known:
            continue
        above = min(((gap, up) for up, low, gap in pairs if low is box), key=lambda item: item[0], default=None)
        below = min(((gap, low) for up, low, gap in pairs if up is box), key=lambda item: item[0], default=None)
        parts = [f"{near[0]}px {side} ({label(near[1])})" for side, near in (("above", above), ("below", below)) if near]
        if parts:
            lines.append(f"{label(box)}: {', '.join(parts)}")
    return list(dict.fromkeys(lines))[:12]


def plan_review(
    results: list[dict[str, Any]], named: list[str], ignore: list[str] = []
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """(views the reviewer must look at, problems a script can prove)."""
    views: list[dict[str, Any]] = []
    problems: list[dict[str, str]] = []
    for item in results:
        # Elements the owner accepts as they are (`visual.ignore`, matched on their exact text).
        before, after = (
            {**shot, "boxes": [box for box in shot["boxes"] if box["text"] not in ignore]}
            for shot in (item["before"], item["after"])
        )
        where = {"page": item["path"], "viewport": item["viewport"]}
        # A capture that broke is not a missing page: comparing against nothing would judge the whole page as new.
        broken = next((shot for shot in (before, after) if shot["status"] == 0), None)
        if broken:
            raise VisualError(f"could not screenshot {item['path']}: {broken.get('error', 'no response')[:200]}")
        if after["status"] != 200:
            if item["path"] in named or before["status"] == 200:
                problems.append({**where, "problem": f"the page answers {after['status']} on the new build", "fix": ""})
            continue
        if after["overflow"] > 1 and after["overflow"] > before["overflow"]:
            problems.append({**where, "problem": f"the page now scrolls sideways by {after['overflow']}px", "fix": ""})
        existed = before["status"] == 200
        was = crowded(before["boxes"], before["width"]) if existed else {}
        added = [problem for key, problem in crowded(after["boxes"], after["width"]).items() if key not in was]
        for problem in added[:5]:
            problems.append({**where, "problem": problem, "fix": "add the spacing that similar blocks on this site use"})
        known = {(box["tag"], box["text"]) for box in before["boxes"]} if existed else set()
        for box in [box for box in after["boxes"] if box.get("plain") and (box["tag"], box["text"]) not in known][:5]:
            problems.append({**where, "problem": f"{label(box)} looks like body text", "fix": "style it like other headings on this site"})
        ranges = changed_ranges(before["rows"], after["rows"]) if existed else [(0, 10**9)]
        if not ranges:
            continue
        tiles = select_tiles(after["tiles"], ranges, after["height"])
        wanted = {int(tile["file"].rsplit("-", 1)[1].split(".")[0]) for tile in tiles}
        views.append(
            {
                **where,
                "before": [tile["file"] for index, tile in enumerate(before["tiles"], 1) if existed and index in wanted],
                "after": [tile["file"] for tile in tiles],
                "changed": ranges[:8],
                "gaps": new_gaps(before["boxes"] if existed else [], after["boxes"], after["width"]),
            }
        )
    return views, problems


def review_prompt(root: Path, views: list[dict[str, Any]], ignore: list[str] = []) -> str:
    diff = subprocess.run(
        ["git", "diff", "HEAD", "--", ".", f":!{organic_config.ORGANIC_DIR}"], cwd=root, capture_output=True, text=True
    ).stdout[:20000]
    lines = [(ENGINE / "VISUAL_REVIEW.md").read_text(encoding="utf-8")]
    extra = os.environ.get("ORGANIC_VISUAL_RULES")
    if extra:
        lines.append((ENGINE / extra).read_text(encoding="utf-8"))
    lines += ["## Images", "", f"Canary: `{SHOTS}/canary.png`", ""]
    if ignore:
        accepted = ", ".join(f'"{text}"' for text in ignore)
        lines += [f"The owner accepts these elements as they are, do not report them or their spacing: {accepted}", ""]
    for view in views:
        lines.append(f"### {view['page']} ({view['viewport']}), changed pixel rows: {view['changed']}")
        for label in ("before", "after"):
            lines += [f"- {label}: `{SHOTS}/{name}`" for name in view[label]]
        if view["gaps"]:
            lines += ["- Measured gaps around new blocks (CSS px, exact):", *[f"  - {gap}" for gap in view["gaps"]]]
        lines.append("")
    lines += ["## The change", "", "```diff", diff, "```"]
    return "\n".join(lines)


def run_agent(root: Path, prompt: str, permissions: dict[str, Any]) -> str:
    model = os.environ.get("ORGANIC_AGENT_MODEL")
    command = ["agent", "-p", "--force", "--trust", *(["--model", model] if model else []), "--output-format", "text", prompt]
    env = {**os.environ, "CURSOR_API_KEY": os.environ.get("AGENT_KEY", ""), "GH_TOKEN": "", "GITHUB_TOKEN": ""}
    cli = root / ".cursor" / "cli.json"
    cli.parent.mkdir(exist_ok=True)
    cli.write_text(json.dumps(permissions), encoding="utf-8")
    try:
        result = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, timeout=900)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise VisualError(f"the agent did not run: {type(error).__name__}") from error
    finally:
        cli.unlink(missing_ok=True)
    print(result.stdout)
    if result.returncode != 0:
        raise VisualError(f"the agent failed: {result.stderr.strip()[-300:]}")
    return result.stdout


def parse_verdict(text: str) -> dict[str, Any] | None:
    found = None
    for match in re.finditer(r"\{", text):
        with contextlib.suppress(json.JSONDecodeError):
            value, _ = json.JSONDecoder().raw_decode(text, match.start())
            if isinstance(value, dict) and "verdict" in value:
                found = value
    return found


def judge(verdict: dict[str, Any] | None, views: list[dict[str, Any]], canary: str) -> list[dict[str, str]]:
    """The reviewer's issues. Raises when the review itself cannot be trusted."""
    if verdict is None:
        raise VisualError("the reviewer returned no verdict")
    if str(verdict.get("canary", "")).strip() != canary:
        raise VisualError("the reviewer could not read the screenshots (canary check failed)")
    seen = {Path(str(name)).name for name in verdict.get("images_viewed") or []}
    skipped = sorted({name for view in views for name in view.get("before", []) + view["after"]} - seen)
    if skipped:
        raise VisualError(f"the reviewer did not open {len(skipped)} screenshot(s)")
    issues = [
        {key: str(issue.get(key, "")) for key in ("page", "viewport", "problem", "fix")}
        for issue in verdict.get("issues") or []
        if isinstance(issue, dict)
    ]
    if not issues and str(verdict.get("verdict")).lower() != "pass":
        issues = [{"page": "", "viewport": "", "problem": "the reviewer failed the change without naming a problem", "fix": ""}]
    return issues


def review(root: Path, site: dict[str, Any], files: list[str]) -> tuple[list[str], list[dict[str, str]]]:
    canary = str(secrets.randbelow(900000) + 100000)
    pages = pages_for(root, site, files)
    named = declared_pages(root) + [route for route in map(static_route, files) if route]
    results = capture(root, site, pages, canary)
    if not any(item["after"]["status"] == 200 for item in results):
        raise VisualError("none of the affected pages loaded on the new build")
    views, problems = plan_review(results, named, site["visual"]["ignore"])
    if not views:
        return pages, problems
    deny = ["Write(**)", "Shell(git)", "Shell(gh)", "Shell(curl)", "Shell(wget)", "Shell(ssh)", "Shell(scp)"]
    output = run_agent(root, review_prompt(root, views, site["visual"]["ignore"]), {"permissions": {"allow": ["Read(**)"], "deny": deny}})
    return pages, problems + judge(parse_verdict(output), views, canary)


def git(root: Path, *args: str) -> str:
    return organic_guard.run_git(root, *args)


def lfs(root: Path, site: dict[str, Any], files: bool) -> None:
    """The guard sees LFS files as pointers, the build needs the real files (same as the workflow)."""
    if not site["checks"]["lfs"]:
        return
    if files:
        git(root, "lfs", "checkout")
        return
    names = [name for name in git(root, "lfs", "ls-files", "-n").splitlines() if name]
    if names:
        git(root, "checkout", "--", *names)


def snapshot(root: Path) -> str:
    git(root, "add", "-A")
    tree = git(root, "write-tree").strip()
    git(root, "reset", "-q")
    return tree


def restore(root: Path, tree: str) -> None:
    git(root, "add", "-A")
    git(root, "read-tree", "-u", "--reset", tree)
    git(root, "reset", "-q")


def describe(issues: list[dict[str, str]]) -> list[str]:
    return [
        "- " + " ".join(part for part in (issue["page"], f"({issue['viewport']})" if issue["viewport"] else "") if part)
        + f": {issue['problem']}"
        + (f" Suggested fix: {issue['fix']}" if issue["fix"] else "")
        for issue in issues
    ]


def fix(root: Path, site: dict[str, Any], issues: list[dict[str, str]]) -> bool:
    """Let the writing agent fix the issues. Keeps the result only when the guard and the checks still pass."""
    base = os.environ.get("ORGANIC_AGENT_PROMPT")
    prompt = Path(base).read_text(encoding="utf-8") if base else ""
    prompt += (
        "\n\n## The visual check failed\n\nYou already made edits in this working tree. The site checks pass, but the "
        f"pages do not look right. Screenshots are in `{SHOTS}/`: open the ones for these pages. Fix every issue using the "
        "spacing and styles the site already uses, keep to the writable paths, run the checks again and update "
        "`.organic-pr/body.md` if the set of changes changed. When an edit cannot be made to look right, revert it.\n\n"
        + "\n".join(describe(issues))
        + "\n"
    )
    lfs(root, site, files=False)
    tree = snapshot(root)
    kept = False
    try:
        run_agent(root, prompt, organic_config.cli_permissions(site))
        lfs(root, site, files=False)
        guard = subprocess.run(
            [sys.executable, str(ENGINE / "organic_guard.py"), "--root", str(root)], capture_output=True, text=True, env=clean_env()
        )
        print(guard.stdout)
        if guard.returncode == 0:
            lfs(root, site, files=True)
            log = root / organic_guard.PR_DIR / "visual-checks.log"
            checks = subprocess.run(["bash", str(ENGINE / "organic_checks.sh"), str(log)], cwd=root, env=clean_env())
            kept = checks.returncode == 0
        if kept and os.environ.get("ORGANIC_GUARD_JSON"):
            Path(os.environ["ORGANIC_GUARD_JSON"]).write_text(guard.stdout, encoding="utf-8")
    finally:
        if not kept:
            lfs(root, site, files=False)
            restore(root, tree)
        lfs(root, site, files=True)
    return kept


def check(root: Path, site: dict[str, Any], allow_fix: bool = True) -> dict[str, Any]:
    pages: list[str] = []
    fixed: list[str] = []
    try:
        for attempt in range(FIX_ATTEMPTS + 1):
            lfs(root, site, files=False)
            files = visual_files(root, site)
            if not files:
                return {"result": "pass" if fixed else "skipped", "reason": "", "pages": pages, "issues": [], "fixed": fixed}
            lfs(root, site, files=True)
            pages, issues = review(root, site, files)
            if not issues:
                return {"result": "pass", "reason": "", "pages": pages, "issues": [], "fixed": fixed}
            if not allow_fix or attempt == FIX_ATTEMPTS or not fix(root, site, issues):
                break
            fixed += describe(issues)
    except (VisualError, organic_guard.GuardError, subprocess.TimeoutExpired, OSError, ValueError) as error:
        return {"result": "fail", "reason": f"the visual check could not run: {error}", "pages": pages, "issues": [], "fixed": fixed}
    finally:
        lfs(root, site, files=True)
    first = issues[0]
    reason = f"the visual check failed: {first['page']} {first['problem']}".strip()
    return {"result": "fail", "reason": reason, "pages": pages, "issues": describe(issues), "fixed": fixed}


def section(outcome: dict[str, Any]) -> str:
    if outcome["result"] == "skipped":
        return ""
    lines = ["", "## Visual check", ""]
    lines.append("Passed." if outcome["result"] == "pass" else f"**Failed**, so this is not merged automatically: {outcome['reason']}")
    if outcome["pages"]:
        lines.append(f"Checked on desktop and mobile: {', '.join(outcome['pages'])}. Screenshots are attached to the run.")
    if outcome["fixed"]:
        lines += ["", "Found and fixed during the run:", "", *outcome["fixed"]]
    if outcome["issues"]:
        lines += ["", "Still open:", "", *outcome["issues"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("needed", "run"))
    parser.add_argument("--root", type=Path, default=organic_config.default_root())
    parser.add_argument("--no-fix", action="store_true")
    parser.add_argument("--github-output", type=Path, default=None)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    site = organic_config.load_site_config(root / organic_config.SITE_FILE)
    if args.command == "needed":
        lfs(root, site, files=False)
        needed = bool(visual_files(root, site))
        lfs(root, site, files=True)
        print("true" if needed else "false")
        return 0
    (root / organic_guard.PR_DIR).mkdir(exist_ok=True)
    outcome = check(root, site, allow_fix=not args.no_fix)
    print(json.dumps(outcome, indent=2))
    body = root / organic_guard.PR_DIR / "body.md"
    if body.is_file():
        with body.open("a", encoding="utf-8") as handle:
            handle.write(section(outcome))
    if args.github_output:
        reason = " ".join(outcome["reason"].split())[:400]
        with args.github_output.open("a", encoding="utf-8") as handle:
            handle.write(f"result={outcome['result']}\nreason={reason}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
