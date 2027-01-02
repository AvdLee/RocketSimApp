#!/usr/bin/env python3
"""Article writer: at most one new article per ISO week, published only when every gate passes.

Steps, run separately by `organic-article.yml` so no step holds both an agent and the keyword
research credentials:

    research  keyword candidates from DataForSEO plus the pages that already exist  (DataForSEO)
    pick      an agent shortlists topics it can write from real sources             (agent)
    select    demand, ownership, search result overlap and source gates             (DataForSEO)
    write     an agent writes, a script checks, a fresh agent reviews               (agent)
    fix       the writing agent repairs a failed build or broken link               (agent)
    links     internal links and anchors against the built site
    finalize  log rows and pull request text
    smoke     which smoke URLs do not answer 200
    status    record the outcome for the summary email

"No article this week" is a normal outcome. Published articles are logged in
`$ORGANIC_DIR/ARTICLES.md`, which the summary email reads.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
import organic_config  # noqa: E402
import organic_guard  # noqa: E402

WORK = f"{organic_guard.PR_DIR}/article"
VOICE = f"{organic_guard.PR_DIR}/voice"
LOG_NAME = "ARTICLES.md"
LOG_HEADER = (
    "# Articles from the article writer\n\n"
    "One row per published article. The summary email reads it, and the writer uses it for the\n"
    "one-article-per-week limit and to avoid repeating a keyword.\n\n"
    "| Date | Page | Title | Keyword | Volume | KD | Related searches |\n"
    "| --- | --- | --- | --- | ---: | ---: | --- |\n"
)
LOG_FIELDS = ("date", "page", "title", "keyword", "volume", "kd", "related")
DATAFORSEO = "https://api.dataforseo.com/v3/"
STOPWORDS = {"a", "an", "and", "are", "do", "does", "for", "how", "i", "in", "is", "my", "of", "on", "or", "the", "to", "vs", "what", "with", "you", "your"}
SECRET_NAMES = re.compile(r"(DATAFORSEO|TOKEN|SECRET|PASSWORD|_KEY)")
AGENT_TIMEOUT = 1500
ATTEMPTS = 3
MIN_RESULTS = 5  # fewer search results than this cannot be compared
MAX_UNCHECKED = 2  # existing pages whose search results may be missing before a topic is refused
FIXES = 2
RECENT_DAYS = 7


class ArticleError(RuntimeError):
    """A step could not run. Distinct from a gate saying no."""


# --- small helpers -----------------------------------------------------------------------------


def work_dir(root: Path) -> Path:
    path = root / WORK
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def set_result(root: Path, status: str, **extra: Any) -> dict[str, Any]:
    path = work_dir(root) / "result.json"
    result = read_json(path, {})
    result.update({"status": status, **{key: value for key, value in extra.items() if value is not None}})
    write_json(path, result)
    return result


def emit(name: str, value: str) -> None:
    """A step output for the workflow."""
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(f"{name}={value}\n")
    print(f"{name}={value}")


def stop(root: Path, reason: str) -> int:
    """A gate said no: record why, and let the workflow skip the rest."""
    set_result(root, "none", reason=reason)
    print(f"No article: {reason}")
    emit("go", "false")
    return 0


def words(text: str) -> set[str]:
    found = set()
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word not in STOPWORDS:
            found.add(word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word)
    return found


def today_utc() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()


# --- the log ------------------------------------------------------------------------------------


def log_path(root: Path) -> Path:
    return root / organic_config.ORGANIC_DIR / LOG_NAME


def read_log(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == len(LOG_FIELDS) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[0]):
            rows.append(dict(zip(LOG_FIELDS, cells)))
    return rows


def published_this_week(rows: list[dict[str, str]], today: dt.date) -> dict[str, str] | None:
    week = today.isocalendar()[:2]
    return next((row for row in rows if dt.date.fromisoformat(row["date"]).isocalendar()[:2] == week), None)


def append_row(path: Path, cells: list[str], header: str = "") -> None:
    """Add a row at the end of the last table in `path`."""
    text = path.read_text(encoding="utf-8") if path.is_file() else header
    lines = text.rstrip("\n").split("\n")
    rows = [index for index, line in enumerate(lines) if line.startswith("|")]
    row = "| " + " | ".join(str(cell).replace("|", "/").replace("\n", " ") for cell in cells) + " |"
    lines.insert(rows[-1] + 1 if rows else len(lines), row)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --- research -----------------------------------------------------------------------------------


def dataforseo(path: str, body: dict[str, Any]) -> dict[str, Any]:
    login, password = os.environ.get("DATAFORSEO_LOGIN", ""), os.environ.get("DATAFORSEO_PASSWORD", "")
    if not login or not password:
        raise ArticleError("the DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD secrets are not set")
    token = base64.b64encode(f"{login}:{password}".encode()).decode()
    request = urllib.request.Request(
        DATAFORSEO + path,
        data=json.dumps([body]).encode(),
        headers={"Authorization": f"Basic {token}", "Content-Type": "application/json"},
    )
    problem = ""
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(5 * attempt)
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                task = json.load(response)["tasks"][0]
        except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError) as error:
            problem = type(error).__name__
            continue
        result = (task.get("result") or [{}])[0] or {}
        # A live search can finish "with partial results": what did arrive is still usable.
        if task.get("status_code") == 20000 or result.get("items"):
            return result
        problem = str(task.get("status_message"))
    raise ArticleError(f"keyword research failed: {problem}")


def suggestions(config: dict[str, Any]) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for seed in config["seeds"]:
        result = dataforseo(
            "dataforseo_labs/google/keyword_suggestions/live",
            {
                "keyword": seed,
                "location_code": config["location_code"],
                "language_code": config["language_code"],
                "limit": 60,
                "filters": [
                    ["keyword_info.search_volume", ">=", config["min_volume"]],
                    "and",
                    ["keyword_properties.keyword_difficulty", "<=", config["max_kd"]],
                ],
                "order_by": ["keyword_info.search_volume,desc"],
            },
        )
        for item in result.get("items") or []:
            found[item["keyword"]] = {
                "keyword": item["keyword"],
                "volume": (item.get("keyword_info") or {}).get("search_volume") or 0,
                "kd": (item.get("keyword_properties") or {}).get("keyword_difficulty") or 0,
                "intent": (item.get("search_intent_info") or {}).get("main_intent") or "",
            }
    return sorted(found.values(), key=lambda row: -row["volume"])


def frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Top-level scalar keys and the body. Enough for titles, descriptions and dates."""
    match = re.match(r"\A---\n(.*?)\n---\n?(.*)\Z", text, re.DOTALL)
    if not match:
        return {}, text
    values = {}
    for line in match.group(1).splitlines():
        pair = re.match(r"([A-Za-z_]\w*):\s*(.*)$", line)
        if pair:
            value = pair.group(2).strip()
            if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1].replace("''", "'")
            values[pair.group(1)] = value
    return values, match.group(2)


def existing_pages(root: Path, site: dict[str, Any]) -> list[dict[str, str]]:
    pages = []
    for path in sorted((root / site["content_dir"]).rglob("*.md*")):
        meta, _ = frontmatter(path.read_text(encoding="utf-8"))
        slug = path.parent.name if path.stem == "index" else path.stem
        pages.append(
            {"slug": slug, "title": meta.get("title", ""), "description": meta.get("description", ""), "file": str(path.relative_to(root))}
        )
    return pages


def fetch(url: str) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; organic-article-check)"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read(3_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, ""
    except (urllib.error.URLError, OSError, ValueError):
        return 0, ""


def sibling_slugs(config: dict[str, Any]) -> list[str]:
    """Pages on the owner's other sites that must not be competed with, from their sitemaps."""
    slugs = []
    for url in config["sibling_sitemaps"]:
        status, text = fetch(url)
        if status != 200:
            raise ArticleError(f"could not read {url} to check for competing pages ({status})")
        for location in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text):
            slug = location.rstrip("/").rsplit("/", 1)[-1]
            if "-" in slug and not slug.endswith(".xml"):
                slugs.append(slug)
    return slugs


def owned(keyword: str, own: list[str], siblings: list[str]) -> str | None:
    """The existing page that already targets `keyword`, if any."""
    tokens = words(keyword)
    for slug in own:
        if tokens == words(slug):
            return slug
    for slug in siblings:
        if tokens == words(slug) or (len(tokens) > 1 and tokens <= words(slug)):
            return slug
    return None


def research(root: Path, site: dict[str, Any], today: dt.date, ignore_cap: bool) -> int:
    config = site["article"]
    rows = read_log(log_path(root))
    recent = published_this_week(rows, today)
    if recent and not ignore_cap:
        return stop(root, f"an article was already published this week ({recent['page']})")
    pages = existing_pages(root, site)
    siblings = sibling_slugs(config)
    used = [words(row["keyword"]) for row in rows]
    candidates = [
        row
        for row in suggestions(config)
        if words(row["keyword"]) not in used and not owned(row["keyword"], [p["slug"] for p in pages], siblings)
    ][:250]
    if not candidates:
        return stop(root, "no keyword passed the volume and difficulty limits")
    write_json(work_dir(root) / "candidates.json", candidates)
    write_json(work_dir(root) / "context.json", {"pages": pages, "siblings": siblings})
    print(f"{len(candidates)} keyword candidates, {len(pages)} existing articles")
    emit("go", "true")
    return 0


# --- agents -------------------------------------------------------------------------------------


def agent_env() -> dict[str, str]:
    """The environment for an agent: no credentials except the Cursor key."""
    env = {name: value for name, value in os.environ.items() if not SECRET_NAMES.search(name)}
    env.update({"CURSOR_API_KEY": os.environ.get("AGENT_KEY", ""), "GH_TOKEN": "", "GITHUB_TOKEN": ""})
    return env


def run_agent(root: Path, prompt: str, site: dict[str, Any], writable: list[str]) -> None:
    config = {**site, "agent": {**site["agent"], "writable": writable}}
    model = os.environ.get("ORGANIC_AGENT_MODEL")
    command = ["agent", "-p", "--force", "--trust", *(["--model", model] if model else []), "--output-format", "text", prompt]
    cli = root / ".cursor" / "cli.json"
    cli.parent.mkdir(exist_ok=True)
    cli.write_text(json.dumps(organic_config.cli_permissions(config)), encoding="utf-8")
    try:
        result = subprocess.run(command, cwd=root, env=agent_env(), capture_output=True, text=True, timeout=AGENT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ArticleError(f"the agent did not run: {type(error).__name__}") from error
    finally:
        cli.unlink(missing_ok=True)
    print(result.stdout)
    if result.returncode != 0:
        raise ArticleError(f"the agent failed: {result.stderr.strip()[-300:]}")


def prompt(name: str, site: dict[str, Any], **values: str) -> str:
    text = (ENGINE / name).read_text(encoding="utf-8")
    values = {
        "name": site["name"],
        "base_url": site["base_url"],
        "content_dir": site["content_dir"],
        "organic_dir": organic_config.ORGANIC_DIR,
        "work": WORK,
        "voice": VOICE,
        "today": today_utc().isoformat(),
        **values,
    }
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))
    return text


def pick(root: Path, site: dict[str, Any]) -> int:
    (work_dir(root) / "shortlist.json").unlink(missing_ok=True)
    run_agent(root, prompt("ARTICLE_PICK.md", site), site, [])
    if not read_json(work_dir(root) / "shortlist.json"):
        return stop(root, "the topic agent found nothing it could write from real sources")
    emit("go", "true")
    return 0


# --- selection gates ----------------------------------------------------------------------------


def serp_titles(keyword: str, config: dict[str, Any]) -> set[str]:
    result = dataforseo(
        "serp/google/organic/live/advanced",
        {"keyword": keyword, "location_code": config["location_code"], "language_code": config["language_code"], "depth": 10},
    )
    titles = [item.get("title") or "" for item in result.get("items") or [] if item.get("type") == "organic"]
    return {" ".join(re.findall(r"[a-z0-9]+", title.lower())) for title in titles[:10] if title}


def comparable(keyword: str, config: dict[str, Any]) -> set[str]:
    """`serp_titles`, or nothing when the search cannot be fetched: the topic gate then decides."""
    try:
        return serp_titles(keyword, config)
    except ArticleError as error:
        print(f"{keyword}: {error}")
        return set()


def source_problem(root: Path, source: str) -> str | None:
    if source.startswith("http"):
        status, _ = fetch(source)
        return None if status == 200 or status in (401, 403, 429) else f"source does not load ({status}): {source}"
    target = (root / source).resolve()
    return None if target.is_file() and target.is_relative_to(root.resolve()) else f"source file does not exist: {source}"


def choose(
    root: Path,
    config: dict[str, Any],
    shortlist: list[Any],
    candidates: list[dict[str, Any]],
    context: dict[str, Any],
) -> tuple[dict[str, Any] | None, list[str]]:
    """The first shortlisted topic that passes every gate, and why each earlier one did not."""
    by_keyword = {row["keyword"]: row for row in candidates}
    slugs = [page["slug"] for page in context["pages"]]
    page_results: dict[str, set[str]] = {}
    rejected: list[str] = []
    for topic in shortlist[: config["max_topics"]]:
        if not isinstance(topic, dict):
            continue
        keyword, slug = str(topic.get("keyword", "")), str(topic.get("slug", ""))
        sources = [str(item) for item in topic.get("sources") or []]
        data = by_keyword.get(keyword)
        if not data:
            rejected.append(f"{keyword}: not in the researched keywords, so demand is unknown")
            continue
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+){1,9}", slug) or slug in slugs:
            rejected.append(f"{keyword}: unusable or existing slug {slug!r}")
            continue
        page = owned(keyword, slugs, context["siblings"])
        if page:
            rejected.append(f"{keyword}: {page} already targets it")
            continue
        problems = [problem for problem in (source_problem(root, source) for source in sources) if problem]
        if len(sources) < 2 or problems:
            rejected.append(f"{keyword}: {problems[0] if problems else 'fewer than two sources'}")
            continue
        results = comparable(keyword, config)
        if len(results) < MIN_RESULTS:
            rejected.append(f"{keyword}: not enough search results to compare")
            continue
        closest, shared, unchecked = "", 0, 0
        for existing in slugs:
            if existing not in page_results:
                page_results[existing] = comparable(existing.replace("-", " "), config)
            unchecked += not page_results[existing]
            overlap = len(results & page_results[existing])
            if overlap > shared:
                closest, shared = existing, overlap
        if unchecked > MAX_UNCHECKED:
            rejected.append(f"{keyword}: could not compare it with {unchecked} existing pages")
            continue
        if shared > config["max_shared_results"]:
            rejected.append(f"{keyword}: shares {shared} of 10 results with {closest}, so update that page instead")
            continue
        # Spelling variants of the keyword itself ("spec-driven" for "spec driven") are not related searches.
        related = [by_keyword[item] for item in dict.fromkeys(topic.get("related") or []) if item in by_keyword and words(item) != words(keyword)]
        return {
            **topic,
            "slug": slug,
            "sources": sources,
            "volume": data["volume"],
            "kd": data["kd"],
            "related": [{"keyword": row["keyword"], "volume": row["volume"]} for row in related[:5]],
            "shared_results": shared,
            "closest_page": closest,
        }, rejected
    return None, rejected


def select(root: Path, site: dict[str, Any]) -> int:
    work = work_dir(root)
    shortlist = read_json(work / "shortlist.json", [])
    chosen, rejected = choose(
        root,
        site["article"],
        shortlist if isinstance(shortlist, list) else [],
        read_json(work / "candidates.json", []),
        read_json(work / "context.json", {"pages": [], "siblings": []}),
    )
    for line in rejected:
        print(f"Rejected {line}")
    if not chosen:
        return stop(root, "no topic passed the gates" + (f" (for example {rejected[0]})" if rejected else ""))
    write_json(work / "selected.json", chosen)
    set_result(root, "none", reason="the article was not finished", row=row_for(site, chosen, today_utc()))
    print(f"Selected: {chosen['keyword']} ({chosen['volume']} a month, KD {chosen['kd']})")
    emit("go", "true")
    return 0


# --- writing and checking -----------------------------------------------------------------------


def article_path(site: dict[str, Any], selected: dict[str, Any]) -> str:
    return f"{site['content_dir'].rstrip('/')}/{selected['slug']}.md"


def url_path(site: dict[str, Any], slug: str) -> str:
    return site["article"]["url_path"].replace("{slug}", slug)


def row_for(site: dict[str, Any], selected: dict[str, Any], today: dt.date) -> dict[str, str]:
    related = ", ".join(f"{item['keyword']} ({item['volume']})" for item in selected.get("related") or [])
    return {
        "date": today.isoformat(),
        "page": url_path(site, selected["slug"]),
        "title": str(selected.get("title", "")),
        "keyword": selected["keyword"],
        "volume": str(selected["volume"]),
        "kd": str(selected["kd"]),
        "related": related,
    }


def changed(root: Path) -> dict[str, str]:
    return {
        path: status
        for path, status in organic_guard.changed_files(root).items()
        if not path.startswith((f"{organic_guard.PR_DIR}/", ".cursor/")) and "__pycache__" not in path
    }


def external_links(text: str) -> list[str]:
    found = re.findall(r"\]\((https?://[^)\s]+)\)", text) + re.findall(r"^\s*url:\s*[\"']?(https?://[^\"'\s]+)", text, re.MULTILINE)
    return list(dict.fromkeys(found))


def problems_with(root: Path, site: dict[str, Any], selected: dict[str, Any], today: dt.date) -> list[str]:
    """Everything a script can say is wrong with the written article."""
    config = site["article"]
    expected = article_path(site, selected)
    files = changed(root)
    if files != {expected: "A"}:
        return [f"Create exactly one new file, {expected}, and change nothing else. Changed now: {sorted(files) or 'nothing'}"]
    text = (root / expected).read_text(encoding="utf-8")
    meta, body = frontmatter(text)
    problems = []
    title = meta.get("seoTitle") or meta.get("title", "")
    if not title or len(title) > 60:
        problems.append(f"The title tag (title or seoTitle) must be 1 to 60 characters, it is {len(title)}")
    description = meta.get("description", "")
    if not 80 <= len(description) <= 160:
        problems.append(f"The description must be 80 to 160 characters, it is {len(description)}")
    for field in config["date_fields"]:
        if not meta.get(field, "").startswith(today.isoformat()):
            problems.append(f"{field} must be {today.isoformat()}")
    prose = re.sub(r"```.*?```", "", body, flags=re.DOTALL)
    count = len(re.findall(r"[A-Za-z0-9']+", prose))
    if not config["min_words"] <= count <= config["max_words"]:
        problems.append(f"The body must have {config['min_words']} to {config['max_words']} words, it has {count}")
    opening = " ".join([meta.get("title", ""), *[part for part in prose.split("\n\n") if part.strip()][:2]])
    missing = words(selected["keyword"]) - words(opening)
    if missing:
        problems.append(f"The title and first paragraphs must answer the keyword '{selected['keyword']}', missing: {sorted(missing)}")
    widest = max((line.strip().strip("|").count("|") + 1 for line in prose.splitlines() if line.strip().startswith("|")), default=0)
    if config["max_table_columns"] and widest > config["max_table_columns"]:
        problems.append(f"A table has {widest} columns. Use at most {config['max_table_columns']}, or a list: wider tables are cut off on phones")
    checked = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    for rule in config["forbidden"]:
        match = re.search(rule["pattern"], checked)
        if match:
            problems.append(f"{rule['reason']}: {match.group(0)!r}")
    for link in external_links(text):
        status, _ = fetch(link)
        if status >= 400 and status not in (401, 403, 429) or status == 0:
            problems.append(f"External link does not load ({status}): {link}")
    return problems


def review(root: Path, site: dict[str, Any], selected: dict[str, Any]) -> list[str]:
    """A fresh agent's objections. Fails closed."""
    verdict_file = work_dir(root) / "review.json"
    verdict_file.unlink(missing_ok=True)
    article = root / article_path(site, selected)
    before = article.read_bytes()
    run_agent(root, prompt("ARTICLE_REVIEW.md", site, article=article_path(site, selected)), site, [])
    if article.read_bytes() != before:
        article.write_bytes(before)
    verdict = read_json(verdict_file)
    if not isinstance(verdict, dict) or verdict.get("verdict") not in ("pass", "fail"):
        return ["The reviewer gave no verdict"]
    issues = [str(issue) for issue in verdict.get("issues") or []]
    if verdict["verdict"] == "pass" and not issues:
        return []
    return issues or ["The reviewer failed the article without saying why"]


def write(root: Path, site: dict[str, Any]) -> int:
    selected = read_json(work_dir(root) / "selected.json")
    if not selected:
        raise ArticleError("no selected topic")
    writable = [article_path(site, selected)]
    run_agent(root, prompt("ARTICLE_WRITE.md", site, article=writable[0], feedback=""), site, writable)
    for attempt in range(FIXES + 1):
        problems = problems_with(root, site, selected, today_utc()) or review(root, site, selected)
        if not problems:
            (work_dir(root) / "draft.md").write_text((root / writable[0]).read_text(encoding="utf-8"), encoding="utf-8")
            emit("go", "true")
            return 0
        print("Problems:\n- " + "\n- ".join(problems))
        if attempt == FIXES:
            break
        feedback = "\n\n## Fix these problems in the article you wrote\n\n- " + "\n- ".join(problems)
        run_agent(root, prompt("ARTICLE_WRITE.md", site, article=writable[0], feedback=feedback), site, writable)
    draft = root / writable[0]
    if draft.is_file():
        (work_dir(root) / "draft.md").write_text(draft.read_text(encoding="utf-8"), encoding="utf-8")
    return stop(root, f"the draft for '{selected['keyword']}' did not pass review: {problems[0]}")


def fix(root: Path, site: dict[str, Any], log: Path) -> int:
    selected = read_json(work_dir(root) / "selected.json")
    writable = [article_path(site, selected)]
    tail = re.sub(r"\x1b\[[0-9;]*m", "", log.read_text(encoding="utf-8"))[-6000:]
    feedback = f"\n\n## The site build or link check failed on your article. Fix it\n\n```\n{tail}\n```"
    run_agent(root, prompt("ARTICLE_WRITE.md", site, article=writable[0], feedback=feedback), site, writable)
    problems = problems_with(root, site, selected, today_utc()) or review(root, site, selected)
    if problems:
        print("\n".join(problems))
        return 1
    return 0


def broken_links(root: Path, site: dict[str, Any], selected: dict[str, Any]) -> list[str]:
    """Internal links and anchors that the built site cannot serve."""
    dist = root / site["article"]["dist_dir"]
    text = (root / article_path(site, selected)).read_text(encoding="utf-8")
    base = re.escape(site["base_url"])
    problems = []
    for link in re.findall(rf"\]\((?:{base})?((?:/|#)[^)\s]*)\)", text):
        path, _, anchor = link.partition("#")
        path = path.split("?")[0] or url_path(site, selected["slug"])
        target = dist / path.strip("/")
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            problems.append(f"Broken internal link: {link}")
        elif anchor and target.suffix == ".html" and f'id="{anchor}"' not in target.read_text(encoding="utf-8"):
            problems.append(f"Link to a missing anchor: {link}")
    if not (dist / url_path(site, selected["slug"]).strip("/") / "index.html").is_file():
        problems.append(f"The build did not produce {url_path(site, selected['slug'])}")
    return problems


def links(root: Path, site: dict[str, Any]) -> int:
    problems = broken_links(root, site, read_json(work_dir(root) / "selected.json"))
    print("\n".join(problems) or "Internal links resolve.")
    return 1 if problems else 0


# --- publishing ---------------------------------------------------------------------------------


def potential(row: dict[str, str]) -> list[str]:
    """Plain-language search potential, from the numbers in a log row."""
    try:
        volume, kd = int(float(row.get("volume") or 0)), int(float(row.get("kd") or 0))
    except ValueError:
        return []
    label = "very easy" if kd < 15 else "easy" if kd < 30 else "medium" if kd < 50 else "hard"
    low, high = max(1, round(volume * 0.02)), max(2, round(volume * 0.10))
    lines = [
        f"{volume:,} searches a month (US), difficulty {kd} of 100 ({label}).",
        f"Rough estimate if it reaches page one: {low:,} to {high:,} clicks a month.",
    ]
    if row.get("related"):
        lines.append(f"Related searches it can also catch: {row['related']}.")
    return lines


def finalize(root: Path, site: dict[str, Any], experiment_row: bool) -> int:
    work = work_dir(root)
    selected = read_json(work / "selected.json")
    today = today_utc()
    row = row_for(site, selected, today)
    meta, _ = frontmatter((root / article_path(site, selected)).read_text(encoding="utf-8"))
    row["title"] = meta.get("title", row["title"])
    append_row(log_path(root), [row[field] for field in LOG_FIELDS], LOG_HEADER)
    experiments = root / organic_config.ORGANIC_DIR / "EXPERIMENTS.md"
    if experiment_row and experiments.is_file():
        append_experiment(experiments, row, today)
    pr = root / organic_guard.PR_DIR
    (pr / "title.txt").write_text(f"Article: {row['title']}\n", encoding="utf-8")
    body = [
        "## New article",
        "",
        f"- Page: {site['base_url']}{row['page']}",
        f"- Focus keyword: {row['keyword']}",
        *[f"- {line}" for line in potential(row)],
        f"- Closest existing page shares {selected['shared_results']} of 10 search results.",
        "",
        "## Sources",
        "",
        *[f"- {source}" for source in selected["sources"]],
        "",
    ]
    (pr / "body.md").write_text("\n".join(body), encoding="utf-8")
    (pr / "pages.txt").write_text(row["page"] + "\n", encoding="utf-8")
    set_result(root, "draft", row=row, url=site["base_url"] + row["page"], reason="")
    return 0


def append_experiment(path: Path, row: dict[str, str], today: dt.date) -> None:
    """A read-out row in the experiments table, shaped like that table's own columns."""
    header = next((line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("| Date")), "")
    values = {
        "date": today.isoformat(),
        "page": row["page"],
        "url": row["page"],
        "lane": "seo",
        "change": "New article (article writer)",
        "hypothesis": f"A page for '{row['keyword']}' ({row['volume']}/month, KD {row['kd']}) earns impressions and clicks",
        "baseline": "New page, 0 impressions",
        "check on": (today + dt.timedelta(days=28)).isoformat(),
        "outcome": "pending",
    }
    columns = [cell.strip().lower() for cell in header.strip().strip("|").split("|")]
    if len(columns) > 1:
        append_row(path, [next((value for key, value in values.items() if column.startswith(key)), "") for column in columns])


def smoke(site: dict[str, Any], extra: list[str], attempts: int) -> list[str]:
    """Smoke paths that do not answer 200."""
    failing = []
    for path in dict.fromkeys([*site["smoke_urls"], *extra]):
        for attempt in range(attempts):
            if fetch(site["base_url"] + path)[0] == 200:
                break
            if attempt + 1 < attempts:
                time.sleep(10)
        else:
            failing.append(path)
    return failing


# --- summary email ------------------------------------------------------------------------------


def digest_blocks(
    rows: list[dict[str, str]],
    result: dict[str, Any] | None,
    job_result: str,
    base_url: str,
    today: dt.date,
) -> list[dict[str, Any]]:
    """What the weekly summary says about articles: {heading, title, url, lines}."""
    recent = [row for row in rows if 0 <= (today - dt.date.fromisoformat(row["date"])).days < RECENT_DAYS]
    blocks = [
        {
            "heading": "New article",
            "title": row["title"],
            "url": base_url + row["page"],
            "lines": [f"Focus keyword: {row['keyword']}", *potential(row)],
        }
        for row in recent
    ]
    result = result or {}
    status, row = result.get("status"), result.get("row") or {}
    if status == "waiting":
        blocks.append(
            {
                "heading": "Article waiting for you",
                "title": row.get("title", "New article"),
                "url": result.get("pr_url", ""),
                "lines": [f"Not published: {result.get('reason') or 'it needs a review'}", f"Focus keyword: {row.get('keyword', '')}", *potential(row)],
            }
        )
    elif job_result not in ("", "success", "skipped") or status == "failed":
        blocks.append({"heading": "Article writer", "title": "The article writer failed", "url": result.get("run_url", ""), "lines": [result.get("reason") or "See the workflow run."]})
    elif status == "none" and not blocks:
        blocks.append({"heading": "Article", "title": "No new article this week", "url": "", "lines": [result.get("reason") or "Nothing passed the gates."]})
    return blocks


def digest_html(block: dict[str, Any], accent: str) -> str:
    title = html.escape(block["title"])
    if block["url"]:
        title = f"<a href=\"{html.escape(block['url'])}\" style=\"color:{accent};\">{title}</a>"
    lines = "".join(f"<div style='margin:4px 0 0 0;'>{html.escape(line)}</div>" for line in block["lines"])
    return f"<div style='font-size:17px;font-weight:700;'>{title}</div>{lines}"


def digest_text(blocks: list[dict[str, Any]]) -> str:
    parts = []
    for block in blocks:
        lines = [f"{block['heading'].upper()}: {block['title']}", *([block["url"]] if block["url"] else []), *block["lines"]]
        parts.append("\n".join(lines))
    return "".join(part + "\n\n" for part in parts)


# --- command line -------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("research", "pick", "select", "write", "fix", "links", "finalize", "smoke", "status"))
    parser.add_argument("--root", type=Path, default=organic_config.default_root())
    parser.add_argument("--ignore-cap", action="store_true", help="Dry runs: research even when this week has its article")
    parser.add_argument("--log", type=Path, help="fix: the failed check log")
    parser.add_argument("--no-experiment", action="store_true", help="finalize: another organic pull request is open")
    parser.add_argument("--url", action="append", default=[], help="smoke: extra path")
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("status", nargs="?", choices=("none", "draft", "published", "waiting", "failed"), help="status: the result to record")
    parser.add_argument("--reason")
    parser.add_argument("--pr-url")
    parser.add_argument("--run-url")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == "status":
            set_result(root, args.status, reason=args.reason, pr_url=args.pr_url, run_url=args.run_url)
            return 0
        site = organic_config.load_site_config(root / organic_config.SITE_FILE)
        if not site["article"]["enabled"]:
            return stop(root, "the article writer is off for this site")
        if args.command == "research":
            return research(root, site, today_utc(), args.ignore_cap)
        if args.command == "pick":
            return pick(root, site)
        if args.command == "select":
            return select(root, site)
        if args.command == "write":
            return write(root, site)
        if args.command == "fix":
            return fix(root, site, args.log)
        if args.command == "links":
            return links(root, site)
        if args.command == "finalize":
            return finalize(root, site, not args.no_experiment)
        print(",".join(smoke(site, args.url, args.attempts)))
        return 0
    except (ArticleError, organic_config.ConfigError, organic_guard.GuardError) as error:
        set_result(root, "failed", reason=str(error))
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
