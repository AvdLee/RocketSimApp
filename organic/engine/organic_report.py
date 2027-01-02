#!/usr/bin/env python3
"""Weekly organic growth report (Search Console, Plausible, index status) for one site.

Site specifics live in `organic/site.json`; see `organic_config.py`.
"""

from __future__ import annotations

import argparse
import base64
import copy
import datetime as dt
import json
import math
import os
import re
import shutil
import statistics
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import sys
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import organic_config  # noqa: E402
import organic_conversion  # noqa: E402
import organic_lifecycle  # noqa: E402

SCHEMA_VERSION = 1
USER_AGENT = "OrganicLoopReport/1.0"
GSC_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
INDEXING_SCOPE = "https://www.googleapis.com/auth/indexing"
INDEXING_PUBLISH_URL = "https://indexing.googleapis.com/v3/urlNotifications:publish"
GSC_ANALYTICS_BASE = "https://searchconsole.googleapis.com/webmasters/v3"
GSC_INSPECTION_URL = (
    "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
)
PLAUSIBLE_QUERY_URL = "https://plausible.io/api/v2/query"
GSC_LAG_DAYS = 3
WINDOW_DAYS = 28

AI_SOURCE_TERMS = (
    "chatgpt",
    "openai",
    "perplexity",
    "claude",
    "anthropic",
    "gemini",
    "copilot",
    "you.com",
    "phind",
    "kagi",
    "duckduckgo ai",
    "meta ai",
    "grok",
    "deepseek",
    "mistral",
)

DEFAULT_CONVERSION_LABEL = "Conversion visitors"

DEFAULT_THRESHOLDS: dict[str, Any] = {
    "ctr_opportunity": {
        "min_impressions": 50,
        "position_min": 4,
        "position_max": 15,
        "max_ctr": 0.02,
    },
    "striking_distance": {
        "min_impressions": 10,
        "position_min": 8,
        "position_max": 20,
    },
    "content_gap": {"min_impressions": 10, "min_position": 30},
    "not_indexed_after_days": 14,
    # Draft queue: a draft is overdue when its scheduledFor passed more than this many days ago and it is still
    # unpublished. The publisher validates a minimum gap between articles, counted on the actual publish time.
    "draft_overdue_after_days": 1,
    "draft_min_gap_days": 3,
    "traffic_drop": {"min_previous_impressions": 50, "drop_ratio": 0.30},
    "retitle_cooldown_days": 28,
    "index_request": {"after_days": 1, "cooldown_days": 7, "max_attempts": 3, "max_per_run": 10},
    "conversion_gap": {"max_ratio": 0.6},
    # Non-desktop impression bursts (SERP scrapers: lots of impressions far down the results, no clicks) distort
    # page CTR and position. A page is "burst suspected" when its non-desktop impressions are a large share of
    # the page and rank much worse than its desktop impressions; findings then use the desktop numbers.
    "burst": {
        "enabled": True,
        "min_other_impressions": 200,
        "min_other_share": 0.5,
        "min_position_gap": 8.0,
        # Whole days: non-desktop impressions at least `day_min_ratio` times the median day (and `day_min_extra_impressions`
        # above it) that rank `day_min_position_gap` worse than the same day's desktop impressions. Headline trends and
        # experiments are judged without these days.
        "day_min_ratio": 2.0,
        "day_min_extra_impressions": 1000,
        "day_min_position_gap": 6.0,
    },
    "conversion_drop": {"min_previous_visitors": 100, "drop_ratio": 0.3},
    # Bot spike days: visitors at least `min_ratio` times the median of the days around and `min_extra_visitors` above it, with
    # a visit duration under `max_duration_ratio` of theirs. Plausible numbers skip these days.
    "bot_days": {
        "enabled": True,
        "min_ratio": 2.5,
        "min_extra_visitors": 500,
        "max_duration_ratio": 0.5,
        "baseline_days": 14,
    },
    # Bot clusters: one source with many visitors in a day who leave almost at once. Only a warning, nothing is removed.
    "bot_clusters": {"enabled": True, "min_visitors_per_day": 100, "max_visit_duration": 5},
}


class OrganicReportError(RuntimeError):
    """Raised when the report cannot be built safely."""


def repo_root() -> Path:
    return organic_config.default_root()


def ssl_context() -> ssl.SSLContext:
    certificate = os.environ.get("SSL_CERT_FILE")
    if certificate is None and Path("/etc/ssl/cert.pem").exists():
        certificate = "/etc/ssl/cert.pem"
    ctx = ssl.create_default_context(cafile=certificate) if certificate else ssl.create_default_context()
    if ctx.cert_store_stats()["x509_ca"] == 0:
        for cafile in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
            if os.path.exists(cafile):
                return ssl.create_default_context(cafile=cafile)
    return ctx


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def iso_week_label(day: dt.date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def compute_windows(today: dt.date) -> dict[str, list[str]]:
    window_end = today - dt.timedelta(days=GSC_LAG_DAYS)
    current_start = window_end - dt.timedelta(days=WINDOW_DAYS - 1)
    previous_end = current_start - dt.timedelta(days=1)
    previous_start = previous_end - dt.timedelta(days=WINDOW_DAYS - 1)
    return {
        "current": [current_start.isoformat(), window_end.isoformat()],
        "previous": [previous_start.isoformat(), previous_end.isoformat()],
    }


def percentage_change(current: float | int | None, previous: float | int | None) -> float | None:
    if current is None or previous is None:
        return None
    if previous == 0:
        return None if current == 0 else 100.0
    return ((current - previous) / previous) * 100.0


def load_thresholds(path: Path | None) -> dict[str, Any]:
    if path is None or not path.is_file():
        return copy.deepcopy(DEFAULT_THRESHOLDS)
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise OrganicReportError(f"Could not read thresholds: {error}") from error
    if not isinstance(loaded, dict):
        raise OrganicReportError("Thresholds file must be a JSON object")
    merged = copy.deepcopy(DEFAULT_THRESHOLDS)
    merged.update(loaded)
    return merged


def parse_front_matter_published(content: str) -> dt.datetime | None:
    if not content.startswith("---"):
        return None
    end = content.find("\n---", 3)
    if end < 0:
        return None
    front_matter = content[3:end]
    for line in front_matter.splitlines():
        match = re.match(r"^\s*(?:publishedAt|published|date):\s*(.+?)\s*$", line)
        if not match:
            continue
        raw = match.group(1).strip()
        if (raw.startswith('"') and raw.endswith('"')) or (
            raw.startswith("'") and raw.endswith("'")
        ):
            raw = raw[1:-1]
        normalized = raw.replace("Z", "+00:00")
        try:
            parsed = dt.datetime.fromisoformat(normalized)
        except ValueError:
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    return None


CONTENT_SUFFIXES = (".md", ".mdx")


def content_files(content_dir: Path) -> list[Path]:
    """Articles in `content_dir`: Markdown and MDX (Astro content collections use `.mdx`)."""
    return sorted(path for path in content_dir.iterdir() if path.is_file() and path.suffix in CONTENT_SUFFIXES)


def _is_draft(content: str) -> bool:
    """`draft: true` in the front matter (Astro style). Such an article is not part of the live site."""
    if not content.startswith("---"):
        return False
    end = content.find("\n---", 3)
    if end < 0:
        return False
    return (_front_matter_scalar(content[3:end], "draft") or "").lower() == "true"


def load_blog_published_map(content_dir: Path) -> dict[str, dt.datetime]:
    result: dict[str, dt.datetime] = {}
    if not content_dir.is_dir():
        return result
    for path in content_files(content_dir):
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if _is_draft(content):
            continue
        published = parse_front_matter_published(content)
        if published is not None:
            result[path.stem] = published
    return result


def _front_matter_scalar(front_matter: str, key: str) -> str | None:
    match = re.search(rf"^{re.escape(key)}:\s*(.+?)\s*$", front_matter, re.MULTILINE)
    if not match:
        return None
    raw = match.group(1).strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        raw = raw[1:-1]
    return raw


def _parse_utc(raw: str | None) -> dt.datetime | None:
    if not raw:
        return None
    try:
        parsed = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def build_drafts_section(content_dir: Path, now: dt.datetime, thresholds: dict[str, Any]) -> dict[str, Any]:
    """Unpublished drafts that are overdue or too close to the previous article.

    Counts a published article at `publishedAt` and a draft at `scheduledFor`, like the site's own cadence
    validation does, so the report flags a queue the publisher cannot ship before the publisher fails.

    Two front matter models are understood. `published: true|false` with `publishedAt` / `scheduledFor` is a
    publisher queue: overdue and cadence checks apply. `draft: true|false` with `date` (Astro content collections)
    has no queue: an article is live when it is not a draft and its date has arrived, a future date publishes by
    itself on the next daily build and `draft: true` is the owner's decision. Those only count towards
    `draft_count`, they are never overdue and never a cadence violation.
    """
    if not content_dir.is_dir():
        return unavailable_section("no content directory")
    entries: list[dict[str, Any]] = []
    for path in content_files(content_dir):
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if not content.startswith("---"):
            continue
        end = content.find("\n---", 3)
        if end < 0:
            continue
        front_matter = content[3:end]
        flag = (_front_matter_scalar(front_matter, "published") or "").lower()
        if flag not in ("true", "false"):
            draft_flag = (_front_matter_scalar(front_matter, "draft") or "").lower()
            date = _parse_utc(_front_matter_scalar(front_matter, "date"))
            if date is not None and draft_flag in ("true", "false", ""):
                entries.append(
                    {"slug": path.stem, "published": draft_flag != "true" and date <= now, "at": date, "queue": False}
                )
            continue
        published = flag == "true"
        at = _parse_utc(_front_matter_scalar(front_matter, "publishedAt" if published else "scheduledFor"))
        if at is None:
            at = _parse_utc(_front_matter_scalar(front_matter, "scheduledFor")) if published else None
        if at is None:
            continue
        entries.append({"slug": path.stem, "published": published, "at": at, "queue": True})
    entries.sort(key=lambda item: item["at"])
    overdue_after = float(thresholds.get("draft_overdue_after_days", 1))
    min_gap = float(thresholds.get("draft_min_gap_days", 3))
    drafts = [item for item in entries if not item["published"]]
    overdue = [
        {"slug": item["slug"], "scheduled_for": item["at"].isoformat().replace("+00:00", "Z"),
         "days_overdue": round((now - item["at"]).total_seconds() / 86400, 1)}
        for item in drafts
        if item["queue"] and (now - item["at"]).total_seconds() / 86400 > overdue_after
    ]
    gap_violations: list[dict[str, Any]] = []
    queue = [item for item in entries if item["queue"]]
    for previous, current in zip(queue, queue[1:]):
        gap = (current["at"] - previous["at"]).total_seconds() / 86400
        if not current["published"] and gap < min_gap:
            gap_violations.append(
                {"slug": current["slug"], "previous": previous["slug"], "gap_days": round(gap, 1)}
            )
    return {
        "status": "ok",
        "draft_count": len(drafts),
        "min_gap_days": min_gap,
        "overdue": overdue,
        "gap_violations": gap_violations,
    }


def parse_url_locs(xml_text: str) -> list[str]:
    root = ET.fromstring(xml_text)
    tag = root.tag.split("}")[-1]
    urls: list[str] = []
    if tag == "sitemapindex":
        for sitemap in root.findall(".//{*}sitemap"):
            loc = sitemap.find("{*}loc")
            if loc is not None and loc.text:
                urls.append(loc.text.strip())
    elif tag == "urlset":
        for url_node in root.findall(".//{*}url"):
            loc = url_node.find("{*}loc")
            if loc is not None and loc.text:
                urls.append(loc.text.strip())
    return urls


def parse_sitemap_lastmods(xml_text: str) -> dict[str, dt.datetime]:
    root = ET.fromstring(xml_text)
    mapping: dict[str, dt.datetime] = {}
    for url_node in root.findall(".//{*}url"):
        loc = url_node.find("{*}loc")
        lastmod = url_node.find("{*}lastmod")
        if loc is None or not loc.text or lastmod is None or not lastmod.text:
            continue
        try:
            normalized = lastmod.text.strip().replace("Z", "+00:00")
            parsed = dt.datetime.fromisoformat(normalized)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=dt.timezone.utc)
            mapping[loc.text.strip()] = parsed.astimezone(dt.timezone.utc)
        except ValueError:
            continue
    return mapping


def collect_published_urls(
    fetch_text: Callable[[str], str],
    base_url: str,
    sitemap_index: str = "/sitemap-index.xml",
) -> tuple[list[str], dict[str, dt.datetime]]:
    index_url = f"{base_url.rstrip('/')}{sitemap_index}"
    index_xml = fetch_text(index_url)
    # A site with one sitemap (a `urlset`, not a `sitemapindex`) lists its pages right there.
    if ET.fromstring(index_xml).tag.split("}")[-1] == "urlset":
        return sorted(set(parse_url_locs(index_xml))), parse_sitemap_lastmods(index_xml)
    child_sitemaps = parse_url_locs(index_xml)
    page_urls: list[str] = []
    lastmods: dict[str, dt.datetime] = {}
    for child_url in child_sitemaps:
        child_xml = fetch_text(child_url)
        page_urls.extend(parse_url_locs(child_xml))
        lastmods.update(parse_sitemap_lastmods(child_xml))
    deduped = sorted(set(page_urls))
    return deduped, lastmods


def impression_weighted_position(impressions: int, position: float) -> float:
    return float(position) if impressions > 0 else 0.0


def aggregate_gsc_weekly(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, float]] = {}
    for row in rows:
        keys = row.get("keys") or []
        if not keys:
            continue
        day = dt.date.fromisoformat(str(keys[0]))
        week_start = day - dt.timedelta(days=day.weekday())
        label = week_start.isoformat()
        bucket = buckets.setdefault(
            label, {"clicks": 0.0, "impressions": 0.0, "position_weight": 0.0}
        )
        clicks = float(row.get("clicks", 0))
        impressions = float(row.get("impressions", 0))
        position = float(row.get("position", 0))
        bucket["clicks"] += clicks
        bucket["impressions"] += impressions
        bucket["position_weight"] += position * impressions
    weekly: list[dict[str, Any]] = []
    for week_start in sorted(buckets.keys())[-8:]:
        bucket = buckets[week_start]
        impressions = bucket["impressions"]
        position = (
            bucket["position_weight"] / impressions if impressions > 0 else 0.0
        )
        weekly.append(
            {
                "week_start": week_start,
                "clicks": int(bucket["clicks"]),
                "impressions": int(impressions),
                "position": round(position, 4),
            }
        )
    return weekly


def gsc_summary_from_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    clicks = sum(int(row.get("clicks", 0)) for row in rows)
    impressions = sum(int(row.get("impressions", 0)) for row in rows)
    position_weight = sum(
        float(row.get("position", 0)) * int(row.get("impressions", 0)) for row in rows
    )
    ctr = (clicks / impressions) if impressions else 0.0
    position = (position_weight / impressions) if impressions else 0.0
    return {
        "clicks": clicks,
        "impressions": impressions,
        "ctr": round(ctr, 6),
        "position": round(position, 4),
    }


def merge_query_page_rows(rows: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    sorted_rows = sorted(
        rows, key=lambda row: int(row.get("impressions", 0)), reverse=True
    )
    best: dict[str, dict[str, Any]] = {}
    for row in sorted_rows:
        keys = row.get("keys") or []
        if len(keys) < 2:
            continue
        query, page = str(keys[0]), str(keys[1])
        impressions = int(row.get("impressions", 0))
        position = float(row.get("position", 0))
        clicks = int(row.get("clicks", 0))
        ctr = float(row.get("ctr", 0))
        existing = best.get(query)
        if existing is None or position < float(existing["position"]):
            best[query] = {
                "query": query,
                "page": page,
                "clicks": clicks,
                "impressions": impressions,
                "ctr": round(ctr, 6),
                "position": round(position, 4),
            }
    merged = sorted(best.values(), key=lambda item: item["impressions"], reverse=True)
    return merged[:limit]


def merge_page_rows(
    current_rows: list[dict[str, Any]],
    previous_rows: list[dict[str, Any]],
    limit: int,
) -> list[dict[str, Any]]:
    previous_map: dict[str, dict[str, Any]] = {}
    for row in previous_rows:
        keys = row.get("keys") or []
        if not keys:
            continue
        page = str(keys[0])
        previous_map[page] = {
            "prev_impressions": int(row.get("impressions", 0)),
            "prev_position": round(float(row.get("position", 0)), 4),
        }
    pages: list[dict[str, Any]] = []
    for row in sorted(
        current_rows, key=lambda item: int(item.get("impressions", 0)), reverse=True
    )[:limit]:
        keys = row.get("keys") or []
        if not keys:
            continue
        page = str(keys[0])
        prev = previous_map.get(page, {"prev_impressions": 0, "prev_position": 0.0})
        pages.append(
            {
                "page": page,
                "clicks": int(row.get("clicks", 0)),
                "impressions": int(row.get("impressions", 0)),
                "ctr": round(float(row.get("ctr", 0)), 6),
                "position": round(float(row.get("position", 0)), 4),
                "prev_impressions": prev["prev_impressions"],
                "prev_position": prev["prev_position"],
            }
        )
    return pages


DESKTOP_FILTER = [{"dimension": "device", "operator": "equals", "expression": "DESKTOP"}]


def mark_burst_pages(
    pages: list[dict[str, Any]],
    desktop_rows: list[dict[str, Any]],
    cfg: dict[str, Any],
) -> int:
    """Flag pages whose non-desktop impressions look like a scraper burst and add their desktop figures.

    Adds `desktop_impressions`, `desktop_position`, `desktop_ctr` and `burst_suspected` to every page that has
    desktop data. Findings use the desktop numbers for flagged pages (`clean_metrics`). Returns the flag count.
    """
    desktop: dict[str, dict[str, float]] = {}
    for row in desktop_rows:
        keys = row.get("keys") or []
        if keys:
            desktop[str(keys[0])] = {
                "impressions": float(row.get("impressions", 0)),
                "clicks": float(row.get("clicks", 0)),
                "position": float(row.get("position", 0)),
            }
    flagged = 0
    for page in pages:
        page["burst_suspected"] = False
        d = desktop.get(str(page.get("page")))
        if not d or d["impressions"] <= 0:
            continue
        impressions = float(page.get("impressions", 0))
        other = impressions - d["impressions"]
        page["desktop_impressions"] = int(d["impressions"])
        page["desktop_position"] = round(d["position"], 4)
        page["desktop_ctr"] = round(d["clicks"] / d["impressions"], 6)
        if other < float(cfg.get("min_other_impressions", 200)) or impressions <= 0:
            continue
        if other / impressions < float(cfg.get("min_other_share", 0.5)):
            continue
        other_position = (float(page.get("position", 0)) * impressions - d["position"] * d["impressions"]) / other
        if other_position - d["position"] >= float(cfg.get("min_position_gap", 8.0)):
            page["burst_suspected"] = True
            flagged += 1
    return flagged


def clean_metrics(page: dict[str, Any]) -> tuple[int, float, float]:
    """(impressions, position, ctr) to judge a page on: desktop only when a burst is suspected."""
    if page.get("burst_suspected") and page.get("desktop_impressions"):
        return (
            int(page["desktop_impressions"]),
            float(page["desktop_position"]),
            float(page["desktop_ctr"]),
        )
    return (
        int(page.get("impressions", 0)),
        float(page.get("position", 0)),
        float(page.get("ctr", 0)),
    )


def filter_burst_queries(
    queries: list[dict[str, Any]],
    desktop_rows: list[dict[str, Any]],
    burst_pages: set[str],
) -> list[dict[str, Any]]:
    """On burst-suspected pages keep only queries that also appear on desktop, with their desktop figures."""
    desktop: dict[tuple[str, str], dict[str, Any]] = {}
    for row in desktop_rows:
        keys = row.get("keys") or []
        if len(keys) >= 2:
            desktop[(str(keys[0]), str(keys[1]))] = row
    cleaned: list[dict[str, Any]] = []
    for row in queries:
        if row.get("page") not in burst_pages:
            cleaned.append(row)
            continue
        match = desktop.get((str(row.get("query")), str(row.get("page"))))
        if match is None:
            continue
        cleaned.append(
            {
                **row,
                "clicks": int(match.get("clicks", 0)),
                "impressions": int(match.get("impressions", 0)),
                "ctr": round(float(match.get("ctr", 0)), 6),
                "position": round(float(match.get("position", 0)), 4),
                "desktop_only": True,
            }
        )
    return cleaned


def split_daily_device_rows(rows: list[dict[str, Any]]) -> dict[str, dict[str, list[float]]]:
    """Search Console rows keyed [date, device] -> {date: {"desktop": [clicks, impressions, position weight], "other": [...]}}.

    "other" is every non-desktop device (mobile and tablet). Position is stored as an impression weight so days add up.
    """
    days: dict[str, dict[str, list[float]]] = {}
    for row in rows:
        keys = row.get("keys") or []
        if len(keys) < 2:
            continue
        day, device = str(keys[0]), str(keys[1]).upper()
        entry = days.setdefault(day, {"desktop": [0.0, 0.0, 0.0], "other": [0.0, 0.0, 0.0]})
        bucket = entry["desktop" if device == "DESKTOP" else "other"]
        impressions = float(row.get("impressions", 0))
        bucket[0] += float(row.get("clicks", 0))
        bucket[1] += impressions
        bucket[2] += float(row.get("position", 0)) * impressions
    return days


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def detect_burst_days(days: dict[str, dict[str, list[float]]], cfg: dict[str, Any]) -> list[str]:
    """Days on which non-desktop impressions explode far down the results (SERP scrapers), without more clicks.

    A day is a burst day when its non-desktop impressions are at least `day_min_ratio` times the median non-desktop
    day of the series and at least `day_min_extra_impressions` above it, and those impressions rank at least
    `day_min_position_gap` positions worse than the day's desktop impressions. Desktop numbers are left alone.
    """
    if not cfg.get("enabled", True) or not days:
        return []
    ratio = float(cfg.get("day_min_ratio", 2.0))
    extra = float(cfg.get("day_min_extra_impressions", 1000))
    gap = float(cfg.get("day_min_position_gap", 6.0))
    baseline = _median([entry["other"][1] for entry in days.values() if entry["other"][1] > 0])
    flagged: list[str] = []
    for day, entry in sorted(days.items()):
        other_impressions = entry["other"][1]
        if other_impressions < ratio * baseline or other_impressions - baseline < extra:
            continue
        other_position = entry["other"][2] / other_impressions
        desktop_impressions = entry["desktop"][1]
        desktop_position = entry["desktop"][2] / desktop_impressions if desktop_impressions else 0.0
        if other_position - desktop_position >= gap:
            flagged.append(day)
    return flagged


def _window_days(start: str, end: str) -> list[str]:
    first, last = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    return [(first + dt.timedelta(days=offset)).isoformat() for offset in range((last - first).days + 1)]


def _device_totals(buckets: list[list[float]]) -> dict[str, Any]:
    clicks = sum(item[0] for item in buckets)
    impressions = sum(item[1] for item in buckets)
    weight = sum(item[2] for item in buckets)
    return {
        "clicks": int(clicks),
        "impressions": int(impressions),
        "ctr": round(clicks / impressions, 6) if impressions else 0.0,
        "position": round(weight / impressions, 4) if impressions else 0.0,
    }


def _weekday_balanced_per_day(clean_days: list[str], days: dict[str, dict[str, list[float]]]) -> tuple[float, float]:
    """(impressions, clicks) per day over the given days, weighted 5 weekdays to 2 weekend days.

    Burst days are not spread evenly over the week; without this a window that lost its weekend days would read higher.
    Falls back to the plain mean when the days contain only weekdays or only weekend days.
    """
    groups: dict[bool, list[tuple[float, float]]] = {False: [], True: []}
    for day in clean_days:
        entry = days[day]
        groups[dt.date.fromisoformat(day).weekday() >= 5].append(
            (entry["desktop"][1] + entry["other"][1], entry["desktop"][0] + entry["other"][0])
        )
    if not clean_days:
        return 0.0, 0.0

    def mean(items: list[tuple[float, float]], index: int) -> float:
        return sum(item[index] for item in items) / len(items)

    if groups[False] and groups[True]:
        return tuple(  # type: ignore[return-value]
            round((5 * mean(groups[False], index) + 2 * mean(groups[True], index)) / 7, 1) for index in (0, 1)
        )
    everything = groups[False] + groups[True]
    return round(mean(everything, 0), 1), round(mean(everything, 1), 1)


def build_device_section(
    days: dict[str, dict[str, list[float]]], windows: dict[str, list[str]], burst_cfg: dict[str, Any]
) -> dict[str, Any]:
    """Desktop and non-desktop totals per window, plus the totals over burst-free days (and per such day).

    The burst-free numbers are the ones to judge performance and experiments on: a scraper burst adds impressions
    far down the results and no clicks, so it moves impressions, CTR and position without any change in demand.
    """
    burst_days = detect_burst_days(days, burst_cfg)
    section: dict[str, Any] = {"status": "ok", "burst_days": []}
    for name in ("current", "previous"):
        start, end = windows[name]
        in_window = [day for day in _window_days(start, end) if day in days]
        burst_in_window = [day for day in in_window if day in burst_days]
        clean_days = [day for day in in_window if day not in burst_days]
        section["burst_days"].extend(burst_in_window)
        clean = _device_totals([days[day][side] for day in clean_days for side in ("desktop", "other")])
        count = len(clean_days)
        per_day = _weekday_balanced_per_day(clean_days, days)
        section[name] = {
            "days": len(in_window),
            "burst_days": burst_in_window,
            "desktop": _device_totals([days[day]["desktop"] for day in in_window]),
            "other": _device_totals([days[day]["other"] for day in in_window]),
            "clean": {
                **clean,
                "days": count,
                "impressions_per_day": per_day[0],
                "clicks_per_day": per_day[1],
            },
        }
    section["burst_days"] = sorted(section["burst_days"])
    return section


def is_ai_source(source: str) -> bool:
    lowered = source.casefold()
    return any(term in lowered for term in AI_SOURCE_TERMS)


def safe_reason(message: str) -> str:
    lowered = message.casefold()
    if any(
        token in lowered
        for token in (
            "private_key",
            "private-key",
            "bearer ",
            "service_account_json",
            "eyj",
            "token-",
            " leaked",
        )
    ):
        return "request failed"
    return message[:200]


def unavailable_section(reason: str) -> dict[str, Any]:
    return {"status": "unavailable", "reason": safe_reason(reason)}


def _finding(
    finding_id: str,
    severity: str,
    title: str,
    detail: str,
    url: str | None = None,
) -> dict[str, Any]:
    return {
        "id": finding_id,
        "severity": severity,
        "title": title,
        "detail": detail,
        "url": url,
    }


def build_findings(report: dict[str, Any], thresholds: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []

    if report.get("bot_days"):
        findings.append(
            _finding(
                "bot_days",
                "info",
                "Bot spike days left out of the Plausible numbers",
                (
                    f"{', '.join(report['bot_days'])}: visitors jumped far above the days around them while the visit "
                    "duration collapsed (a headless-browser bot, not readers). Visitors, conversion rates and page tables "
                    "skip these days; do not read the days as a traffic or conversion change."
                ),
            )
        )

    if report.get("bot_clusters"):
        findings.append(
            _finding(
                "bot_clusters",
                "attention",
                "Bot cluster: this traffic is still counted in the Plausible numbers",
                "; ".join(bot_cluster_text(cluster) for cluster in report["bot_clusters"]) + ".",
            )
        )

    gsc = report.get("gsc")
    if isinstance(gsc, dict) and gsc.get("status") == "ok":
        burst_current = ((gsc.get("devices") or {}).get("current") or {}).get("burst_days") or []
        if burst_current:
            findings.append(
                _finding(
                    "burst_days",
                    "info",
                    "Burst days in the current window",
                    (
                        f"{len(burst_current)} day(s) ({', '.join(burst_current)}) had a scraper-like jump in non-desktop "
                        "impressions far down the results. Read impressions, CTR and position, and every experiment, "
                        "on the desktop or burst-days-excluded numbers."
                    ),
                )
            )
        ctr_cfg = thresholds["ctr_opportunity"]
        for page in gsc.get("pages", []):
            impressions, position, ctr = clean_metrics(page)
            if (
                impressions >= ctr_cfg["min_impressions"]
                and ctr_cfg["position_min"] <= position <= ctr_cfg["position_max"]
                and ctr <= ctr_cfg["max_ctr"]
            ):
                findings.append(
                    _finding(
                        "ctr_opportunity",
                        "attention",
                        "Rewrite title or meta description",
                        (
                            f"Page ranks near position {position:.1f} with "
                            f"{impressions} impressions but CTR is {ctr * 100:.1f}%."
                            + (
                                " Desktop numbers: a non-desktop impression burst is suspected on this page."
                                if page.get("burst_suspected")
                                else ""
                            )
                        ),
                        page.get("page"),
                    )
                )

        strike_cfg = thresholds["striking_distance"]
        for query_row in gsc.get("queries", []):
            impressions = int(query_row.get("impressions", 0))
            position = float(query_row.get("position", 0))
            if (
                impressions >= strike_cfg["min_impressions"]
                and strike_cfg["position_min"] <= position <= strike_cfg["position_max"]
            ):
                findings.append(
                    _finding(
                        "striking_distance",
                        "info",
                        "Query in striking distance",
                        (
                            f"Query \"{query_row.get('query', '')}\" averages position "
                            f"{position:.1f} with {impressions} impressions."
                        ),
                        query_row.get("page"),
                    )
                )

        gap_cfg = thresholds["content_gap"]
        for query_row in gsc.get("queries", []):
            impressions = int(query_row.get("impressions", 0))
            position = float(query_row.get("position", 0))
            if impressions >= gap_cfg["min_impressions"] and position > gap_cfg["min_position"]:
                findings.append(
                    _finding(
                        "content_gap",
                        "info",
                        "Content gap opportunity",
                        (
                            f"Query \"{query_row.get('query', '')}\" has {impressions} "
                            f"impressions but averages position {position:.1f}."
                        ),
                        query_row.get("page"),
                    )
                )

        drop_cfg = thresholds["traffic_drop"]
        summary = gsc.get("summary", {})
        current = summary.get("current", {})
        previous = summary.get("previous", {})
        prev_impressions = int(previous.get("impressions", 0))
        if prev_impressions >= drop_cfg["min_previous_impressions"]:
            for metric, label in (("impressions", "Impressions"), ("clicks", "Clicks")):
                cur_val = float(current.get(metric, 0))
                prev_val = float(previous.get(metric, 0))
                if prev_val > 0 and (prev_val - cur_val) / prev_val > drop_cfg["drop_ratio"]:
                    findings.append(
                        _finding(
                            "traffic_drop",
                            "attention",
                            f"{label} dropped versus prior window",
                            (
                                f"{label} fell from {int(prev_val)} to {int(cur_val)} "
                                f"({((cur_val - prev_val) / prev_val) * 100:.1f}% change)."
                            ),
                            None,
                        )
                    )
                    break

        for page in gsc.get("pages", []):
            if page.get("burst_suspected"):
                continue  # impressions are inflated by a non-desktop burst, a drop is not a real drop
            prev_impressions = int(page.get("prev_impressions", 0))
            impressions = int(page.get("impressions", 0))
            if prev_impressions >= drop_cfg["min_previous_impressions"]:
                if (prev_impressions - impressions) / prev_impressions > drop_cfg["drop_ratio"]:
                    findings.append(
                        _finding(
                            "traffic_drop",
                            "attention",
                            "Page impressions dropped",
                            (
                                f"Impressions fell from {prev_impressions} to "
                                f"{impressions} on this URL."
                            ),
                            page.get("page"),
                        )
                    )

    index = report.get("index")
    if isinstance(index, dict) and index.get("status") == "ok":
        min_age = int(thresholds.get("not_indexed_after_days", 14))
        for row in index.get("urls", []):
            if row.get("status") == "error":
                continue
            age_days = row.get("age_days")
            if age_days is None or age_days < min_age:
                continue
            verdict = str(row.get("verdict", ""))
            coverage = str(row.get("coverage_state", ""))
            indexed = verdict == "PASS" or coverage.startswith("Submitted and indexed")
            if not indexed:
                findings.append(
                    _finding(
                        "not_indexed",
                        "problem",
                        "Published URL not indexed",
                        (
                            f"URL is {age_days} days old with verdict {verdict} "
                            f"and coverage {coverage}."
                        ),
                        row.get("url"),
                    )
                )
            if row.get("canonical_matches") is False:
                findings.append(
                    _finding(
                        "canonical_mismatch",
                        "problem",
                        "Canonical mismatch",
                        (
                            "Google selected a different canonical than this URL."
                        ),
                        row.get("url"),
                    )
                )

    drafts = report.get("drafts")
    if isinstance(drafts, dict) and drafts.get("status") == "ok":
        for item in drafts.get("overdue", []):
            findings.append(
                _finding(
                    "overdue_draft",
                    "problem",
                    "Draft is overdue and unpublished",
                    (
                        f"{item['slug']} was scheduled for {item['scheduled_for']} ({item['days_overdue']} days ago) "
                        "and is still unpublished. Check the publisher workflow log and reschedule the draft queue "
                        "so the next publish passes the cadence validation."
                    ),
                    None,
                )
            )
        for item in drafts.get("gap_violations", []):
            findings.append(
                _finding(
                    "draft_cadence",
                    "problem",
                    "Draft too close to the previous article",
                    (
                        f"{item['slug']} is scheduled {item['gap_days']} days after {item['previous']} "
                        f"(minimum {drafts.get('min_gap_days')}). The publisher or site validation will fail on it."
                    ),
                    None,
                )
            )

    http = report.get("http")
    if isinstance(http, dict) and http.get("status") == "ok":
        for check in http.get("checks", []):
            if not check.get("ok", False):
                findings.append(
                    _finding(
                        "http_error",
                        "problem",
                        "HTTP check failed",
                        f"URL returned status {check.get('status_code')}.",
                        check.get("url"),
                    )
                )

    plausible = report.get("plausible")
    if isinstance(plausible, dict) and plausible.get("status") == "ok":
        for source in plausible.get("ai_sources", []):
            visitors = int(source.get("visitors", 0))
            if visitors > 0:
                findings.append(
                    _finding(
                        "ai_referral",
                        "info",
                        "AI referral traffic",
                        (
                            f"Source {source.get('source')} sent {visitors} visitors "
                            "this window."
                        ),
                        None,
                    )
                )

    conversion = plausible.get("conversion") if isinstance(plausible, dict) else None
    if isinstance(conversion, dict):
        findings.extend(_conversion_findings(conversion, thresholds))

    capped: list[dict[str, Any]] = []
    for finding_id in (
        "bot_clusters",
        "ctr_opportunity",
        "striking_distance",
        "content_gap",
        "not_indexed",
        "overdue_draft",
        "draft_cadence",
        "canonical_mismatch",
        "traffic_drop",
        "conversion_gap",
        "conversion_drop",
        "http_error",
        "ai_referral",
    ):
        group = [item for item in findings if item["id"] == finding_id]
        group.sort(
            key=lambda item: _finding_sort_key(item, report),
            reverse=True,
        )
        capped.extend(group[:10])
    return capped


def _conversion_findings(conversion: dict[str, Any], thresholds: dict[str, Any]) -> list[dict[str, Any]]:
    """`conversion_gap` and `conversion_drop` per page, for every KPI (or the legacy primary goal)."""
    blocks = conversion.get("kpis")
    if not isinstance(blocks, list) or not blocks:
        blocks = [{"primary": True, **(conversion.get("primary") or {}), "pages": conversion.get("pages", [])}]
    findings: list[dict[str, Any]] = []
    for block in blocks:
        for finding in _kpi_page_findings(block, thresholds):
            if block.get("id"):
                finding["kpi"] = block["id"]
            if not block.get("primary"):
                finding["title"] += f" ({block.get('label')})"
                finding["detail"] += f" KPI `{block.get('id')}`."
            findings.append(finding)
    return findings


def _kpi_page_findings(block: dict[str, Any], thresholds: dict[str, Any]) -> list[dict[str, Any]]:
    gap_cfg = {**DEFAULT_THRESHOLDS["conversion_gap"], **thresholds.get("conversion_gap", {})}
    drop_cfg = {**DEFAULT_THRESHOLDS["conversion_drop"], **thresholds.get("conversion_drop", {})}
    site_rate = block.get("rate")
    findings: list[dict[str, Any]] = []
    pages = sorted(block.get("pages") or [], key=lambda item: int(item.get("visitors", 0)), reverse=True)
    for page in pages:
        visitors = int(page.get("visitors", 0))
        rate = page.get("rate")
        if site_rate and rate is not None and rate < site_rate * gap_cfg["max_ratio"]:
            findings.append(
                _finding(
                    "conversion_gap",
                    "attention",
                    "Page converts below the site average",
                    (
                        f"{page['page']} has {visitors} visitors and converts at {rate * 100:.1f}% "
                        f"against {site_rate * 100:.1f}% for the site."
                    ),
                    page["page"],
                )
            )
        previous_visitors = int(page.get("visitors_previous", 0))
        previous_rate = page.get("rate_previous")
        if (
            visitors >= drop_cfg["min_previous_visitors"]
            and previous_visitors >= drop_cfg["min_previous_visitors"]
            and rate is not None
            and previous_rate
            and (previous_rate - rate) / previous_rate >= drop_cfg["drop_ratio"]
        ):
            z = two_proportion_z(
                int(page.get("goal_visitors_previous", 0)),
                previous_visitors,
                int(page.get("goal_visitors", 0)),
                visitors,
            )
            if z is not None and z < -1.96:
                findings.append(
                    _finding(
                        "conversion_drop",
                        "attention",
                        "Page conversion rate dropped",
                        (
                            f"{page['page']} fell from {previous_rate * 100:.1f}% "
                            f"({page.get('goal_visitors_previous', 0)} of {previous_visitors}) to {rate * 100:.1f}% "
                            f"({page.get('goal_visitors', 0)} of {visitors}), z = {z:.2f}."
                        ),
                        page["page"],
                    )
                )
    return findings


def _finding_sort_key(item: dict[str, Any], report: dict[str, Any]) -> int:
    url = item.get("url")
    if not url:
        return 0
    gsc = report.get("gsc")
    if isinstance(gsc, dict):
        for page in gsc.get("pages", []):
            if page.get("page") == url:
                return int(page.get("impressions", 0))
        for query_row in gsc.get("queries", []):
            if query_row.get("page") == url:
                return int(query_row.get("impressions", 0))
    index = report.get("index")
    if isinstance(index, dict):
        for row in index.get("urls", []):
            if row.get("url") == url:
                return int(row.get("age_days") or 0)
    return 0


def format_pct(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value:+.1f}%"


def format_num(value: float | int | None, decimals: int = 1) -> str:
    if value is None:
        return "-"
    if decimals == 0:
        return f"{int(value)}"
    return f"{float(value):.{decimals}f}"


def _rate_text(rate: float | None) -> str:
    return "-" if rate is None else f"{rate * 100:.1f}%"


def _conversion_markdown(conversion: Any) -> list[str]:
    if not isinstance(conversion, dict):
        return []
    blocks = conversion.get("kpis")
    if not isinstance(blocks, list) or not blocks:
        blocks = [{"id": None, "primary": True, **conversion["primary"], "pages": conversion.get("pages", [])}]
    lines = [
        "## Conversion",
        "",
        "Every KPI is a visit-to-goal rate: unique visitors who reached the goal / all unique visitors in the window.",
        "",
        "| Goal | Goal visitors | Visitors | Rate | Previous rate | KPI id |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in blocks:
        kpi_id = f"`{row['id']}`" + (" (primary)" if row.get("primary") else "") if row.get("id") else "-"
        lines.append(
            f"| {row['label']} | {format_num(row.get('goal_visitors'), 0)} | {row['visitors']} | "
            f"{_rate_text(row['rate'])} | {_rate_text(row['rate_previous'])} | {kpi_id} |"
        )
    for row in conversion.get("secondary", []):
        lines.append(
            f"| {row['label']} | {row['goal_visitors']} | {row['visitors']} | "
            f"{_rate_text(row['rate'])} | {_rate_text(row['rate_previous'])} | - |"
        )
    counted = []
    for row in blocks:
        if not row.get("id"):
            continue
        what = [f'goals {", ".join(repr(name) for name in row.get("goal_names") or [])}'] if row.get("goal_names") else []
        if row.get("page_paths"):
            what.append(f"visits to {', '.join(row['page_paths'])}")
        text = f"- `{row['id']}` counts {' or '.join(what) if what else 'nothing (no goal matched)'}"
        if row.get("missing_goal_terms"):
            text += f"; not found in Plausible: {', '.join(repr(t) for t in row['missing_goal_terms'])}"
        counted.append(text)
    if counted:
        lines.extend(["", "What each KPI counts:", "", *counted])
    for row in blocks:
        pages = row.get("pages") or []
        if not pages:
            continue
        title = f"{row['label']} (`{row['id']}`)" if row.get("id") else "primary goal"
        by = " by entry page" if row.get("page_dimension") == "visit:entry_page" else ""
        lines.extend(
            [
                "",
                f"### Conversion per page{by}: {title}",
                "",
                "| Page | Visitors | Goal visitors | Rate | Previous rate |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for page in pages:
            lines.append(
                f"| {page['page']} | {page['visitors']} | {page['goal_visitors']} | "
                f"{_rate_text(page['rate'])} | {_rate_text(page['rate_previous'])} |"
            )
    for breakdown in conversion.get("breakdowns", []):
        if not breakdown.get("rows"):
            continue
        lines.extend(
            ["", f"### Primary goal by `{breakdown['prop']}` (visitors / events)", "", "| Value | Visitors / events |", "| --- | ---: |"]
        )
        for row in breakdown["rows"]:
            lines.append(f"| {row['value']} | {row['visitors']} / {row['events']} |")
    feasibility = conversion.get("test_feasibility") or {}
    sample = feasibility.get("required_sample_per_arm")
    weeks = feasibility.get("weeks_for_one_test")
    if sample and weeks:
        lines.extend(
            [
                "",
                (
                    f"Test feasibility: detecting a {feasibility['relative_lift'] * 100:.0f}% relative lift on the primary "
                    f"rate needs about {sample} visitors per arm, so one clean A/B test takes about {weeks} weeks at "
                    f"{feasibility['weekly_visitors']} visitors per week. A weekly before/after is mostly noise."
                ),
            ]
        )
    others = [row for row in blocks if row.get("id") and not row.get("primary")]
    if others:
        lines.extend(["", "Test feasibility per KPI (15% relative lift, two arms):", ""])
        for row in others:
            other = row.get("test_feasibility") or {}
            if other.get("required_sample_per_arm") and other.get("weeks_for_one_test"):
                lines.append(
                    f"- `{row['id']}`: about {other['required_sample_per_arm']} visitors per arm, about {other['weeks_for_one_test']} weeks"
                )
            else:
                lines.append(f"- `{row['id']}`: no rate yet, no test is feasible")
    warnings = conversion.get("warnings") or []
    if warnings:
        lines.extend(["", "Conversion data warnings:", "", *[f"- {warning}" for warning in warnings[:10]]])
    lines.append("")
    return lines


def _seo_experiment_markdown(experiments: list[dict[str, Any]]) -> list[str]:
    table: list[str] = []
    unread = 0
    for item in experiments:
        status = str(item.get("status", ""))
        path = item.get("path") or item.get("page") or "-"
        if "page_numbers" not in item:
            unread += 1
            continue
        page = item["page_numbers"]
        change = item.get("clean_ctr_change_vs_site")
        table.append(
            f"| {path} | {item.get('merged_on', '-')} | {status} ({item.get('days_after', '-')} days after) "
            f"| {page['before']['desktop']['impressions']} / {page['after']['desktop']['impressions']} "
            f"| {page['before']['clean']['impressions']} / {page['after']['clean']['impressions']} "
            f"| {page['before']['clean']['ctr'] * 100:.2f}% / {page['after']['clean']['ctr'] * 100:.2f}% "
            f"| {'-' if change is None else f'{change * 100:+.0f}%'} |"
        )
    lines = ["## SEO experiment read-outs", ""]
    if table:
        lines.extend(
            [
                "Search Console, 28 days before and after the merge. Desktop = desktop only. Clean = all devices with the site's "
                "burst days left out. Judge an experiment on the clean CTR change relative to the site, not on blended "
                "impressions or position.",
                "",
                "| Page | Merged | Status | Desktop imp before / after | Clean imp before / after | Clean CTR before / after | CTR change vs site |",
                "| --- | --- | --- | --- | --- | --- | --- |",
                *table,
            ]
        )
    if unread:
        if table:
            lines.append("")
        lines.append(f"{unread} pending experiment(s) are not read yet: not merged, or fewer than 7 days after the merge.")
    lines.append("")
    return lines


def render_markdown(report: dict[str, Any]) -> str:
    week = report.get("report_week", "")
    windows = report.get("windows", {})
    current = windows.get("current", ["", ""])
    previous = windows.get("previous", ["", ""])
    lines: list[str] = [
        f"# Organic report {week}",
        "",
        f"Current window: {current[0]} to {current[1]}",
        f"Previous window: {previous[0]} to {previous[1]}",
        "",
        "## Headline",
        "",
        "| Metric | Current | Previous | Change |",
        "| --- | ---: | ---: | ---: |",
    ]

    headline = report.get("headline", {})
    metrics = [
        ("GSC impressions", "gsc_impressions", "gsc_impressions_prev"),
        ("GSC clicks", "gsc_clicks", "gsc_clicks_prev"),
        ("Queries in top 20", "queries_top20", None),
        ("Average position", "avg_position", "avg_position_prev"),
        ("Desktop impressions", "desktop_impressions", "desktop_impressions_prev"),
        ("Desktop clicks", "desktop_clicks", "desktop_clicks_prev"),
        ("Desktop position", "desktop_position", "desktop_position_prev"),
        ("Impressions per day, burst days excluded", "clean_impressions_per_day", "clean_impressions_per_day_prev"),
        ("Clicks per day, burst days excluded", "clean_clicks_per_day", "clean_clicks_per_day_prev"),
        ("Position, burst days excluded", "clean_position", "clean_position_prev"),
        ("Burst days", "burst_days", "burst_days_prev"),
        ("Google AI impressions (AI Overviews and AI Mode)", "ai_impressions", "ai_impressions_prev"),
        ("Google AI clicks", "ai_clicks", "ai_clicks_prev"),
        ("Plausible visitors (all sources)", "plausible_visitors", "plausible_visitors_prev"),
        ("Organic search visitors", "organic_visitors", "organic_visitors_prev"),
        ("AI assistant visitors", "ai_visitors", "ai_visitors_prev"),
        (
            f"{report.get('headline', {}).get('conversion_label') or DEFAULT_CONVERSION_LABEL} (organic search)",
            "organic_conversion_visitors",
            "organic_conversion_visitors_prev",
        ),
        (
            f"{report.get('headline', {}).get('conversion_label') or DEFAULT_CONVERSION_LABEL} (AI assistants)",
            "ai_conversion_visitors",
            "ai_conversion_visitors_prev",
        ),
        (
            f"{report.get('headline', {}).get('conversion_label') or DEFAULT_CONVERSION_LABEL} (all sources)",
            "conversion_visitors",
            "conversion_visitors_prev",
        ),
        ("Indexed URLs (inspected)", "indexed_urls", None),
        ("Inspected URLs", "published_urls", None),
        ("Sitemap URLs", "sitemap_urls", None),
    ]
    os_name = headline.get("os_filter")
    if os_name:  # the qualified audience leads the table; every other Plausible row is all operating systems
        label = headline.get("conversion_label") or DEFAULT_CONVERSION_LABEL
        metrics[:0] = [
            (f"**{os_name} conversion rate**", "os_conversion_rate", "os_conversion_rate_prev"),
            (f"**{os_name} {label}**", "os_conversion_visitors", "os_conversion_visitors_prev"),
            (f"**{os_name} visitors**", "os_visitors", "os_visitors_prev"),
        ]
    for label, current_key, previous_key in metrics:
        cur = headline.get(current_key)
        prev = headline.get(previous_key) if previous_key else None
        change = (
            format_pct(percentage_change(cur, prev))
            if previous_key
            else "-"
        )
        if current_key == "os_conversion_rate":
            cur_text = _rate_text(cur)
        elif isinstance(cur, float):
            cur_text = format_num(cur)
        elif cur is None:
            cur_text = "-"
        else:
            cur_text = str(cur)
        if previous_key:
            if current_key == "os_conversion_rate":
                prev_text = _rate_text(prev)
            elif isinstance(prev, float):
                prev_text = format_num(prev)
            elif prev is None:
                prev_text = "-"
            else:
                prev_text = str(prev)
        else:
            prev_text = "-"
        lines.append(f"| {label} | {cur_text} | {prev_text} | {change} |")

    devices = (report.get("gsc") or {}).get("devices") if isinstance(report.get("gsc"), dict) else None
    if isinstance(devices, dict) and devices.get("burst_days"):
        in_current = (devices.get("current") or {}).get("burst_days") or []
        in_previous = (devices.get("previous") or {}).get("burst_days") or []
        lines.extend(
            [
                "",
                "Burst days (a scraper-like jump in non-desktop impressions far down the results, no extra clicks): "
                f"current {', '.join(in_current) or 'none'}; previous {', '.join(in_previous) or 'none'}. "
                "Judge headline trends and experiments on the desktop and burst-days-excluded rows, never on the blended ones.",
            ]
        )
    elif isinstance(devices, dict) and str(devices.get("status", "")).startswith("unavailable"):
        lines.extend(["", f"Device split {devices['status']}; only blended Search Console numbers are shown."])

    if report.get("bot_days"):
        lines.extend(
            [
                "",
                f"Bot spike days left out of every Plausible number: {', '.join(report['bot_days'])} "
                "(visitors far above the days around, visit duration collapsed).",
            ]
        )

    if report.get("bot_clusters"):
        lines.extend(["", "**Warning, bot cluster (still counted in the Plausible numbers):**", ""])
        lines.extend(f"- {bot_cluster_text(cluster)}" for cluster in report["bot_clusters"])
    elif report.get("bot_clusters_error"):
        lines.extend(["", f"Bot cluster check failed: {report['bot_clusters_error']}"])

    conversion = report.get("conversion")
    if isinstance(conversion, dict) and conversion.get("status") == "ok":
        lines.append("")
        lines.extend(organic_conversion.render_conversion_markdown(conversion, conversion.get("experiments")))

    findings = report.get("findings", [])
    if findings:
        lines.extend(["", "## Findings", ""])
        for severity in ("problem", "attention", "info"):
            group = [item for item in findings if item.get("severity") == severity]
            if not group:
                continue
            lines.append(f"### {severity.title()}")
            lines.append("")
            for item in group:
                url_suffix = f" ({item['url']})" if item.get("url") else ""
                lines.append(f"- **{item['title']}**{url_suffix}: {item['detail']}")
            lines.append("")

    index = report.get("index")
    if isinstance(index, dict) and index.get("status") == "ok":
        lines.extend(["## Index status", "", "| Path | Verdict | Last crawl | Age (days) |", "| --- | --- | --- | ---: |"])
        for row in index.get("urls", []):
            if row.get("status") == "error":
                continue
            path = urllib.parse.urlparse(str(row.get("url", ""))).path or str(row.get("url"))
            lines.append(
                "| "
                + " | ".join(
                    [
                        path,
                        str(row.get("verdict", "-")),
                        str(row.get("last_crawl_time") or "-"),
                        str(row.get("age_days") if row.get("age_days") is not None else "-"),
                    ]
                )
                + " |"
            )
        lines.append("")

    indexing = report.get("indexing")
    if isinstance(indexing, dict) and indexing.get("status") == "ok":
        lines.extend(["## Indexing requests", ""])
        labels = (
            ("requested", "Requested today"),
            ("failed", "Request failed"),
            ("waiting", "Waiting for the next request window"),
            ("gave_up", "Gave up after repeated requests (look at the page, not the request)"),
        )
        any_rows = False
        for key, label in labels:
            for item in indexing.get(key, []):
                any_rows = True
                extra = ""
                if key == "requested":
                    extra = f" (request {item.get('attempt')})"
                elif key == "failed":
                    extra = f": {item.get('reason')}"
                elif key in ("waiting", "gave_up"):
                    extra = f" ({item.get('attempts')} so far)"
                lines.append(f"- {label}: {item['url']}{extra}")
        for url in indexing.get("indexed_since_request", []):
            any_rows = True
            lines.append(f"- Indexed since we requested it: {url}")
        if not any_rows:
            lines.append("- Nothing needed an indexing request.")
        lines.append("")

    gsc = report.get("gsc")
    if isinstance(gsc, dict) and gsc.get("status") == "ok" and gsc.get("experiments"):
        lines.extend(_seo_experiment_markdown(gsc["experiments"]))
    if isinstance(gsc, dict) and gsc.get("status") == "ok":
        lines.extend(["## Top pages", "", "| Page | Impressions | Clicks | Position |", "| --- | ---: | ---: | ---: |"])
        for page in gsc.get("pages", [])[:10]:
            path = urllib.parse.urlparse(page["page"]).path
            flag = " (burst suspected)" if page.get("burst_suspected") else ""
            lines.append(
                f"| {path}{flag} | {page['impressions']} | {page['clicks']} | {format_num(page['position'])} |"
            )
        burst = gsc.get("burst") or {}
        if burst.get("pages"):
            lines.extend(
                [
                    "",
                    f"Burst filter: {len(burst['pages'])} page(s) have many non-desktop impressions far down the "
                    "results (scraper-like). Their CTR and position findings use desktop numbers only, and their "
                    "impression drops are ignored. Do not retitle a page because of its blended numbers.",
                ]
            )
        elif str(burst.get("status", "")).startswith("unavailable"):
            lines.extend(["", f"Burst filter {burst['status']}; blended numbers are used."])
        generative = gsc.get("generative_ai")
        if isinstance(generative, dict) and generative.get("pages"):
            lines.extend(
                [
                    "",
                    "## Top pages in Google AI features (AI Overviews and AI Mode)",
                    "",
                    "Search Console `scope: generativeAi`; included in the totals above. No queries or position exist for this scope.",
                    "",
                    "| Page | Impressions | Before | Clicks |",
                    "| --- | ---: | ---: | ---: |",
                ]
            )
            for page in generative["pages"][:10]:
                path = urllib.parse.urlparse(page["page"]).path
                lines.append(f"| {path} | {page['impressions']} | {page['prev_impressions']} | {page['clicks']} |")
        lines.extend(["", "## Top queries", "", "| Query | Impressions | Clicks | Position |", "| --- | ---: | ---: | ---: |"])
        for query_row in gsc.get("queries", [])[:15]:
            lines.append(
                f"| {query_row['query']} | {query_row['impressions']} | {query_row['clicks']} | {format_num(query_row['position'])} |"
            )
        lines.append("")

    plausible = report.get("plausible")
    if isinstance(plausible, dict) and plausible.get("status") == "ok":
        lines.extend(["## Traffic sources", "", "| Source | Visitors | Pageviews | Bounce rate |", "| --- | ---: | ---: | ---: |"])
        for source in plausible.get("sources", [])[:15]:
            bounce = source.get("bounce_rate")
            bounce_text = format_num(float(bounce) if bounce is not None else None)
            lines.append(
                f"| {source['source']} | {source['visitors']} | {source['pageviews']} | {bounce_text}% |"
            )
        ai_sources = plausible.get("ai_sources", [])
        if ai_sources:
            lines.extend(["", "## AI sources", "", "| Source | Visitors | Pageviews | Bounce rate |", "| --- | ---: | ---: | ---: |"])
            for source in ai_sources:
                bounce = source.get("bounce_rate")
                bounce_text = format_num(float(bounce) if bounce is not None else None)
                lines.append(
                    f"| {source['source']} | {source['visitors']} | {source['pageviews']} | {bounce_text}% |"
                )
        goals = plausible.get("goals", [])
        if goals:
            lines.extend(["", "## Goals", "", "| Goal | Visitors | Events | Conversion rate |", "| --- | ---: | ---: | ---: |"])
            for goal in goals:
                rate = goal.get("conversion_rate")
                rate_text = format_num(float(rate) if rate is not None else None)
                lines.append(
                    f"| {goal['goal']} | {goal['visitors']} | {goal['events']} | {rate_text}% |"
                )
        lines.append("")
        lines.extend(_conversion_markdown(plausible.get("conversion")))

    lines.extend(organic_lifecycle.render_markdown(report.get("lifecycle")))

    unavailable: list[str] = []
    for section in ("gsc", "index", "indexing", "http", "plausible", "conversion", "lifecycle"):
        payload = report.get(section)
        if isinstance(payload, dict) and payload.get("status") == "unavailable":
            unavailable.append(f"- {section}: {payload.get('reason', 'unavailable')}")
    if unavailable:
        lines.extend(["## Unavailable sections", ""] + unavailable + [""])

    return "\n".join(lines).rstrip() + "\n"


def _google_error_detail(error: urllib.error.HTTPError) -> str:
    """Short Google error status and message, for example ': PERMISSION_DENIED, Failed to verify the URL ownership.'"""
    try:
        body = json.loads(error.read().decode("utf-8", errors="replace"))
        info = body.get("error", {})
        status = str(info.get("status", "")).strip()
        message = str(info.get("message", "")).strip().splitlines()[0][:140] if info.get("message") else ""
    except (ValueError, AttributeError, OSError):
        return ""
    parts = [part for part in (status, message) if part]
    return ": " + ", ".join(parts) if parts else ""


class GSCClient:
    def __init__(
        self, service_account_json: str, *, timeout: float = 60.0, scope: str = GSC_SCOPE
    ) -> None:
        self._scope = scope
        if not service_account_json.strip():
            raise OrganicReportError("GSC_SERVICE_ACCOUNT_JSON is not set")
        try:
            self._key = json.loads(service_account_json)
        except json.JSONDecodeError as error:
            raise OrganicReportError("GSC service account JSON is invalid") from error
        self._token_url = str(self._key.get("token_uri", "https://oauth2.googleapis.com/token"))
        self._timeout = timeout
        self._access_token: str | None = None

    def _sign_jwt(self) -> str:
        now = int(dt.datetime.now(dt.timezone.utc).timestamp())
        header = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
        claims = b64url(
            json.dumps(
                {
                    "iss": self._key["client_email"],
                    "scope": self._scope,
                    "aud": self._token_url,
                    "iat": now,
                    "exp": now + 3600,
                }
            ).encode()
        )
        signing_input = f"{header}.{claims}".encode()
        private_key = self._key.get("private_key")
        if not isinstance(private_key, str):
            raise OrganicReportError("GSC service account key is missing private_key")
        with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as pem:
            os.chmod(pem.name, 0o600)
            pem.write(private_key)
            pem_path = pem.name
        try:
            signature = subprocess.run(
                ["openssl", "dgst", "-sha256", "-sign", pem_path],
                input=signing_input,
                capture_output=True,
                check=True,
            ).stdout
        finally:
            os.unlink(pem_path)
        jwt = f"{header}.{claims}.{b64url(signature)}"
        body = urllib.parse.urlencode(
            {
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": jwt,
            }
        ).encode()
        request = urllib.request.Request(
            self._token_url,
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30, context=ssl_context()) as response:
                token_data = json.load(response)
        except urllib.error.HTTPError as error:
            raise OrganicReportError(
                f"GSC token exchange failed with HTTP {error.code}"
            ) from error
        token = token_data.get("access_token")
        if not isinstance(token, str):
            raise OrganicReportError("GSC token response missing access_token")
        return token

    def access_token(self) -> str:
        if self._access_token is None:
            self._access_token = self._sign_jwt()
        return self._access_token

    def search_analytics(
        self,
        site: str,
        start: str,
        end: str,
        *,
        dimensions: list[str] | None = None,
        row_limit: int = 1000,
        filters: list[dict[str, str]] | None = None,
        scope: str | None = None,
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "startDate": start,
            "endDate": end,
            "rowLimit": row_limit,
        }
        if scope:
            # "generativeAi": only AI Overviews and AI Mode (clicks and impressions by page, no queries or position).
            payload["scope"] = scope
        if dimensions:
            payload["dimensions"] = dimensions
        if filters:
            payload["dimensionFilterGroups"] = [{"groupType": "and", "filters": filters}]
        encoded_site = urllib.parse.quote(site, safe="")
        return self._post_json(
            f"{GSC_ANALYTICS_BASE}/sites/{encoded_site}/searchAnalytics/query",
            payload,
        ).get("rows", [])

    def request_indexing(self, url: str) -> dict[str, Any]:
        """Ask Google to recrawl one URL (Indexing API, needs an Owner service account)."""
        return self._post_json(INDEXING_PUBLISH_URL, {"url": url, "type": "URL_UPDATED"})

    def inspect_url(self, inspection_url: str, site_url: str) -> dict[str, Any]:
        return self._post_json(
            GSC_INSPECTION_URL,
            {"inspectionUrl": inspection_url, "siteUrl": site_url},
            timeout=60.0,
        )

    def _post_json(self, url: str, payload: dict[str, Any], *, timeout: float | None = None) -> dict[str, Any]:
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {self.access_token()}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        # Google answers an occasional 429 or 5xx on Search Console: retry a few times before failing the report.
        for attempt in range(3):
            try:
                with urllib.request.urlopen(
                    request, timeout=timeout or self._timeout, context=ssl_context()
                ) as response:
                    data = json.load(response)
                break
            except urllib.error.HTTPError as error:
                if error.code in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise OrganicReportError(
                    f"GSC request failed with HTTP {error.code}{_google_error_detail(error)}"
                ) from error
            except (urllib.error.URLError, TimeoutError) as error:
                raise OrganicReportError("GSC request failed") from error
        if not isinstance(data, dict):
            raise OrganicReportError("GSC returned a non-object response")
        return data


ADDITIVE_PLAUSIBLE_METRICS = {"visitors", "visits", "pageviews", "events"}


def split_date_range(date_range: Any, exclude: set[str]) -> list[tuple[str, str]] | None:
    """[first, last] minus the excluded days as consecutive (first, last) segments; None when nothing is excluded or the range is not a date pair."""
    if not exclude or not isinstance(date_range, (list, tuple)) or len(date_range) != 2:
        return None
    try:
        first, last = dt.date.fromisoformat(str(date_range[0])[:10]), dt.date.fromisoformat(str(date_range[1])[:10])
    except ValueError:
        return None
    skipped = {day for day in exclude if first.isoformat() <= day <= last.isoformat()}
    if not skipped:
        return None
    segments: list[tuple[str, str]] = []
    start: dt.date | None = None
    day = first
    while day <= last:
        if day.isoformat() in skipped:
            if start is not None:
                segments.append((start.isoformat(), (day - dt.timedelta(days=1)).isoformat()))
                start = None
        elif start is None:
            start = day
        day += dt.timedelta(days=1)
    if start is not None:
        segments.append((start.isoformat(), last.isoformat()))
    return segments


def detect_bot_days(rows: list[tuple[str, float, float]], cfg: dict[str, Any]) -> list[str]:
    """Days a bot (headless browser farm) inflated: visitors far above the nearby median while the visit duration collapses.

    `rows` are (date, visitors, mean visit duration in seconds). A real traffic spike (a post that goes viral, a newsletter)
    keeps its visit duration; a bot spike lands on a page for about a second. Bounce rate is not used: it shifts when
    tracking events change between interactive and non-interactive.
    """
    if not cfg.get("enabled", True) or not rows:
        return []
    ratio = float(cfg.get("min_ratio", 2.5))
    extra = float(cfg.get("min_extra_visitors", 500))
    duration_ratio = float(cfg.get("max_duration_ratio", 0.5))
    margin = dt.timedelta(days=int(cfg.get("baseline_days", 14)))
    parsed = [(dt.date.fromisoformat(day), float(visitors), float(duration)) for day, visitors, duration in rows]
    flagged: list[str] = []
    for day, visitors, duration in parsed:
        nearby = [(v, d) for other, v, d in parsed if other != day and abs(other - day) <= margin]
        if len(nearby) < 5:
            continue
        median_visitors = _median([v for v, _d in nearby])
        median_duration = _median([d for _v, d in nearby])
        if visitors >= ratio * median_visitors and visitors - median_visitors >= extra and duration <= duration_ratio * median_duration:
            flagged.append(day.isoformat())
    return flagged


def fetch_bot_days(client: Any, site_id: str, windows: dict[str, list[str]], cfg: dict[str, Any]) -> list[str]:
    """Bot days inside the report windows (one daily query that also reads the baseline days before them)."""
    first = dt.date.fromisoformat(windows["previous"][0]) - dt.timedelta(days=int(cfg.get("baseline_days", 14)))
    payload = client.query(
        {
            "site_id": site_id,
            "metrics": ["visitors", "visit_duration"],
            "dimensions": ["time:day"],
            "date_range": [first.isoformat(), windows["current"][1]],
        }
    )
    rows = [
        (str(item["dimensions"][0])[:10], float(item["metrics"][0] or 0), float(item["metrics"][1] or 0))
        for item in payload.get("results") or []
        if item.get("dimensions") and len(item.get("metrics") or []) >= 2
    ]
    start, end = windows["previous"][0], windows["current"][1]
    return [day for day in detect_bot_days(rows, cfg) if start <= day <= end]


def detect_bot_clusters(rows: list[tuple[str, str, float, float]], cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Sources with more than `min_visitors_per_day` visitors on a day at a visit duration under `max_visit_duration` seconds.

    `rows` are (date, source, visitors, mean visit duration). One entry per source, the biggest first.
    """
    min_visitors = float(cfg.get("min_visitors_per_day", 100))
    max_duration = float(cfg.get("max_visit_duration", 5))
    found: dict[str, list[tuple[str, int, float]]] = {}
    for day, source, visitors, duration in rows:
        if visitors > min_visitors and duration < max_duration:
            # A source name comes from the visitor's URL (utm_source): keep it on one short line.
            name = " ".join(source.split()).replace("|", "/").replace("`", "")[:60]
            found.setdefault(name, []).append((day, int(visitors), duration))
    clusters = [
        {
            "source": name,
            "days": sorted(day for day, _visitors, _duration in hits),
            "peak_visitors": max(visitors for _day, visitors, _duration in hits),
            "max_visit_duration": max(duration for _day, _visitors, duration in hits),
        }
        for name, hits in found.items()
    ]
    return sorted(clusters, key=lambda item: (-item["peak_visitors"], item["source"]))


def fetch_bot_clusters(
    client: Any, site_id: str, windows: dict[str, list[str]], cfg: dict[str, Any], excluded: list[str]
) -> list[dict[str, Any]]:
    """Bot clusters in both report windows. Excluded bot days are skipped: they are not in the numbers anymore."""
    payload = client.query(
        {
            "site_id": site_id,
            "metrics": ["visitors", "visit_duration"],
            "dimensions": ["time:day", "visit:source"],
            "date_range": [windows["previous"][0], windows["current"][1]],
            # Biggest rows first, so the row limit can never cut off a cluster.
            "order_by": [["visitors", "desc"]],
        }
    )
    rows = [
        (str(item["dimensions"][0])[:10], str(item["dimensions"][1]), float(item["metrics"][0] or 0), float(item["metrics"][1] or 0))
        for item in payload.get("results") or []
        if len(item.get("dimensions") or []) >= 2 and len(item.get("metrics") or []) >= 2
    ]
    return detect_bot_clusters([row for row in rows if row[0] not in excluded], cfg)


def bot_cluster_text(cluster: dict[str, Any]) -> str:
    days = cluster["days"]
    span = days[0] if len(days) == 1 else f"{days[0]} to {days[-1]}"
    return (
        f"{cluster['source']}: {len(days)} day(s) ({span}), up to {cluster['peak_visitors']} visitors a day, "
        f"visit duration at most {cluster['max_visit_duration']:.0f} s"
    )


class PlausibleClient:
    def __init__(self, api_key: str, *, timeout: float = 30.0) -> None:
        if not api_key.strip():
            raise OrganicReportError("PLAUSIBLE_API_KEY is not set")
        self._api_key = api_key
        self._timeout = timeout
        # Days a bot spike inflated (see detect_bot_days): date-range queries skip them.
        self.exclude_days: set[str] = set()

    def query(self, body: dict[str, Any]) -> dict[str, Any]:
        segments = split_date_range(body.get("date_range"), self.exclude_days)
        if segments is None or not set(body.get("metrics") or []) <= ADDITIVE_PLAUSIBLE_METRICS:
            return self._request(body)
        if not segments:
            return {"results": [], "meta": {}}
        merged: dict[tuple[Any, ...], list[float]] = {}
        order: list[tuple[Any, ...]] = []
        for first, last in segments:
            for row in self._request({**body, "date_range": [first, last]}).get("results") or []:
                key = tuple(row.get("dimensions") or [])
                metrics = list(row.get("metrics") or [])
                if key not in merged:
                    merged[key] = [0.0] * len(metrics)
                    order.append(key)
                for index, value in enumerate(metrics):
                    merged[key][index] += float(value or 0)
        results = [{"dimensions": list(key), "metrics": [int(v) if float(v).is_integer() else v for v in merged[key]]} for key in order]
        if results and not any(str(dimension).startswith("time:") for dimension in body.get("dimensions") or []):
            results.sort(key=lambda row: row["metrics"][0] if row["metrics"] else 0, reverse=True)
        return {"results": results, "meta": {"bot_days_excluded": sorted(self.exclude_days)}}

    def _request(self, body: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            PLAUSIBLE_QUERY_URL,
            data=json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(
                request, timeout=self._timeout, context=ssl_context()
            ) as response:
                data = json.load(response)
        except urllib.error.HTTPError as error:
            raise OrganicReportError(
                f"Plausible request failed with HTTP {error.code}"
            ) from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise OrganicReportError("Plausible request failed") from error
        if not isinstance(data, dict):
            raise OrganicReportError("Plausible returned a non-object response")
        return data


def http_get_status(url: str, *, timeout: float = 20.0) -> int:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=ssl_context()) as response:
            return int(response.status)
    except urllib.error.HTTPError as error:
        return int(error.code)
    except (urllib.error.URLError, TimeoutError):
        return 0


def http_get_text(url: str, *, timeout: float = 20.0) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    with urllib.request.urlopen(request, timeout=timeout, context=ssl_context()) as response:
        return response.read().decode("utf-8")


def _metric(value: Any, cast: Any) -> Any:
    """Plausible returns null for metrics it cannot compute (for example a goal without events)."""
    return cast(value) if value is not None else cast(0)


def plausible_rows_to_metrics(
    results: list[dict[str, Any]],
    *,
    dimension_name: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for result in results:
        dimensions = result.get("dimensions") or []
        metrics = result.get("metrics") or []
        if not dimensions:
            continue
        row: dict[str, Any] = {dimension_name: dimensions[0]}
        if len(metrics) >= 1:
            row["visitors"] = _metric(metrics[0], int)
        if len(metrics) >= 2:
            second = metrics[1]
            if dimension_name == "goal":
                row["events"] = _metric(second, int)
            else:
                row["pageviews"] = _metric(second, int)
        if len(metrics) >= 3:
            row["conversion_rate" if dimension_name == "goal" else "bounce_rate"] = _metric(
                metrics[2], float
            )
        rows.append(row)
    rows.sort(key=lambda item: int(item.get("visitors", 0)), reverse=True)
    return rows


def goal_matches(name: str, terms: tuple[str, ...]) -> bool:
    folded = name.casefold()
    return any(term.casefold() in folded for term in terms)


CHANNEL_ORGANIC_SEARCH = "Organic Search"
CHANNEL_AI_ASSISTANTS = "AI Assistants"


def _first_metric(payload: dict[str, Any]) -> int:
    results = payload.get("results") or []
    metrics = (results[0].get("metrics") or []) if results else []
    return int(metrics[0]) if metrics and metrics[0] is not None else 0


def _channel_sources(
    client: PlausibleClient, site_id: str, filters: list[Any], current: list[str], previous: list[str]
) -> list[dict[str, Any]]:
    """Visitors per source (ChatGPT, Perplexity, Claude, ...) inside one channel, both windows."""
    per_window: dict[str, dict[str, int]] = {}
    for label, window in (("current", current), ("previous", previous)):
        payload = client.query(
            {
                "site_id": site_id,
                "metrics": ["visitors"],
                "date_range": window,
                "dimensions": ["visit:source"],
                "filters": filters,
            }
        )
        rows = plausible_rows_to_metrics(payload.get("results", []), dimension_name="source")
        per_window[label] = {str(row.get("source", "")): int(row.get("visitors", 0)) for row in rows}
    names = set(per_window["current"]) | set(per_window["previous"])
    sources = [
        {"source": name, "visitors": per_window["current"].get(name, 0), "visitors_previous": per_window["previous"].get(name, 0)}
        for name in names
    ]
    sources.sort(key=lambda row: (-row["visitors"], -row["visitors_previous"], row["source"]))
    return sources


def build_channel_section(
    client: PlausibleClient,
    *,
    site_id: str,
    current: list[str],
    previous: list[str],
    conversion_terms: tuple[str, ...] = (),
    conversion_filter: list[Any] | None = None,
    conversion_names: list[str] | None = None,
) -> dict[str, Any]:
    """Visitors and conversion visitors per traffic channel that SEO and GEO work can move.

    Total site visitors also react to campaigns, newsletters and social posts, so the weekly
    summary only counts Plausible's "Organic Search" and "AI Assistants" channels. A channel whose
    queries fail is left out instead of failing the report.

    Conversions: `conversion_filter` (a `conversion.kpis` primary KPI) counts unique visitors with
    one query; otherwise the goal breakdown is summed over `conversion_names` (legacy names
    resolved site-wide) or, when those are not given, over the names `conversion_terms` resolve to.
    """
    counts_conversion = conversion_filter is not None or bool(conversion_terms) or conversion_names is not None
    channels: dict[str, Any] = {}
    for key, channel in (("organic_search", CHANNEL_ORGANIC_SEARCH), ("ai_assistants", CHANNEL_AI_ASSISTANTS)):
        filters = [["is", "visit:channel", [channel]]]
        try:
            entry: dict[str, Any] = {"channel": channel, "visitors": {}, "conversion_visitors": {}}
            for label, window in (("current", current), ("previous", previous)):
                total = client.query(
                    {"site_id": site_id, "metrics": ["visitors"], "date_range": window, "filters": filters}
                )
                entry["visitors"][label] = _first_metric(total)
                if conversion_filter is not None:
                    entry["conversion_visitors"][label] = organic_conversion.kpi_visitors(
                        client, site_id, window, conversion_filter, filters
                    )
                elif counts_conversion:
                    goals = client.query(
                        {
                            "site_id": site_id,
                            "metrics": ["visitors"],
                            "date_range": window,
                            "dimensions": ["event:goal"],
                            "filters": filters,
                        }
                    )
                    rows = plausible_rows_to_metrics(goals.get("results", []), dimension_name="goal")
                    names = conversion_names if conversion_names is not None else legacy_goal_names(rows, conversion_terms)
                    entry["conversion_visitors"][label] = sum(
                        int(row.get("visitors", 0)) for row in rows if str(row.get("goal", "")) in names
                    )
            if not counts_conversion:
                entry.pop("conversion_visitors")
            if key == "ai_assistants":
                entry["sources"] = _channel_sources(client, site_id, filters, current, previous)
            channels[key] = entry
        except Exception:  # noqa: BLE001 - isolated: a missing channel must not break the Plausible section
            continue
    return channels


def build_os_section(
    client: PlausibleClient,
    *,
    site_id: str,
    os_name: str,
    current: list[str],
    previous: list[str],
    goal_filter: list[Any] | None,
) -> dict[str, Any]:
    """Visitors and primary KPI visitors of one operating system. A failed query leaves the numbers empty."""
    os_filter = ["is", "visit:os", [os_name]]
    entry: dict[str, Any] = {"os": os_name, "visitors": {}, "conversion_visitors": {}}
    try:
        for label, window in (("current", current), ("previous", previous)):
            entry["visitors"][label] = _first_metric(
                client.query({"site_id": site_id, "metrics": ["visitors"], "date_range": window, "filters": [os_filter]})
            )
            if goal_filter is not None:  # no matching goal: unknown, not zero
                entry["conversion_visitors"][label] = organic_conversion.kpi_visitors(
                    client, site_id, window, goal_filter, [os_filter]
                )
    except Exception:  # noqa: BLE001 - isolated: the all-traffic report must still be written
        return {"os": os_name, "visitors": {}, "conversion_visitors": {}}
    return entry


def build_plausible_section(
    client: PlausibleClient,
    *,
    site_id: str,
    current: list[str],
    previous: list[str],
    conversion_terms: tuple[str, ...] = (),
    conversion: dict[str, Any] | None = None,
) -> dict[str, Any]:
    totals_current = client.query(
        {
            "site_id": site_id,
            "metrics": ["visitors"],
            "date_range": current,
        }
    )
    totals_previous = client.query(
        {
            "site_id": site_id,
            "metrics": ["visitors"],
            "date_range": previous,
        }
    )
    sources = client.query(
        {
            "site_id": site_id,
            "metrics": ["visitors", "pageviews", "bounce_rate"],
            "date_range": current,
            "dimensions": ["visit:source"],
        }
    )
    goals = client.query(
        {
            "site_id": site_id,
            "metrics": ["visitors", "events", "conversion_rate"],
            "date_range": current,
            "dimensions": ["event:goal"],
        }
    )
    sources_previous = client.query(
        {
            "site_id": site_id,
            "metrics": ["visitors", "pageviews", "bounce_rate"],
            "date_range": previous,
            "dimensions": ["visit:source"],
        }
    )
    goals_previous = client.query(
        {
            "site_id": site_id,
            "metrics": ["visitors", "events", "conversion_rate"],
            "date_range": previous,
            "dimensions": ["event:goal"],
        }
    )
    pages = client.query(
        {
            "site_id": site_id,
            "metrics": ["visitors", "pageviews", "bounce_rate"],
            "date_range": current,
            "dimensions": ["event:page"],
        }
    )

    def total_visitors(payload: dict[str, Any]) -> int:
        results = payload.get("results") or []
        if not results:
            return 0
        metrics = results[0].get("metrics") or []
        return int(metrics[0]) if metrics else 0

    source_rows = plausible_rows_to_metrics(sources.get("results", []), dimension_name="source")
    ai_sources = [row for row in source_rows if is_ai_source(str(row.get("source", "")))]
    previous_source_rows = plausible_rows_to_metrics(
        sources_previous.get("results", []), dimension_name="source"
    )
    previous_goal_rows = plausible_rows_to_metrics(
        goals_previous.get("results", []), dimension_name="goal"
    )
    ai_visitors_previous = sum(
        int(row.get("visitors", 0))
        for row in previous_source_rows
        if is_ai_source(str(row.get("source", "")))
    )
    current_goal_rows = plausible_rows_to_metrics(goals.get("results", []), dimension_name="goal")
    legacy_names = legacy_goal_names(current_goal_rows + previous_goal_rows, conversion_terms)
    conversion_visitors_previous = sum(
        int(row.get("visitors", 0)) for row in previous_goal_rows if str(row.get("goal", "")) in legacy_names
    )
    kpis = (
        organic_config.conversion_kpis({**conversion, "goal_terms": list(conversion_terms)})
        if conversion is not None
        else []
    )
    section = {
        "status": "ok",
        "visitors": {
            "current": total_visitors(totals_current),
            "previous": total_visitors(totals_previous),
        },
        "sources": source_rows,
        "ai_sources": ai_sources,
        "ai_visitors_previous": ai_visitors_previous,
        "conversion_visitors_previous": conversion_visitors_previous,
        "goals": current_goal_rows,
        "pages": plausible_rows_to_metrics(pages.get("results", []), dimension_name="page"),
    }
    primary = next((kpi for kpi in kpis if kpi["primary"]), None)
    channel_filter: list[Any] | None = None
    channel_names: list[str] | None = legacy_names if conversion_terms else None
    if primary is not None and primary["match"] == "exact":
        names = organic_conversion.resolve_goal_names(
            primary["goal_terms"], [str(row.get("goal", "")) for row in current_goal_rows + previous_goal_rows], legacy=False
        )[0]
        channel_filter = organic_conversion.kpi_filter(names, primary["page_paths"])
        channel_names = None if channel_filter is not None else []
    section["channels"] = build_channel_section(
        client, site_id=site_id, current=current, previous=previous,
        conversion_filter=channel_filter, conversion_names=channel_names,
    )
    os_name = str((conversion or {}).get("os") or "").strip()
    if os_name and primary is not None:
        goal_filter = channel_filter
        if primary["match"] == "legacy":
            goal_filter = organic_conversion.kpi_filter(legacy_names, [])
        section["os"] = build_os_section(
            client, site_id=site_id, os_name=os_name, current=current, previous=previous, goal_filter=goal_filter
        )
    if kpis:
        try:
            section["conversion"] = build_conversion_section(
                client,
                site_id=site_id,
                current=current,
                previous=previous,
                goals=section["goals"],
                goals_previous=previous_goal_rows,
                visitors_current=section["visitors"]["current"],
                visitors_previous=section["visitors"]["previous"],
                primary_terms=conversion_terms,
                secondary=conversion.get("secondary", []),
                breakdown_props=conversion.get("breakdown_props", []),
                primary_label=str(conversion.get("label") or DEFAULT_CONVERSION_LABEL),
                min_page_visitors=int(conversion.get("lane", {}).get("min_page_visitors", 100)),
                kpis=kpis,
            )
            # Headline readers (email, dashboard) take the primary KPI's previous count from here.
            section["conversion_visitors_previous"] = section["conversion"]["primary"]["goal_visitors_previous"]
        except Exception:  # noqa: BLE001 - isolated: a failing lane must not break the Plausible section
            pass
    return section


def required_sample_per_arm(
    baseline_rate: float,
    relative_lift: float = 0.15,
    alpha: float = 0.05,
    power: float = 0.8,
) -> int | None:
    """Visitors needed per arm to detect a relative lift (two-sided two-proportion normal approximation)."""
    p1 = baseline_rate
    p2 = baseline_rate * (1 + relative_lift)
    if not 0 < p1 < 1 or not 0 < p2 < 1:
        return None
    normal = statistics.NormalDist()
    z_alpha = normal.inv_cdf(1 - alpha / 2)
    z_power = normal.inv_cdf(power)
    p_bar = (p1 + p2) / 2
    spread = z_alpha * math.sqrt(2 * p_bar * (1 - p_bar)) + z_power * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return math.ceil(spread**2 / (p2 - p1) ** 2)


def two_proportion_z(successes_a: int, total_a: int, successes_b: int, total_b: int) -> float | None:
    """z of (b - a): negative when the rate in b is lower than in a."""
    if total_a <= 0 or total_b <= 0:
        return None
    pooled = (successes_a + successes_b) / (total_a + total_b)
    error = math.sqrt(pooled * (1 - pooled) * (1 / total_a + 1 / total_b))
    if error == 0:
        return None
    return (successes_b / total_b - successes_a / total_a) / error


def _rate(goal_visitors: int | None, visitors: int | None) -> float | None:
    return round(goal_visitors / visitors, 4) if goal_visitors is not None and visitors else None


def legacy_goal_names(rows: list[dict[str, Any]], terms: tuple[str, ...]) -> list[str]:
    """Goal names the legacy `goal_terms` form counts: exact names win, a substring only when it names one goal."""
    available = sorted({str(row.get("goal", "")) for row in rows if row.get("goal")})
    return organic_conversion.resolve_goal_names(list(terms), available, legacy=True)[0]


def _feasibility(rate: float | None, visitors_current: int) -> dict[str, Any]:
    sample = required_sample_per_arm(rate) if rate else None
    weekly = visitors_current / (WINDOW_DAYS / 7) if visitors_current else 0
    return {
        "relative_lift": 0.15,
        "required_sample_per_arm": sample,
        "weekly_visitors": round(weekly) if weekly else None,
        "weeks_for_one_test": round(2 * sample / weekly, 1) if sample and weekly else None,
    }


def build_conversion_section(
    client: PlausibleClient,
    *,
    site_id: str,
    current: list[str],
    previous: list[str],
    goals: list[dict[str, Any]],
    goals_previous: list[dict[str, Any]],
    visitors_current: int,
    visitors_previous: int,
    primary_terms: tuple[str, ...],
    secondary: list[dict[str, Any]],
    breakdown_props: list[str],
    primary_label: str,
    min_page_visitors: int,
    kpis: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Visit-to-goal rates per KPI (site and top pages), legacy secondary goals and breakdowns.

    `kpis` comes from `organic_config.conversion_kpis`; without it `primary_terms` is the legacy
    primary KPI. `primary`, `pages`, `goal_names` and `test_feasibility` describe the primary KPI so
    existing readers keep working. A failing sub-query degrades to an empty list or a None count.
    """
    warnings: list[str] = []
    all_goal_rows = goals + goals_previous
    available = sorted({str(row.get("goal", "")) for row in all_goal_rows if row.get("goal")})
    if not kpis:
        kpis = [
            {"id": organic_config.LEGACY_KPI_ID, "label": primary_label, "goal_terms": list(primary_terms),
             "page_paths": [], "primary": True, "match": "legacy"}
        ]

    def query(body: dict[str, Any]) -> list[dict[str, Any]]:
        try:
            return list(client.query({"site_id": site_id, **body}).get("results") or [])
        except Exception as error:  # noqa: BLE001 - the conversion lane must never break the report
            warnings.append(f"Plausible query failed ({', '.join(body.get('dimensions') or ['total'])}): {safe_reason(str(error))[:80]}")
            return []

    def summed(rows: list[dict[str, Any]], names: list[str]) -> int:
        return sum(int(row.get("visitors", 0)) for row in rows if str(row.get("goal", "")) in names)

    def site_row(label: str, terms: tuple[str, ...]) -> dict[str, Any]:
        names = legacy_goal_names(all_goal_rows, terms)
        now, before = summed(goals, names), summed(goals_previous, names)
        return {
            "label": label,
            "goal_visitors": now,
            "goal_visitors_previous": before,
            "visitors": visitors_current,
            "visitors_previous": visitors_previous,
            "rate": _rate(now, visitors_current),
            "rate_previous": _rate(before, visitors_previous),
        }

    cache: dict[tuple[str, str, str], dict[str, int]] = {}

    def by_dimension(window: list[str], dimension: str, filters: list[Any] | None) -> dict[str, int]:
        key = (window[0], dimension, json.dumps(filters))
        if key not in cache:
            body: dict[str, Any] = {"metrics": ["visitors"], "date_range": window, "dimensions": [dimension]}
            if filters:
                body["filters"] = filters
            cache[key] = {
                str(row["dimensions"][0]): int(row["metrics"][0] or 0)
                for row in query(body)
                if row.get("dimensions") and row.get("metrics")
            }
        return cache[key]

    def measure(kpi: dict[str, Any]) -> dict[str, Any]:
        legacy = kpi.get("match") == "legacy"
        names, missing = organic_conversion.resolve_goal_names(list(kpi["goal_terms"]), available, legacy=legacy)
        flt = organic_conversion.kpi_filter(names, list(kpi["page_paths"]))
        if missing and not legacy:
            warnings.append(f"KPI {kpi['id']}: no Plausible goal named {', '.join(repr(t) for t in missing)} in either window")
        now: int | None
        before: int | None
        if legacy:
            # One row per goal: the goal breakdown already holds the counts (sum over the matched names).
            now, before = summed(goals, names), summed(goals_previous, names)
        elif flt is None:
            now, before = 0, 0
        else:
            try:
                now = organic_conversion.kpi_visitors(client, site_id, current, flt)
                before = organic_conversion.kpi_visitors(client, site_id, previous, flt)
            except Exception as error:  # noqa: BLE001
                warnings.append(f"KPI {kpi['id']}: Plausible total failed: {safe_reason(str(error))[:80]}")
                now, before = None, None
        rate = _rate(now, visitors_current)
        # Page-visit goals happen on the goal page itself, so they are attributed to the entry page.
        dimension = "visit:entry_page" if kpi["page_paths"] else "event:page"
        pages: list[dict[str, Any]] = []
        if flt is not None:
            page_visitors = by_dimension(current, dimension, None)
            top = sorted(
                ((path, count) for path, count in page_visitors.items() if count >= min_page_visitors),
                key=lambda item: item[1],
                reverse=True,
            )[:25]
            if top:
                page_goals = by_dimension(current, dimension, [flt])
                previous_visitors = by_dimension(previous, dimension, None)
                previous_goals = by_dimension(previous, dimension, [flt])
                for path, count in top:
                    goal_now = page_goals.get(path, 0)
                    goal_before = previous_goals.get(path, 0)
                    pages.append(
                        {
                            "page": path,
                            "visitors": count,
                            "goal_visitors": goal_now,
                            "rate": _rate(goal_now, count),
                            "visitors_previous": previous_visitors.get(path, 0),
                            "goal_visitors_previous": goal_before,
                            "rate_previous": _rate(goal_before, previous_visitors.get(path, 0)),
                        }
                    )
        return {
            "id": kpi["id"],
            "label": kpi["label"],
            "primary": bool(kpi["primary"]),
            "match": kpi.get("match", "exact"),
            "goal_terms": list(kpi["goal_terms"]),
            "page_paths": list(kpi["page_paths"]),
            "goal_names": names,
            "missing_goal_terms": missing,
            "goal_visitors": now,
            "goal_visitors_previous": before,
            "visitors": visitors_current,
            "visitors_previous": visitors_previous,
            "rate": rate,
            "rate_previous": _rate(before, visitors_previous),
            "page_dimension": dimension,
            "pages": pages,
            "test_feasibility": _feasibility(rate, visitors_current),
            "_filter": flt,
        }

    blocks = [measure(kpi) for kpi in kpis]
    main = next(block for block in blocks if block["primary"])
    primary = {"id": main["id"], **{key: main[key] for key in (
        "label", "goal_visitors", "goal_visitors_previous", "visitors", "visitors_previous", "rate", "rate_previous")}}
    secondary_rows = [
        site_row(str(item["label"]), tuple(str(term) for term in item["goal_terms"])) for item in secondary
    ]
    breakdowns: list[dict[str, Any]] = []
    primary_filter = main["_filter"]
    for block in blocks:
        del block["_filter"]
    if primary_filter is not None:
        goal_filter = [primary_filter]
        for prop in breakdown_props:
            rows = query(
                {
                    "metrics": ["visitors", "events"],
                    "date_range": current,
                    "dimensions": [f"event:props:{prop}"],
                    "filters": goal_filter,
                    "pagination": {"limit": 15},
                }
            )
            breakdowns.append(
                {
                    "prop": prop,
                    "rows": [
                        {
                            "value": str(row["dimensions"][0]),
                            "visitors": int((row.get("metrics") or [0, 0])[0] or 0),
                            "events": int((row.get("metrics") or [0, 0])[1] or 0),
                        }
                        for row in rows[:15]
                        if row.get("dimensions")
                    ],
                }
            )
    return {
        "primary": primary,
        "secondary": secondary_rows,
        "goal_names": main["goal_names"],
        "pages": main["pages"],
        "breakdowns": breakdowns,
        "test_feasibility": main["test_feasibility"],
        "kpis": blocks,
        "warnings": warnings,
    }


def build_generative_ai_section(client: GSCClient, *, site: str, windows: dict[str, list[str]]) -> dict[str, Any]:
    """Clicks and impressions from Google's generative AI features (AI Overviews and AI Mode).

    Search Console API, `scope: generativeAi` (data from 2026-05-18). These numbers are already part
    of the overall totals. A property without AI impressions returns no rows, which counts as zero.
    """
    current = windows["current"]
    previous = windows["previous"]

    def totals(window: list[str]) -> dict[str, int]:
        rows = client.search_analytics(site, window[0], window[1], row_limit=1, scope="generativeAi")
        return {
            "clicks": sum(int(row.get("clicks", 0)) for row in rows),
            "impressions": sum(int(row.get("impressions", 0)) for row in rows),
        }

    page_rows = client.search_analytics(
        site, current[0], current[1], dimensions=["page"], row_limit=25, scope="generativeAi"
    )
    previous_pages = {
        str((row.get("keys") or [""])[0]): int(row.get("impressions", 0))
        for row in client.search_analytics(
            site, previous[0], previous[1], dimensions=["page"], row_limit=25000, scope="generativeAi"
        )
    }
    pages = [
        {
            "page": str((row.get("keys") or [""])[0]),
            "impressions": int(row.get("impressions", 0)),
            "clicks": int(row.get("clicks", 0)),
            "prev_impressions": previous_pages.get(str((row.get("keys") or [""])[0]), 0),
        }
        for row in page_rows
    ]
    return {"current": totals(current), "previous": totals(previous), "pages": pages}


def build_gsc_section(
    client: GSCClient,
    *,
    site: str,
    windows: dict[str, list[str]],
    burst_cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    current = windows["current"]
    previous = windows["previous"]
    summary_current = client.search_analytics(site, current[0], current[1], row_limit=1)
    summary_previous = client.search_analytics(site, previous[0], previous[1], row_limit=1)
    weekly_rows = client.search_analytics(
        site,
        (dt.date.fromisoformat(current[1]) - dt.timedelta(days=55)).isoformat(),
        current[1],
        dimensions=["date"],
        row_limit=25000,
    )
    page_current = client.search_analytics(
        site, current[0], current[1], dimensions=["page"], row_limit=25000
    )
    page_previous = client.search_analytics(
        site, previous[0], previous[1], dimensions=["page"], row_limit=25000
    )
    query_rows = client.search_analytics(
        site,
        current[0],
        current[1],
        dimensions=["query", "page"],
        row_limit=25000,
    )
    pages = merge_page_rows(page_current, page_previous, 50)
    burst_status = "off"
    burst_pages: list[str] = []
    all_queries = merge_query_page_rows(query_rows, 25000)
    if burst_cfg is None:
        burst_cfg = DEFAULT_THRESHOLDS["burst"]
    if burst_cfg.get("enabled", True):
        try:
            desktop_pages = client.search_analytics(
                site, current[0], current[1], dimensions=["page"], row_limit=25000, filters=DESKTOP_FILTER
            )
            desktop_queries = client.search_analytics(
                site, current[0], current[1], dimensions=["query", "page"], row_limit=25000, filters=DESKTOP_FILTER
            )
            mark_burst_pages(pages, desktop_pages, burst_cfg)
            burst_pages = [str(page["page"]) for page in pages if page.get("burst_suspected")]
            if burst_pages:
                all_queries = filter_burst_queries(all_queries, desktop_queries, set(burst_pages))
            burst_status = "ok"
        except Exception as error:  # the device split is an extra: never fail the report for it
            burst_status = f"unavailable: {short_error_message(error)}"
    queries_top20_count = sum(
        1 for row in all_queries if float(row["position"]) <= 20
    )
    queries = all_queries[:150]
    try:
        device_rows = client.search_analytics(
            site, previous[0], current[1], dimensions=["date", "device"], row_limit=25000
        )
        devices = build_device_section(split_daily_device_rows(device_rows), windows, burst_cfg)
    except Exception as error:  # noqa: BLE001 - the device and burst-day split is an extra: never fail the report for it
        devices = {"status": f"unavailable: {short_error_message(error)}", "burst_days": []}
    try:
        generative_ai = build_generative_ai_section(client, site=site, windows=windows)
    except Exception:  # noqa: BLE001 - isolated: the AI scope is new and must not break the report
        generative_ai = None
    return {
        "status": "ok",
        "summary": {
            "current": gsc_summary_from_rows(summary_current),
            "previous": gsc_summary_from_rows(summary_previous),
        },
        "weekly": aggregate_gsc_weekly(weekly_rows),
        "pages": pages,
        "queries": queries,
        "queries_top20_count": queries_top20_count,
        "burst": {"status": burst_status, "pages": burst_pages},
        "devices": devices,
        "generative_ai": generative_ai,
    }


def select_inspection_urls(
    urls: list[str],
    inspection: dict[str, Any],
    today: dt.date,
) -> list[str]:
    """Pick the URLs to inspect: ungrouped URLs always, grouped URLs as a weekly rotating sample.

    URL Inspection costs about 8 seconds per URL, so a programmatic section with thousands of
    pages cannot be inspected in full. Sampling by ISO week walks through the whole group over
    time while keeping each run deterministic.
    """
    max_urls = int(inspection.get("max_urls", 60))
    groups = [
        (re.compile(str(group["pattern"])), int(group.get("sample", 0)))
        for group in inspection.get("groups", [])
    ]
    iso_week = today.isocalendar()[1]
    grouped: list[list[str]] = [[] for _ in groups]
    always: list[str] = []
    for url in sorted(urls):
        path = urllib.parse.urlparse(url).path or "/"
        for index, (pattern, _sample) in enumerate(groups):
            if pattern.search(path):
                grouped[index].append(url)
                break
        else:
            always.append(url)
    selected = list(always)
    for (_pattern, sample), members in zip(groups, grouped):
        if not members or sample <= 0:
            continue
        start = (iso_week * sample) % len(members)
        rotated = members[start:] + members[:start]
        selected.extend(rotated[:sample])
    return sorted(set(selected))[:max_urls]


def build_index_section(
    client: GSCClient,
    *,
    site: str,
    urls: list[str],
    published_map: dict[str, dt.datetime],
    lastmods: dict[str, dt.datetime],
    today: dt.date,
    sitemap_urls: int | None = None,
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for url in urls:
        try:
            payload = client.inspect_url(url, site)
            index_result = payload.get("inspectionResult", {}).get("indexStatusResult", {})
            verdict = index_result.get("verdict")
            coverage_state = index_result.get("coverageState")
            last_crawl_time = index_result.get("lastCrawlTime")
            google_canonical = index_result.get("googleCanonical")
            canonical_matches = (
                google_canonical is None or str(google_canonical).rstrip("/") == url.rstrip("/")
            )
            published_at = _published_at_for_url(url, published_map, lastmods)
            age_days = None
            if published_at is not None:
                age_days = (today - published_at.date()).days
            rows.append(
                {
                    "url": url,
                    "verdict": verdict,
                    "coverage_state": coverage_state,
                    "last_crawl_time": last_crawl_time,
                    "google_canonical": google_canonical,
                    "canonical_matches": canonical_matches,
                    "published_at": published_at.isoformat().replace("+00:00", "Z")
                    if published_at
                    else None,
                    "age_days": age_days,
                }
            )
        except OrganicReportError:
            rows.append({"url": url, "status": "error"})
    return {
        "status": "ok",
        "urls": rows,
        "sitemap_urls": sitemap_urls if sitemap_urls is not None else len(rows),
    }


def _row_is_indexed(row: dict[str, Any]) -> bool:
    verdict = str(row.get("verdict", ""))
    coverage = str(row.get("coverage_state", ""))
    return verdict == "PASS" or coverage.startswith("Submitted and indexed")


def build_indexing_section(
    client: GSCClient,
    *,
    index_section: dict[str, Any],
    previous_log: dict[str, Any],
    today: dt.date,
    settings: dict[str, Any],
) -> dict[str, Any]:
    """Request indexing for published URLs Google has not indexed yet, and keep a per-URL log.

    The log lives in the report itself (`log`), so the next run reads it from `latest.json`.
    A URL is requested again after `cooldown_days`, at most `max_attempts` times. After that it
    is listed under `gave_up` so the owner can look at the page instead of repeating the request.
    """
    after_days = int(settings.get("after_days", 1))
    cooldown_days = int(settings.get("cooldown_days", 7))
    max_attempts = int(settings.get("max_attempts", 3))
    max_per_run = int(settings.get("max_per_run", 10))
    today_text = today.isoformat()

    log: dict[str, Any] = {
        url: {"requests": list(entry.get("requests", []))}
        for url, entry in previous_log.items()
        if isinstance(entry, dict)
    }
    rows = [row for row in index_section.get("urls", []) if row.get("status") != "error" and row.get("url")]
    indexed_now = {str(row["url"]) for row in rows if _row_is_indexed(row)}
    indexed_since_request = sorted(url for url in log if url in indexed_now)
    for url in indexed_since_request:
        del log[url]

    section: dict[str, Any] = {
        "status": "ok",
        "requested": [],
        "failed": [],
        "waiting": [],
        "gave_up": [],
        "indexed_since_request": indexed_since_request,
    }
    sent = 0
    for row in rows:
        url = str(row["url"])
        age_days = row.get("age_days")
        # Pages without a publish date (glossary, feature pages) have no age: request them anyway,
        # the cooldown and max_attempts below keep it from repeating.
        if _row_is_indexed(row) or (age_days is not None and age_days < after_days):
            continue
        requests = log.setdefault(url, {"requests": []})["requests"]
        if len(requests) >= max_attempts:
            section["gave_up"].append({"url": url, "attempts": len(requests)})
            continue
        if requests:
            last = dt.date.fromisoformat(requests[-1])
            if (today - last).days < cooldown_days:
                section["waiting"].append({"url": url, "attempts": len(requests), "last_requested": requests[-1]})
                continue
        if sent >= max_per_run:
            section["waiting"].append({"url": url, "attempts": len(requests), "last_requested": requests[-1] if requests else None})
            continue
        try:
            client.request_indexing(url)
        except OrganicReportError as error:
            reason = safe_reason(str(error))
            if sent == 0 and not section["failed"] and "HTTP 40" in reason:
                # Setup problem (API disabled or service account not an Owner): stop and report it once.
                return {
                    "status": "unavailable",
                    "reason": reason,
                    "log": {u: e for u, e in log.items() if e["requests"]},
                }
            section["failed"].append({"url": url, "reason": reason})
            continue
        sent += 1
        requests.append(today_text)
        section["requested"].append({"url": url, "attempt": len(requests)})
    section["log"] = {u: e for u, e in log.items() if e["requests"]}
    return section


def summarize_indexing(indexing: dict[str, Any]) -> dict[str, Any]:
    """Compact form for the headline, which the notification email reads."""
    if indexing.get("status") != "ok":
        return {"status": indexing.get("status", "unavailable"), "reason": indexing.get("reason", "")}
    return {
        "status": "ok",
        "requested": [item["url"] for item in indexing.get("requested", [])],
        "failed": [item["url"] for item in indexing.get("failed", [])],
        "waiting": [item["url"] for item in indexing.get("waiting", [])],
        "gave_up": [item["url"] for item in indexing.get("gave_up", [])],
        "indexed_since_request": list(indexing.get("indexed_since_request", [])),
    }


def _published_at_for_url(
    url: str,
    published_map: dict[str, dt.datetime],
    lastmods: dict[str, dt.datetime],
) -> dt.datetime | None:
    path = urllib.parse.urlparse(url).path.rstrip("/")
    match = re.search(r"/blog/([^/]+)$", path)
    if match:
        slug = match.group(1)
        if slug in published_map:
            return published_map[slug]
    return lastmods.get(url)


def build_http_section(
    *,
    base_url: str,
    published_urls: list[str],
    status_fetcher: Callable[[str], int] = http_get_status,
    http_checks: tuple[str, ...] = ("/robots.txt", "/sitemap-index.xml"),
    markdown_twins: bool = False,
) -> dict[str, Any]:
    base = base_url.rstrip("/")
    checks: list[dict[str, Any]] = []
    for suffix in http_checks:
        url = f"{base}{suffix}"
        status_code = status_fetcher(url)
        checks.append({"url": url, "status_code": status_code, "ok": status_code == 200})
    for url in published_urls if markdown_twins else []:
        path = urllib.parse.urlparse(url).path.rstrip("/")
        match = re.search(r"/blog/([^/]+)$", path)
        if not match:
            continue
        md_url = f"{base}/blog/{match.group(1)}.md"
        status_code = status_fetcher(md_url)
        checks.append({"url": md_url, "status_code": status_code, "ok": status_code == 200})
    return {"status": "ok", "checks": checks}


def _window_numbers(days: dict[str, dict[str, list[float]]], start: str, end: str, burst: set[str]) -> dict[str, Any]:
    """Desktop (all days) and all-device (burst days left out) totals for one window of a daily device series."""
    in_window = [day for day in _window_days(start, end) if day in days]
    clean_days = [day for day in in_window if day not in burst]
    return {
        "window": [start, end],
        "days": len(in_window),
        "burst_days_excluded": [day for day in in_window if day in burst],
        "desktop": _device_totals([days[day]["desktop"] for day in in_window]),
        "clean": _device_totals([days[day][side] for day in clean_days for side in ("desktop", "other")]),
    }


def _ratio(after: float, before: float) -> float | None:
    return (after / before) if before else None


def build_seo_experiments(
    client: GSCClient,
    *,
    site: str,
    base_url: str,
    experiments_markdown: str,
    today: dt.date,
    merge_lookup: Callable[[dt.date], dt.date | None],
    burst_cfg: dict[str, Any],
    window_days: int = WINDOW_DAYS,
    min_days_after: int = 7,
) -> list[dict[str, Any]]:
    """Before and after Search Console numbers for pending SEO experiments, without the scraper burst days.

    Each row's page is read 28 days before and after the day its pull request merged. Two views are given for both windows:
    desktop only, and all devices with the site's burst days left out. The same windows for the whole site are the
    control: judge a page on its CTR change relative to the site's, never on blended impressions or position.
    """
    last_data_day = today - dt.timedelta(days=GSC_LAG_DAYS)
    pending: list[tuple[dict[str, Any], str, dt.date]] = []
    results: list[dict[str, Any]] = []
    for row in organic_conversion.parse_experiments(experiments_markdown):
        if not row.get("outcome", "").casefold().startswith("pending") or row.get("lane", "seo").casefold() == "conversion":
            continue
        entry: dict[str, Any] = {"date": row.get("date", ""), "page": row.get("page", ""), "change": row.get("change", "")}
        path = organic_conversion.experiment_page_path(row.get("page", ""))
        try:
            run_date = dt.date.fromisoformat(row.get("date", "")[:10])
        except ValueError:
            entry["status"] = "invalid_date"
            results.append(entry)
            continue
        if not path or path == "/":
            entry["status"] = "no_page"
            entry["note"] = "No single page in the Page column: no page-level comparison."
            results.append(entry)
            continue
        merged = merge_lookup(run_date)
        if merged is None:
            entry["status"] = "not_merged"
            entry["note"] = "Pull request not found on the default branch: nothing is compared."
            results.append(entry)
            continue
        entry["path"] = path
        entry["merged_on"] = merged.isoformat()
        days_after = (last_data_day - merged).days
        if days_after < min_days_after:
            entry["status"] = "too_early"
            results.append(entry)
            continue
        entry["status"] = "final" if days_after >= window_days else "early"
        entry["days_after"] = min(days_after, window_days)
        results.append(entry)
        pending.append((entry, path, merged))
    if not pending:
        return results

    earliest = min(merged for _entry, _path, merged in pending) - dt.timedelta(days=window_days)
    site_days = split_daily_device_rows(
        client.search_analytics(site, earliest.isoformat(), last_data_day.isoformat(), dimensions=["date", "device"], row_limit=25000)
    )
    burst = set(detect_burst_days(site_days, burst_cfg))
    base = base_url.rstrip("/")
    page_cache: dict[tuple[str, dt.date], dict[str, dict[str, list[float]]]] = {}
    for entry, path, merged in pending:
        before_start, before_end = merged - dt.timedelta(days=window_days), merged - dt.timedelta(days=1)
        after_start = merged + dt.timedelta(days=1)
        after_end = min(merged + dt.timedelta(days=window_days), last_data_day)
        if (path, merged) not in page_cache:
            page_cache[(path, merged)] = split_daily_device_rows(
                client.search_analytics(
                    site,
                    before_start.isoformat(),
                    after_end.isoformat(),
                    dimensions=["date", "device"],
                    row_limit=25000,
                    filters=[{"dimension": "page", "operator": "equals", "expression": f"{base}{path}"}],
                )
            )
        page_days = page_cache[(path, merged)]
        windows = {"before": (before_start.isoformat(), before_end.isoformat()), "after": (after_start.isoformat(), after_end.isoformat())}
        entry["page_numbers"] = {name: _window_numbers(page_days, *span, burst) for name, span in windows.items()}
        entry["site_numbers"] = {name: _window_numbers(site_days, *span, burst) for name, span in windows.items()}
        page_ctr = _ratio(
            entry["page_numbers"]["after"]["clean"]["ctr"], entry["page_numbers"]["before"]["clean"]["ctr"]
        )
        site_ctr = _ratio(
            entry["site_numbers"]["after"]["clean"]["ctr"], entry["site_numbers"]["before"]["clean"]["ctr"]
        )
        entry["clean_ctr_change_vs_site"] = round(page_ctr / site_ctr - 1, 4) if page_ctr and site_ctr else None
        entry["clean_impressions"] = [
            entry["page_numbers"]["before"]["clean"]["impressions"],
            entry["page_numbers"]["after"]["clean"]["impressions"],
        ]
    return results


def build_headline(
    report: dict[str, Any],
    conversion_terms: tuple[str, ...] = (),
    conversion_label: str = DEFAULT_CONVERSION_LABEL,
) -> dict[str, Any]:
    gsc = report.get("gsc") if isinstance(report.get("gsc"), dict) else {}
    plausible = report.get("plausible") if isinstance(report.get("plausible"), dict) else {}
    index = report.get("index") if isinstance(report.get("index"), dict) else {}
    summary = gsc.get("summary", {}) if gsc.get("status") == "ok" else {}
    current = summary.get("current", {})
    previous = summary.get("previous", {})
    visitors = plausible.get("visitors", {}) if plausible.get("status") == "ok" else {}
    generative = gsc.get("generative_ai") if gsc.get("status") == "ok" and isinstance(gsc.get("generative_ai"), dict) else None
    ai_visitors = 0
    if plausible.get("status") == "ok":
        ai_visitors = sum(int(item.get("visitors", 0)) for item in plausible.get("ai_sources", []))
    channels = plausible.get("channels") if plausible.get("status") == "ok" and isinstance(plausible.get("channels"), dict) else {}
    organic = channels.get("organic_search") or {}
    assistants = channels.get("ai_assistants") or {}

    def channel_value(entry: dict[str, Any], group: str, window: str) -> int | None:
        value = (entry.get(group) or {}).get(window)
        return int(value) if isinstance(value, (int, float)) else None

    if assistants.get("visitors"):
        # Plausible's own AI Assistants channel is more complete than matching source names.
        ai_visitors = channel_value(assistants, "visitors", "current") or 0
    primary_conversion = (plausible.get("conversion") or {}).get("primary") or {} if plausible.get("status") == "ok" else {}
    conversion_visitors: int | None = 0
    if primary_conversion:
        conversion_visitors = primary_conversion.get("goal_visitors")
    elif plausible.get("status") == "ok":
        goal_rows = plausible.get("goals", [])
        names = legacy_goal_names(goal_rows, conversion_terms)
        conversion_visitors = sum(int(goal.get("visitors", 0)) for goal in goal_rows if str(goal.get("goal", "")) in names)
    kpi_rows = [
        {key: block.get(key) for key in ("id", "label", "primary", "goal_visitors", "goal_visitors_previous", "rate", "rate_previous")}
        for block in ((plausible.get("conversion") or {}).get("kpis") or [] if plausible.get("status") == "ok" else [])
    ]
    devices = gsc.get("devices") if gsc.get("status") == "ok" and isinstance(gsc.get("devices"), dict) else {}
    device_current = devices.get("current") or {}
    device_previous = devices.get("previous") or {}

    def device_value(window: dict[str, Any], group: str, key: str) -> Any:
        return (window.get(group) or {}).get(key) if window else None

    indexed_urls = 0
    published_urls = 0
    if index.get("status") == "ok":
        for row in index.get("urls", []):
            if row.get("status") == "error":
                continue
            published_urls += 1
            verdict = str(row.get("verdict", ""))
            coverage = str(row.get("coverage_state", ""))
            if verdict == "PASS" or coverage.startswith("Submitted and indexed"):
                indexed_urls += 1
    headline = {
        "gsc_impressions": current.get("impressions"),
        "gsc_impressions_prev": previous.get("impressions"),
        "gsc_clicks": current.get("clicks"),
        "gsc_clicks_prev": previous.get("clicks"),
        "queries_top20": gsc.get("queries_top20_count") if gsc.get("status") == "ok" else None,
        "avg_position": current.get("position"),
        "avg_position_prev": previous.get("position"),
        "desktop_impressions": device_value(device_current, "desktop", "impressions"),
        "desktop_impressions_prev": device_value(device_previous, "desktop", "impressions"),
        "desktop_clicks": device_value(device_current, "desktop", "clicks"),
        "desktop_clicks_prev": device_value(device_previous, "desktop", "clicks"),
        "desktop_position": device_value(device_current, "desktop", "position"),
        "desktop_position_prev": device_value(device_previous, "desktop", "position"),
        "clean_impressions_per_day": device_value(device_current, "clean", "impressions_per_day"),
        "clean_impressions_per_day_prev": device_value(device_previous, "clean", "impressions_per_day"),
        "clean_clicks_per_day": device_value(device_current, "clean", "clicks_per_day"),
        "clean_clicks_per_day_prev": device_value(device_previous, "clean", "clicks_per_day"),
        "clean_position": device_value(device_current, "clean", "position"),
        "clean_position_prev": device_value(device_previous, "clean", "position"),
        "bot_days": len(report.get("bot_days") or []) if "bot_days" in report else None,
        "burst_days": len(device_current.get("burst_days") or []) if device_current else None,
        "burst_days_prev": len(device_previous.get("burst_days") or []) if device_previous else None,
        "plausible_visitors": visitors.get("current"),
        "plausible_visitors_prev": visitors.get("previous"),
        "ai_visitors": ai_visitors if plausible.get("status") == "ok" else None,
        "ai_visitors_prev": (
            channel_value(assistants, "visitors", "previous")
            if assistants.get("visitors")
            else plausible.get("ai_visitors_previous")
        )
        if plausible.get("status") == "ok"
        else None,
        "ai_impressions": generative.get("current", {}).get("impressions") if generative else None,
        "ai_impressions_prev": generative.get("previous", {}).get("impressions") if generative else None,
        "ai_clicks": generative.get("current", {}).get("clicks") if generative else None,
        "ai_clicks_prev": generative.get("previous", {}).get("clicks") if generative else None,
        "ai_assistant_sources": [
            {"source": row["source"], "visitors": row["visitors"], "visitors_previous": row["visitors_previous"]}
            for row in (assistants.get("sources") or [])[:4]
        ],
        "organic_visitors": channel_value(organic, "visitors", "current"),
        "organic_visitors_prev": channel_value(organic, "visitors", "previous"),
        "organic_conversion_visitors": channel_value(organic, "conversion_visitors", "current"),
        "organic_conversion_visitors_prev": channel_value(organic, "conversion_visitors", "previous"),
        "ai_conversion_visitors": channel_value(assistants, "conversion_visitors", "current"),
        "ai_conversion_visitors_prev": channel_value(assistants, "conversion_visitors", "previous"),
        "conversion_label": conversion_label,
        "conversion_visitors_prev": plausible.get("conversion_visitors_previous")
        if plausible.get("status") == "ok"
        else None,
        "conversion_visitors": conversion_visitors
        if plausible.get("status") == "ok"
        else None,
        "conversion_rate": primary_conversion.get("rate"),
        "conversion_rate_prev": primary_conversion.get("rate_previous"),
        "conversion_kpi_id": primary_conversion.get("id"),
        "conversion_kpis": kpi_rows,
        "indexed_urls": indexed_urls if index.get("status") == "ok" else None,
        "published_urls": published_urls if index.get("status") == "ok" else None,
        "sitemap_urls": index.get("sitemap_urls") if index.get("status") == "ok" else None,
    }
    os_section = plausible.get("os") if plausible.get("status") == "ok" else None
    if os_section:
        headline["os_filter"] = os_section["os"]
        for window, suffix in (("current", ""), ("previous", "_prev")):
            total = channel_value(os_section, "visitors", window)
            clickers = channel_value(os_section, "conversion_visitors", window)
            headline[f"os_visitors{suffix}"] = total
            headline[f"os_conversion_visitors{suffix}"] = clickers
            headline[f"os_conversion_rate{suffix}"] = _rate(clickers, total)
    return headline


def build_report(
    *,
    today: dt.date,
    thresholds: dict[str, Any],
    base_url: str,
    gsc_site: str,
    plausible_site: str,
    content_dir: Path,
    gsc_client_factory: Callable[[], GSCClient | None] | None = None,
    plausible_client_factory: Callable[[], PlausibleClient | None] | None = None,
    http_text_fetcher: Callable[[str], str] | None = None,
    http_status_fetcher: Callable[[str], int] | None = None,
    indexing_client_factory: Callable[[], GSCClient | None] | None = None,
    previous_indexing_log: dict[str, Any] | None = None,
    site_config: dict[str, Any] | None = None,
    experiments_markdown: str | None = None,
    merge_lookup: Callable[[dt.date], dt.date | None] | None = None,
    kpi_fetcher: Callable[[str, str], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    site = site_config or organic_config.DEFAULT_SITE
    conversion = site.get("conversion", {})
    conversion_terms = tuple(str(term) for term in conversion.get("goal_terms", []))
    primary_kpi = organic_config.primary_kpi(conversion)
    conversion_label = str((primary_kpi or {}).get("label") or conversion.get("label") or DEFAULT_CONVERSION_LABEL)
    sitemap_index = str(site.get("sitemap_index") or "/sitemap-index.xml")
    windows = compute_windows(today)
    generated_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "report_week": iso_week_label(today),
        "generated_at": generated_at.isoformat().replace("+00:00", "Z"),
        "windows": windows,
        "gsc": unavailable_section("not configured"),
        "index": unavailable_section("not configured"),
        "indexing": unavailable_section("not enabled"),
        "http": unavailable_section("not configured"),
        "plausible": unavailable_section("not configured"),
        "conversion": unavailable_section("not configured"),
        "drafts": unavailable_section("not configured"),
        "findings": [],
        "headline": {},
    }

    published_map = load_blog_published_map(content_dir)
    try:
        report["drafts"] = build_drafts_section(content_dir, generated_at, thresholds)
    except Exception as error:  # noqa: BLE001 - section isolation
        report["drafts"] = unavailable_section(short_error_message(error))
    published_urls: list[str] = []
    lastmods: dict[str, dt.datetime] = {}

    text_fetcher = http_text_fetcher or http_get_text
    status_fetcher = http_status_fetcher or http_get_status

    try:
        published_urls, lastmods = collect_published_urls(text_fetcher, base_url, sitemap_index)
        report["http"] = build_http_section(
            base_url=base_url,
            published_urls=published_urls,
            status_fetcher=status_fetcher,
            http_checks=tuple(site.get("http_checks", ())),
            markdown_twins=bool(site.get("markdown_twins", False)),
        )
    except Exception as error:  # noqa: BLE001 - section isolation
        report["http"] = unavailable_section(short_error_message(error))

    gsc_client: GSCClient | None = None
    if gsc_client_factory is not None:
        try:
            gsc_client = gsc_client_factory()
        except OrganicReportError as error:
            report["gsc"] = unavailable_section(str(error))
            report["index"] = unavailable_section(str(error))
    else:
        raw = os.environ.get("GSC_SERVICE_ACCOUNT_JSON", "")
        if raw.strip():
            try:
                gsc_client = GSCClient(raw)
            except OrganicReportError as error:
                report["gsc"] = unavailable_section(str(error))
                report["index"] = unavailable_section(str(error))

    if gsc_client is not None:
        try:
            report["gsc"] = build_gsc_section(
                gsc_client,
                site=gsc_site,
                windows=windows,
                burst_cfg=thresholds.get("burst"),
            )
        except OrganicReportError as error:
            report["gsc"] = unavailable_section(str(error))
        if report["gsc"].get("status") == "ok" and experiments_markdown is not None:
            try:
                report["gsc"]["experiments"] = build_seo_experiments(
                    gsc_client,
                    site=gsc_site,
                    base_url=base_url,
                    experiments_markdown=experiments_markdown,
                    today=today,
                    merge_lookup=merge_lookup or (lambda _day: None),
                    burst_cfg=thresholds.get("burst") or DEFAULT_THRESHOLDS["burst"],
                )
            except Exception as error:  # noqa: BLE001 - extra: never fail the report for the experiment read-out
                report["gsc"]["experiments"] = [{"status": f"unavailable: {short_error_message(error)}"}]
        try:
            if not published_urls:
                published_urls, lastmods = collect_published_urls(
                    text_fetcher, base_url, sitemap_index
                )
            report["index"] = build_index_section(
                gsc_client,
                site=gsc_site,
                urls=select_inspection_urls(
                    published_urls, site.get("inspection", {}), today
                ),
                published_map=published_map,
                lastmods=lastmods,
                today=today,
                sitemap_urls=len(published_urls),
            )
        except Exception as error:  # noqa: BLE001
            report["index"] = unavailable_section(short_error_message(error))

    # Indexing requests are opt-in (ORGANIC_REQUEST_INDEXING=true) and need the Indexing API plus
    # an Owner service account. Without them the section is unavailable and the playbook falls
    # back to an owner action.
    indexing_client: GSCClient | None = None
    if indexing_client_factory is not None:
        indexing_client = indexing_client_factory()
    elif os.environ.get("ORGANIC_REQUEST_INDEXING", "").lower() == "true":
        raw_indexing = os.environ.get("GSC_SERVICE_ACCOUNT_JSON", "")
        if raw_indexing.strip():
            try:
                indexing_client = GSCClient(raw_indexing, scope=INDEXING_SCOPE)
            except OrganicReportError as error:
                report["indexing"] = unavailable_section(str(error))
    else:
        report["indexing"] = unavailable_section("ORGANIC_REQUEST_INDEXING is not set to true")
    if indexing_client is not None:
        if isinstance(report["index"], dict) and report["index"].get("status") == "ok":
            try:
                report["indexing"] = build_indexing_section(
                    indexing_client,
                    index_section=report["index"],
                    previous_log=previous_indexing_log or {},
                    today=today,
                    settings=thresholds.get("index_request", {}),
                )
            except Exception as error:  # noqa: BLE001
                report["indexing"] = unavailable_section(short_error_message(error))
        else:
            report["indexing"] = unavailable_section("index status is unavailable")

    plausible_client: PlausibleClient | None = None
    if plausible_client_factory is not None:
        try:
            plausible_client = plausible_client_factory()
        except OrganicReportError as error:
            report["plausible"] = unavailable_section(str(error))
    else:
        api_key = os.environ.get("PLAUSIBLE_API_KEY", "")
        if api_key.strip():
            try:
                plausible_client = PlausibleClient(api_key)
            except OrganicReportError as error:
                report["plausible"] = unavailable_section(str(error))
        else:
            report["plausible"] = unavailable_section("PLAUSIBLE_API_KEY is not set")

    bot_days: list[str] = []
    if plausible_client is not None:
        bot_cfg = {**DEFAULT_THRESHOLDS["bot_days"], **(thresholds.get("bot_days") or {})}
        if bot_cfg.get("enabled", True):
            try:
                bot_days = fetch_bot_days(plausible_client, plausible_site, windows, bot_cfg)
            except Exception:  # noqa: BLE001 - the bot-day check is an extra: never fail the report for it
                bot_days = []
        if hasattr(plausible_client, "exclude_days"):
            plausible_client.exclude_days = set(bot_days)
    report["bot_days"] = bot_days
    report["bot_clusters"] = []
    cluster_cfg = {**DEFAULT_THRESHOLDS["bot_clusters"], **(thresholds.get("bot_clusters") or {})}
    if plausible_client is not None and cluster_cfg.get("enabled", True):
        try:
            report["bot_clusters"] = fetch_bot_clusters(plausible_client, plausible_site, windows, cluster_cfg, bot_days)
        except Exception as error:  # noqa: BLE001 - a warning only: never fail the report for it
            report["bot_clusters_error"] = short_error_message(error)
    if plausible_client is not None:
        try:
            report["plausible"] = build_plausible_section(
                plausible_client,
                site_id=plausible_site,
                current=windows["current"],
                previous=windows["previous"],
                conversion_terms=conversion_terms,
                conversion=conversion,
            )
        except OrganicReportError as error:
            report["plausible"] = unavailable_section(str(error))

    goals = site.get("conversion_goals") or []
    experiment_results: list[dict[str, Any]] | None = None
    if goals and plausible_client is not None:
        window = windows["current"]
        fetcher = kpi_fetcher or organic_conversion.default_kpi_fetcher(str(site.get("app_url") or ""))
        try:
            report["conversion"] = organic_conversion.build_conversion_section(
                plausible_client,
                site_id=plausible_site,
                date_range=window,
                goals=goals,
                thresholds=thresholds,
                kpi_fetcher=fetcher,
            )
            if experiments_markdown is not None:
                experiment_results = organic_conversion.monitor_experiments(
                    experiments_markdown,
                    today=today,
                    thresholds=thresholds,
                    merge_lookup=merge_lookup or (lambda _day: None),
                    metrics_fetcher=lambda path, start, end: organic_conversion.window_metrics(
                        plausible_client, plausible_site, path, start, end, goals, fetcher
                    ),
                )
                report["conversion"]["experiments"] = experiment_results
        except Exception as error:  # noqa: BLE001
            report["conversion"] = unavailable_section(short_error_message(error))
    elif goals:
        report["conversion"] = unavailable_section("Plausible is unavailable")

    if "log" not in report["indexing"] and previous_indexing_log:
        report["indexing"]["log"] = previous_indexing_log
    report["findings"] = build_findings(report, thresholds)
    if report["conversion"].get("status") == "ok":
        # Conversion findings come first within their severity: qualified outcomes beat traffic.
        report["findings"] = (
            organic_conversion.build_conversion_findings(report["conversion"], experiment_results or [])
            + report["findings"]
        )
    report["headline"] = build_headline(report, conversion_terms, conversion_label)
    report["headline"]["indexing"] = summarize_indexing(report["indexing"])
    if report["conversion"].get("status") == "ok":
        report["headline"]["conversion_funnel"] = report["conversion"]["totals"]
    return report


def short_error_message(error: Exception) -> str:
    message = str(error).strip() or error.__class__.__name__
    for secret_key in ("GSC_SERVICE_ACCOUNT_JSON", "PLAUSIBLE_API_KEY", "ADMIN_API_TOKEN", "private_key"):
        if secret_key in message:
            return "request failed"
    return message[:200]


def write_report_files(out_dir: Path, report: dict[str, Any], markdown: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    week = str(report["report_week"])
    json_path = out_dir / f"{week}.json"
    md_path = out_dir / f"{week}.md"
    serialized = json.dumps(report, indent=2, sort_keys=False) + "\n"
    json_path.write_text(serialized, encoding="utf-8")
    md_path.write_text(markdown, encoding="utf-8")
    shutil.copyfile(json_path, out_dir / "latest.json")
    shutil.copyfile(md_path, out_dir / "latest.md")


def network_sections_all_failed(report: dict[str, Any]) -> bool:
    sections = []
    for name in ("gsc", "index", "plausible"):
        payload = report.get(name)
        if isinstance(payload, dict):
            sections.append(payload.get("status") == "unavailable")
    return bool(sections) and all(sections)


def main() -> int:
    root = repo_root()
    organic_dir = root / organic_config.ORGANIC_DIR
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--today", type=str, default=None)
    parser.add_argument("--root", type=Path, default=root, help="Repository root")
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--thresholds", type=Path, default=None)
    args = parser.parse_args()

    organic_dir = args.root / organic_config.ORGANIC_DIR
    try:
        site = organic_config.load_site_config(organic_dir / "site.json")
    except organic_config.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    args.out_dir = args.out_dir or organic_dir / "reports"
    args.thresholds = args.thresholds or organic_dir / "thresholds.json"
    args.gsc_site = site["gsc_site"]
    args.plausible_site = site["plausible_site"]
    args.base_url = site["base_url"]
    args.content_dir = (args.root / site["content_dir"]) if site.get("content_dir") else Path("/nonexistent")

    if args.today:
        today = dt.date.fromisoformat(args.today)
    else:
        today = dt.datetime.now(dt.timezone.utc).date()

    thresholds = load_thresholds(args.thresholds)
    previous_indexing_log: dict[str, Any] = {}
    latest_path = args.out_dir / "latest.json"
    if latest_path.is_file():
        try:
            previous = json.loads(latest_path.read_text(encoding="utf-8")).get("indexing", {})
            if isinstance(previous, dict) and isinstance(previous.get("log"), dict):
                previous_indexing_log = previous["log"]
        except (OSError, json.JSONDecodeError):
            pass
    experiments_file = organic_dir / "EXPERIMENTS.md"
    experiments_markdown = experiments_file.read_text(encoding="utf-8") if experiments_file.is_file() else None
    report = build_report(
        experiments_markdown=experiments_markdown,
        merge_lookup=lambda day: organic_conversion.git_merge_date(args.root, day),
        previous_indexing_log=previous_indexing_log,
        # A dry run must never send indexing requests.
        indexing_client_factory=(lambda: None) if args.dry_run else None,
        today=today,
        thresholds=thresholds,
        base_url=args.base_url,
        gsc_site=args.gsc_site,
        plausible_site=args.plausible_site,
        content_dir=args.content_dir,
        site_config=site,
    )
    # Skipped on a dry run: it costs one Teachable call per active student.
    if site["lifecycle"]["enabled"] and not args.dry_run:
        report["lifecycle"] = organic_lifecycle.build_section(args.root, site["lifecycle"])
    markdown = render_markdown(report)

    if args.dry_run:
        print(markdown)
        return 1 if network_sections_all_failed(report) else 0

    write_report_files(args.out_dir, report, markdown)
    print(f"Wrote organic report {report['report_week']} to {args.out_dir}")
    return 1 if network_sections_all_failed(report) else 0


if __name__ == "__main__":
    raise SystemExit(main())
