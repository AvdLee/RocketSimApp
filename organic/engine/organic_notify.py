#!/usr/bin/env python3
"""Organic loop emails: run summary, Cursor API key expiry reminder, test email.

The weekly workflow calls `summary` after the agent finishes. In `merge.mode: auto` the pull
request is already merged by then, in `manual` mode it waits for the owner.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Sequence
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import organic_article  # noqa: E402
import organic_config  # noqa: E402
import organic_guard  # noqa: E402

RESEND_ENDPOINT = "https://api.resend.com/emails"
DEFAULT_EMAIL_FROM = organic_config.DEFAULT_SITE["email"]["from"]
LATEST_JSON_PATH = f"{organic_config.ORGANIC_DIR}/reports/latest.json"

PostCallable = Callable[[str, bytes, dict[str, str]], tuple[int, str]]

# Email look: the Mission Control dashboard palette on RocketQ-style table layout (inline styles and
# bgcolor, no flex or grid), so it holds up in Apple Mail, Gmail and Outlook.
BG, PANEL, PANEL2, LINE = "#0b0d10", "#14181d", "#1a1f26", "#242b34"
TEXT, MUTED, ACCENT = "#e8ecf1", "#8a95a3", "#5eb0ff"
UP, DOWN, WARN = "#4ade80", "#f87171", "#fbbf24"
FONT = "-apple-system,BlinkMacSystemFont,Inter,Segoe UI,Helvetica,Arial,sans-serif"  # unquoted: used inside style='...'
TABLE = "<table role='presentation' width='100%' cellpadding='0' cellspacing='0'"


class NotifyError(RuntimeError):
    """Raised when organic notify cannot complete safely."""


def extract_email_summary(body: str) -> str:
    lines = _section_content_lines(body, "Email summary")
    if lines is None:
        return (
            "This pull request has no email summary. "
            "Open the pull request on GitHub to review the full report."
        )
    bullets = [line for line in lines if line.lstrip().startswith(("-", "*"))]
    kept = bullets if bullets else [line for line in lines if line.strip()]
    return "\n".join(kept).strip()


def extract_needs_you(body: str) -> list[str]:
    lines = _section_content_lines(body, "Needs you")
    if lines is None:
        return []
    items: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(("-", "*")):
            items.append(stripped.lstrip("-*").strip())
    return items



ConversionChange = list[tuple[str, str]]  # (field title, text); an empty title is a plain line


def extract_conversion_changes(body: str) -> list[ConversionChange]:
    """The `## Conversion changes` section, one entry per change. Empty when missing or "None"."""
    changes = organic_guard.parse_conversion_changes(body)
    if not changes:
        return []
    result: list[ConversionChange] = []
    loose: ConversionChange = []
    for change in changes:
        if "_text" in change:
            if not organic_guard.NOTHING.match(change["_text"]):
                loose.append(("", change["_text"]))
            continue
        result.append(
            [(organic_guard.FIELD_TITLES[field], change[field]) for field in organic_guard.CHANGE_FIELDS if change.get(field)]
        )
    return result or ([loose] if loose else [])


CONVERSION_TITLES = {
    "merged": "Conversion changes (auto-merged)",
    "ready": "Conversion changes (awaiting your review)",
    "blocked": "Conversion changes (not merged)",
    "quiet": "Conversion changes (logged, no site change)",
}


def _conversion_section(status: str, changes: Sequence[ConversionChange]) -> tuple[str, str]:
    if not changes:
        return "", ""
    title = CONVERSION_TITLES[status]
    boxes = []
    for change in changes:
        rows = "".join(
            f"<div style='margin:0 0 4px 0;'>{f'<strong>{html.escape(label)}:</strong> ' if label else ''}{_linkify(text)}</div>"
            for label, text in change
        )
        boxes.append(_card(rows, accent=WARN))
    text_lines = []
    for change in changes:
        for index, (label, text) in enumerate(change):
            text_lines.append(("- " if index == 0 else "  ") + (f"{label}: " if label else "") + text)
    return f"{_heading(title)}{''.join(boxes)}", f"{title.upper()}\n" + "\n".join(text_lines) + "\n\n"


def format_delta(
    current: int | float | None,
    previous: int | float | None,
) -> str:
    if current is None:
        return "n/a"
    if isinstance(current, float) and current == int(current):
        formatted = f"{int(current):,}"
    elif isinstance(current, float):
        formatted = f"{current:,.2f}"
    else:
        formatted = f"{int(current):,}"
    if previous is None or previous == 0:
        return formatted
    if isinstance(previous, float):
        pct = ((current - previous) / previous) * 100.0
    else:
        pct = ((current - previous) / float(previous)) * 100.0
    sign = "+" if pct >= 0 else ""
    return f"{formatted} ({sign}{pct:.1f}%)"


LIST_STYLE = "margin:0;padding-left:20px;"


def _indexing_lines(headline: dict[str, Any]) -> list[str]:
    """Plain-language results of the automatic Search Console indexing requests."""
    indexing = headline.get("indexing")
    if not isinstance(indexing, dict) or not indexing:
        return []
    if indexing.get("status") != "ok":
        reason = str(indexing.get("reason") or "unknown reason")
        if reason in ("not enabled", "ORGANIC_REQUEST_INDEXING is not set to true"):
            return []
        return [f"Automatic indexing requests did not run: {reason}"]

    def paths(urls: Sequence[str]) -> str:
        return ", ".join(urlparse(url).path or url for url in urls)

    lines: list[str] = []
    if indexing.get("requested"):
        lines.append(f"Requested indexing in Search Console: {paths(indexing['requested'])}")
    if indexing.get("indexed_since_request"):
        lines.append(f"Now indexed after our request: {paths(indexing['indexed_since_request'])}")
    if indexing.get("waiting"):
        lines.append(f"Requested earlier, waiting for Google: {paths(indexing['waiting'])}")
    if indexing.get("failed"):
        lines.append(f"Indexing request failed: {paths(indexing['failed'])}")
    if indexing.get("gave_up"):
        lines.append(
            "Still not indexed after repeated requests, the page itself needs a look: "
            f"{paths(indexing['gave_up'])}"
        )
    return lines


def _indexing_section(headline: dict[str, Any]) -> tuple[str, str]:
    lines = _indexing_lines(headline)
    if not lines:
        return "", ""
    return (
        f"{_heading('Search Console indexing')}{_list_card([html.escape(line) for line in lines])}",
        "SEARCH CONSOLE INDEXING\n" + "\n".join(f"- {line}" for line in lines) + "\n\n",
    )


def _heading(title: str) -> str:
    return (
        f"<h2 style='font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:{MUTED};"
        f"margin:28px 0 10px 0;'>{html.escape(title)}</h2>"
    )


def _card(content: str, *, accent: str | None = None, padding: str = "16px 18px") -> str:
    edge = f"border-left:3px solid {accent};" if accent else ""
    return (
        f"{TABLE} style='border-collapse:separate;margin:0 0 12px 0;'><tr>"
        f"<td bgcolor='{PANEL}' style='background:{PANEL};border:1px solid {LINE};{edge}border-radius:14px;"
        f"padding:{padding};color:{TEXT};'>{content}</td></tr></table>"
    )


def _list_card(items: Sequence[str]) -> str:
    """A card with one bullet per item. Items are already escaped HTML."""
    rows = "".join(f"<li style='margin:0 0 8px 0;'>{item}</li>" for item in items)
    return _card(f"<ul style='{LIST_STYLE}'>{rows}</ul>", padding="16px 18px 8px 18px")


def _button(label: str, link: str) -> str:
    return (
        "<table role='presentation' cellpadding='0' cellspacing='0' style='margin:28px 0 4px 0;'><tr>"
        f"<td bgcolor='{ACCENT}' style='background:{ACCENT};border-radius:10px;'>"
        f"<a href=\"{html.escape(link)}\" style=\"display:inline-block;padding:13px 22px;color:{BG};"
        f"font-weight:700;text-decoration:none;\">{html.escape(label)}</a></td></tr></table>"
    )


def _layout(*, subject: str, title: str, subtitle: str, preheader: str, content: str) -> str:
    """The shared email document: Mission Control header, content, footer. Dark, like the dashboard."""
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<meta name='color-scheme' content='dark'><meta name='supported-color-schemes' content='dark'>"
        f"<title>{html.escape(subject)}</title>"
        "<style>@media (max-width:480px){.wrap{padding:20px 10px !important;}.num{font-size:12px !important;}}</style>"
        f"</head><body style='margin:0;padding:0;background:{BG};'>"
        f"<div style='display:none;max-height:0;overflow:hidden;opacity:0;'>{html.escape(preheader)}</div>"
        f"{TABLE} bgcolor='{BG}' style='background:{BG};'><tr>"
        f"<td align='center' class='wrap' style='padding:32px 12px;font-family:{FONT};'>"
        f"{TABLE} style='max-width:600px;'><tr>"
        f"<td align='left' style='font-family:{FONT};font-size:15px;line-height:1.5;color:{TEXT};'>"
        f"<div style='font-size:12px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:{ACCENT};'>Mission Control</div>"
        f"<h1 style='font-size:28px;line-height:1.2;letter-spacing:-.02em;margin:8px 0 2px 0;color:{TEXT};'>{html.escape(title)}</h1>"
        f"<div style='color:{MUTED};margin:0 0 20px 0;'>{html.escape(subtitle)}</div>"
        f"{content}"
        f"<div style='border-top:1px solid {LINE};margin:28px 0 0 0;padding:14px 0 0 0;font-size:12px;color:{MUTED};'>"
        "Sent by the Mission Control organic growth loop.</div>"
        "</td></tr></table></td></tr></table></body></html>"
    )


def _linkify(text: str) -> str:
    """Escape text and turn bare http(s) URLs into links."""
    escaped = html.escape(text)
    return re.sub(
        r"(https?://[^\s<]+?)([.,;:)]*(?:\s|$))",
        lambda match: f'<a href="{match.group(1)}" style="color:{ACCENT};">{match.group(1)}</a>{match.group(2)}',
        escaped,
    )


def _format_value(value: int | float | None, decimals: int = 0) -> str:
    if value is None:
        return "-"
    return f"{value:,.{decimals}f}"


def _change_text(
    current: int | float | None,
    previous: int | float | None,
    *,
    decimals: int = 0,
    lower_is_better: bool = False,
) -> str:
    if current is None or previous is None:
        return "-"
    difference = current - previous
    if difference == 0:
        return "no change"
    sign = "+" if difference > 0 else "-"
    absolute = f"{sign}{abs(difference):,.{decimals}f}"
    if lower_is_better:
        return f"{absolute} ({'better' if difference < 0 else 'worse'})"
    if previous == 0:
        return f"{absolute} (new)"
    return f"{absolute} ({sign}{abs(difference) / previous * 100:,.0f}%)"


NumbersRow = tuple[str, str, str, str]  # label, before, now, change


def _metric_row(
    headline: dict[str, Any],
    label: str,
    current_key: str,
    previous_key: str,
    *,
    decimals: int = 0,
    optional: bool = False,
) -> NumbersRow | None:
    current = headline.get(current_key)
    previous = headline.get(previous_key)
    if optional and current is None and previous is None:
        return None
    return (
        label,
        _format_value(previous, decimals),
        _format_value(current, decimals),
        _change_text(current, previous, decimals=decimals),
    )


def _numbers_groups(headline: dict[str, Any]) -> list[tuple[str, list[NumbersRow]]]:
    """The numbers SEO and GEO work can move, in three groups. Columns read before, now, change.

    Average position is left out of the summary on purpose: more indexed pages naturally pull it
    down, so it says little about whether the work paid off. It stays in the full report.
    Total website visitors are left out as well because campaigns and newsletters move them.
    """
    conversion = str(headline.get("conversion_label") or "Conversion visitors")
    search: list[NumbersRow | None] = [
        _metric_row(headline, "Impressions", "gsc_impressions", "gsc_impressions_prev"),
        _metric_row(headline, "Clicks", "gsc_clicks", "gsc_clicks_prev"),
        _metric_row(
            headline,
            "Impressions per day, burst days excluded",
            "clean_impressions_per_day",
            "clean_impressions_per_day_prev",
            optional=True,
        ),
        _metric_row(
            headline,
            "Clicks per day, burst days excluded",
            "clean_clicks_per_day",
            "clean_clicks_per_day_prev",
            decimals=1,
            optional=True,
        ),
        _metric_row(headline, "Visitors from organic search", "organic_visitors", "organic_visitors_prev", optional=True),
        _metric_row(
            headline,
            f"{conversion} from organic search",
            "organic_conversion_visitors",
            "organic_conversion_visitors_prev",
            optional=True,
        ),
    ]
    top20 = headline.get("queries_top20")
    if top20 is not None:
        search.append(("Queries in top 20", "-", _format_value(top20), "-"))
    search.append(("Pages indexed by Google", "-", _indexed_of_published(headline), "-"))
    sitemap_urls = headline.get("sitemap_urls")
    if isinstance(sitemap_urls, (int, float)) and sitemap_urls > (headline.get("published_urls") or 0):
        search[-1] = (
            "Pages indexed by Google (sampled)",
            "-",
            _indexed_of_published(headline),
            f"{_format_value(sitemap_urls)} in sitemap",
        )
    google_ai: list[NumbersRow | None] = [
        _metric_row(headline, "Impressions", "ai_impressions", "ai_impressions_prev", optional=True),
        _metric_row(headline, "Clicks", "ai_clicks", "ai_clicks_prev", optional=True),
        _share_row(headline),
    ]
    if not (headline.get("ai_impressions") or headline.get("ai_impressions_prev")):
        google_ai = []  # no AI impressions in either window (new site): an all-zero block says nothing
    assistants: list[NumbersRow | None] = [
        _metric_row(headline, "Visitors from AI assistants", "ai_visitors", "ai_visitors_prev", optional=True),
    ]
    for source in headline.get("ai_assistant_sources") or []:
        if isinstance(source, dict) and (source.get("visitors") or source.get("visitors_previous")):
            assistants.append(
                _metric_row(
                    {"now": source.get("visitors"), "before": source.get("visitors_previous")},
                    f"\u21b3 {source.get('source')}",
                    "now",
                    "before",
                )
            )
    assistants.append(
        _metric_row(
            headline,
            f"{conversion} from AI assistants",
            "ai_conversion_visitors",
            "ai_conversion_visitors_prev",
            optional=True,
        )
    )
    groups = [
        ("Search (Google)", [row for row in search if row]),
        ("AI in Google Search (AI Overviews and AI Mode)", [row for row in google_ai if row]),
        ("AI assistants (ChatGPT, Claude, Perplexity)", [row for row in assistants if row]),
        ("Inline banners (visitors who clicked, of those who saw it)", _banner_rows(headline)),
    ]
    return [(title, rows) for title, rows in groups if rows]


def _banner_rows(headline: dict[str, Any]) -> list[NumbersRow]:
    """Click-through per inline banner: secondary goals labelled "<name> banner views" and "<name> banner clicks"."""
    rows = headline.get("conversion_secondary")
    if not isinstance(rows, list):
        return []
    pairs: dict[str, dict[str, dict[str, Any]]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        label = str(row.get("label") or "")
        for kind in ("views", "clicks"):
            suffix = f" banner {kind}"
            if label.lower().endswith(suffix):
                pairs.setdefault(label[: -len(suffix)], {})[kind] = row
    result: list[NumbersRow] = []
    for name, pair in pairs.items():
        if "views" not in pair or "clicks" not in pair:
            continue
        views, clicks = pair["views"], pair["clicks"]
        now_views = int(views.get("goal_visitors") or 0)
        before_views = int(views.get("goal_visitors_previous") or 0)
        if now_views < 1 and before_views < 1:
            continue
        now_clicks = int(clicks.get("goal_visitors") or 0)
        before_clicks = int(clicks.get("goal_visitors_previous") or 0)
        now = now_clicks / now_views * 100 if now_views else None
        before = before_clicks / before_views * 100 if before_views else None
        if now is None:
            change = "-"
        elif before is None:
            change = "new"
        elif round(now - before, 1) == 0:
            change = "no change"
        else:
            change = f"{now - before:+.1f} pts"
        result.append(
            (
                f"{name} ({now_clicks:,} of {now_views:,})",
                "-" if before is None else f"{before:.1f}%",
                "-" if now is None else f"{now:.1f}%",
                change,
            )
        )
    return result


def _share_row(headline: dict[str, Any]) -> NumbersRow | None:
    """Share of all search impressions that came from Google's AI features."""
    shares = []
    for ai_key, total_key in (("ai_impressions_prev", "gsc_impressions_prev"), ("ai_impressions", "gsc_impressions")):
        ai, total = headline.get(ai_key), headline.get(total_key)
        if isinstance(ai, (int, float)) and isinstance(total, (int, float)) and total > 0:
            shares.append(ai / total * 100)
        else:
            shares.append(None)
    before, now = shares
    if now is None:
        return None
    change = "-" if before is None else (f"{now - before:+.0f} pts" if round(now - before) else "no change")
    return ("Share of all impressions", "-" if before is None else f"{before:.0f}%", f"{now:.0f}%", change)


def _window_label(window: Any) -> str:
    if not isinstance(window, (list, tuple)) or len(window) != 2:
        return ""
    try:
        start = dt.date.fromisoformat(str(window[0]))
        end = dt.date.fromisoformat(str(window[1]))
    except ValueError:
        return ""
    return f"{start.day} {start.strftime('%b')} to {end.day} {end.strftime('%b')}"


def _numbers_section(headline: dict[str, Any]) -> tuple[str, str]:
    windows = headline.get("windows") if isinstance(headline.get("windows"), dict) else {}
    now_label = _window_label(windows.get("current")) or "last 28 days"
    before_label = _window_label(windows.get("previous")) or "the 28 days before"
    groups = _numbers_groups(headline)

    cell = f"padding:9px 0 9px 10px;border-top:1px solid {LINE};vertical-align:top;font-size:13px;"
    number = f"{cell}text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;"
    head = (
        f"padding:12px 0 8px 10px;font-size:11px;letter-spacing:.06em;text-transform:uppercase;"
        f"color:{MUTED};vertical-align:bottom;font-weight:600;"
    )
    html_tables = []
    for title, rows in groups:
        header = (
            f"<tr><th align='left' style='{head}padding-left:0;color:{TEXT};'>{html.escape(title)}</th>"
            f"<th align='right' style='{head}'>Before</th><th align='right' style='{head}'>Now</th>"
            f"<th align='right' style='{head}'>Change</th></tr>"
        )
        body = "".join(
            f"<tr><td style='{cell}padding-left:0;'>{html.escape(label)}</td>"
            f"<td class='num' style='{number}color:{MUTED};'>{html.escape(before)}</td>"
            f"<td class='num' style='{number}font-weight:700;'>{html.escape(now)}</td>"
            f"<td class='num' style='{number}font-weight:600;color:{_change_color(change)};'>{html.escape(change)}</td></tr>"
            for label, before, now, change in rows
        )
        html_tables.append(_card(f"{TABLE} style='border-collapse:collapse;'>{header}{body}</table>", padding="0 16px 4px 16px"))
    note = ""
    note_text = ""
    previous_impressions = headline.get("gsc_impressions_prev")
    if isinstance(previous_impressions, (int, float)) and previous_impressions < 50:
        note = (
            f"<p style='font-size:13px;margin:8px 0 0 0;color:{MUTED};'>The earlier period was small "
            f"({previous_impressions:,.0f} impressions), so percentages swing a lot. "
            "Compare the raw numbers.</p>"
        )
        note_text = (
            f"The earlier period was small ({previous_impressions:,.0f} impressions), "
            "so percentages swing a lot. Compare the raw numbers.\n"
        )
    periods = f"Before: {before_label} \u00b7 Now: {now_label}"
    html_section = (
        f"{_heading('The numbers')}<p style='font-size:13px;margin:0 0 10px 0;color:{MUTED};'>{html.escape(periods)}</p>"
        f"{''.join(html_tables)}{note}"
    )
    text_blocks = []
    for title, rows in groups:
        widths = [max(len(row[index]) for row in rows) for index in range(4)]
        lines = [
            f"{label:<{widths[0]}}  {before:>{widths[1]}}  {now:>{widths[2]}}  {change}"
            for label, before, now, change in rows
        ]
        text_blocks.append(f"{title.upper()}  (before: {before_label}, now: {now_label})\n" + "\n".join(lines))
    text_section = "THE NUMBERS\n" + "\n\n".join(text_blocks) + "\n" + note_text + "\n"
    return html_section, text_section


def _change_color(change: str) -> str:
    """Green for a gain, red for a drop, muted otherwise. The sign carries the meaning, color reinforces it."""
    if change.endswith("(worse)"):
        return DOWN
    if change.endswith("(better)") or change.startswith("+"):
        return UP
    if change.startswith("-") and len(change) > 1:
        return DOWN
    return MUTED


def _tiles_section(headline: dict[str, Any]) -> str:
    """Up to three headline numbers from the search group, shown above the details."""
    rows = {row[0]: row for _title, group in _numbers_groups(headline)[:1] for row in group}
    tiles = []
    for label, short in (("Impressions", "Impressions"), ("Clicks", "Clicks"), ("Visitors from organic search", "From search")):
        if label not in rows or rows[label][2] == "-":
            continue
        _label, _before, now, change = rows[label]
        tiles.append(
            f"<td width='33%' valign='top' bgcolor='{PANEL2}' style='background:{PANEL2};border:1px solid {LINE};"
            f"border-radius:12px;padding:12px;'>"
            f"<div style='font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:{MUTED};'>{short}</div>"
            f"<div style='font-size:26px;line-height:1.2;font-weight:700;margin:4px 0;color:{TEXT};'>{html.escape(now)}</div>"
            f"<div style='font-size:12px;font-weight:600;color:{_change_color(change)};'>{html.escape(change)}</div></td>"
        )
    if not tiles:
        return ""
    gap = "<td width='8' style='width:8px;font-size:0;'>&nbsp;</td>"
    return f"{TABLE} style='table-layout:fixed;border-collapse:separate;margin:8px 0 0 0;'><tr>{gap.join(tiles)}</tr></table>"


def _section_content_lines(body: str, heading: str) -> list[str] | None:
    pattern = re.compile(rf"^## {re.escape(heading)}\s*$", re.MULTILINE)
    match = pattern.search(body)
    if not match:
        return None
    rest = body[match.end() :]
    next_heading = re.search(r"\n## ", rest)
    if next_heading:
        rest = rest[: next_heading.start()]
    return [line.rstrip() for line in rest.splitlines()]


def _indexed_of_published(headline: dict[str, Any]) -> str:
    indexed = headline.get("indexed_urls")
    published = headline.get("published_urls")
    if indexed is None and published is None:
        return "n/a"
    left = format_delta(indexed if isinstance(indexed, (int, float)) else None, None)
    right = format_delta(published if isinstance(published, (int, float)) else None, None)
    return f"{left} of {right}"


def _default_post(url: str, data: bytes, headers: dict[str, str]) -> tuple[int, str]:
    # Resend sits behind Cloudflare, which rejects urllib's default User-Agent with error 1010.
    headers = {"User-Agent": "organic-loop/1.0", **headers}
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", errors="replace")


def send_email(
    subject: str,
    html_body: str,
    text_body: str,
    *,
    api_key: str,
    to: str,
    sender: str = DEFAULT_EMAIL_FROM,
    post: PostCallable | None = None,
) -> None:
    if not api_key:
        raise NotifyError("RESEND_API_KEY is required")
    if not to:
        raise NotifyError("ORGANIC_EMAIL_TO is required")
    payload = json.dumps(
        {"from": sender, "to": [to], "subject": subject, "html": html_body, "text": text_body}
    ).encode("utf-8")
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    status, body = (post or _default_post)(RESEND_ENDPOINT, payload, headers)
    if status < 200 or status >= 300:
        excerpt = body.replace(api_key, "***")[:240].replace("\n", " ")
        raise NotifyError(f"Resend request failed with HTTP {status}: {excerpt}")


def sender_for(site: dict[str, Any]) -> str:
    """The `ORGANIC_EMAIL_FROM` environment variable wins over `email.from` in the site config."""
    return os.environ.get("ORGANIC_EMAIL_FROM", "").strip() or str(site["email"]["from"])


STATUS_STYLE = {
    "merged": (UP, "Merged automatically", "[Merged]"),
    "ready": (UP, "Ready to merge", "[Merge]"),
    "blocked": (DOWN, "Not merged", "[Blocked]"),
    "quiet": (ACCENT, "Quiet week", "[Info]"),
}


def _ready_line(reason: str | None) -> str:
    """Why a `ready` pull request was not merged automatically (the workflow passes `unknown` when there is no reason)."""
    line = "Checks passed. The pull request waits for your merge"
    return f"{line}: {reason}." if reason and reason != "unknown" else f"{line}."


def _merged_note(reason: str | None) -> str:
    """Optional warning on a merged run (the workflow passes `unknown` when there is none)."""
    return f" Note: {reason}." if reason and reason != "unknown" else ""


def build_summary_email(
    *,
    site_name: str,
    status: str,
    report_week: str,
    email_summary: str,
    needs_you: Sequence[str],
    headline: dict[str, Any],
    link: str,
    run_url: str | None = None,
    reason: str | None = None,
    articles: Sequence[dict[str, Any]] = (),
    conversion_changes: Sequence[ConversionChange] = (),
) -> tuple[str, str, str]:
    """One email per weekly run. `status` is merged, ready, blocked or quiet.

    `conversion_changes` (from the `## Conversion changes` section) get their own block right after
    the summary, titled by whether they shipped, so the owner sees every page, KPI and edit.
    """
    color, title, prefix = STATUS_STYLE[status]
    period = report_week or "unknown"
    subject_detail = {
        "merged": "changes merged and deploying",
        "ready": "pull request ready to merge",
        "blocked": "pull request needs you",
        "quiet": "no site changes",
    }[status]
    if conversion_changes:
        count = len(conversion_changes)
        subject_detail += f", {count} conversion change{'s' if count != 1 else ''}"
    if any(block["heading"] == "New article" for block in articles):
        subject_detail += ", new article"
    subject = f"{prefix} {site_name} organic {period}: {subject_detail}"
    status_line = {
        "merged": "The guard and the checks passed, so the pull request was merged and the site is deploying."
        + _merged_note(reason),
        "ready": _ready_line(reason),
        "blocked": f"The pull request was not merged automatically: {reason or 'see the run'}.",
        "quiet": "No page needed a change this week, so there is no pull request.",
    }[status]
    button_label = {
        "merged": "Open the merged pull request",
        "ready": "Review and merge the pull request",
        "blocked": "Open the pull request",
        "quiet": "Open the backlog",
    }[status]

    summary_lines = [
        line.strip().lstrip("-*").strip() for line in email_summary.splitlines() if line.strip()
    ]
    needs = [item for item in needs_you if not item.lower().startswith("nothing")]
    numbers_html, numbers_text = _numbers_section(headline)
    indexing_html, indexing_text = _indexing_section(headline)
    conversion_html, conversion_text = _conversion_section(status, conversion_changes)

    articles_html = "".join(
        _heading(block["heading"]) + _card(organic_article.digest_html(block, ACCENT), accent=ACCENT) for block in articles
    )
    articles_text = organic_article.digest_text(list(articles))

    summary_html = ""
    if summary_lines:
        summary_html = f"{_heading('What changed')}{_list_card([html.escape(line) for line in summary_lines])}"
    needs_html = ""
    needs_text = ""
    if needs:
        needs_html = f"{_heading('Needs you')}{_list_card([_linkify(item) for item in needs])}"
        needs_text = "NEEDS YOU\n" + "\n".join(f"- {item}" for item in needs) + "\n\n"
    run_html = ""
    run_text = ""
    if run_url and status == "blocked":
        run_html = (
            f"<p style='margin:12px 0;'>Workflow run: <a href=\"{html.escape(run_url)}\" style=\"color:{ACCENT};\">"
            f"{html.escape(run_url)}</a></p>"
        )
        run_text = f"Workflow run: {run_url}\n\n"

    banner = _card(
        f"<div style='font-size:20px;font-weight:700;color:{color};'>{html.escape(title)}</div>"
        f"<div style='margin:4px 0 0 0;'>{html.escape(status_line)}</div>",
        accent=color,
    )
    html_body = _layout(
        subject=subject,
        title=site_name,
        subtitle=f"Organic growth, {period}",
        preheader=status_line,
        content=(
            f"{banner}{run_html}{articles_html}{_tiles_section(headline)}{summary_html}{conversion_html}{needs_html}"
            f"{indexing_html}{numbers_html}{_button(button_label, link)}"
        ),
    )
    summary_text = ("WHAT CHANGED\n" + "\n".join(f"- {line}" for line in summary_lines) + "\n\n") if summary_lines else ""
    text_body = (
        f"{title.upper()}: {status_line}\n\n{run_text}{articles_text}{summary_text}{conversion_text}{needs_text}"
        f"{indexing_text}{numbers_text}{button_label}:\n{link}\n"
    )
    return subject, html_body, text_body


SLACK_STATUS_EMOJI = {"merged": ":white_check_mark:", "ready": ":large_green_circle:", "blocked": ":red_circle:", "quiet": ":large_blue_circle:"}
SLACK_TEXT_LIMIT = 2900


def _mrkdwn(text: str) -> str:
    """Convert the Markdown the agent writes (links, bold, escapes) to Slack mrkdwn."""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"<\2|\1>", text)
    text = re.sub(r"(?<![|<\w])(https?://[^\s<>|)]*[^\s<>|).,;:!?])", r"<\1>", text)
    return re.sub(r"\*\*([^*]+)\*\*", r"*\1*", text)


def _slack_bullets(lines: Sequence[str]) -> str:
    text = "\n".join(f"\u2022 {_mrkdwn(line)}" for line in lines)
    return text if len(text) <= SLACK_TEXT_LIMIT else text[: SLACK_TEXT_LIMIT - 1].rstrip() + "\u2026"


def build_slack_summary(
    *,
    site_name: str,
    status: str,
    report_week: str,
    email_summary: str,
    needs_you: Sequence[str],
    headline: dict[str, Any],
    link: str,
    run_url: str | None = None,
    reason: str | None = None,
    report_url: str | None = None,
    articles: Sequence[dict[str, Any]] = (),
    conversion_changes: Sequence[ConversionChange] = (),
) -> dict[str, Any]:
    """Slack Block Kit message with the same content as the summary email."""
    _color, title, _prefix = STATUS_STYLE[status]
    period = report_week or "unknown"
    emoji = SLACK_STATUS_EMOJI[status]
    status_line = {
        "merged": "Checks passed, the pull request was merged and the site is deploying." + _merged_note(reason),
        "ready": _ready_line(reason),
        "blocked": f"Not merged: {reason or 'see the run'}.",
        "quiet": "No page needed a change this week.",
    }[status]
    button_label = {
        "merged": "View merged pull request",
        "ready": "Review pull request",
        "blocked": "Open pull request",
        "quiet": "Open the backlog",
    }[status]
    summary_lines = [line.strip().lstrip("-*").strip() for line in email_summary.splitlines() if line.strip()]
    needs = [item for item in needs_you if not item.lower().startswith("nothing")]

    blocks: list[dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": f"{site_name} organic {period}"[:150]}},
        {"type": "section", "text": {"type": "mrkdwn", "text": f"{emoji} *{title}*\n{_mrkdwn(status_line)}"}},
    ]
    for block in articles:
        heading = f"*{block['heading']}*\n" + (f"<{block['url']}|{_mrkdwn(block['title'])}>" if block["url"] else _mrkdwn(block["title"]))
        text = heading + "\n" + _slack_bullets(block["lines"])
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": text[:SLACK_TEXT_LIMIT]}})
    if summary_lines:
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": "*What changed*\n" + _slack_bullets(summary_lines)}})
    for index, change in enumerate(conversion_changes):
        heading = f"*{CONVERSION_TITLES[status]}*\n" if index == 0 else ""
        text = heading + "\n".join((f"*{label}:* " if label else "") + _mrkdwn(value) for label, value in change)
        if len(text) > SLACK_TEXT_LIMIT:
            text = text[: SLACK_TEXT_LIMIT - 1].rstrip() + "\u2026"
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": text}})
    if needs:
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": "*Needs you*\n" + _slack_bullets(needs)}})
    indexing = _indexing_lines(headline)
    if indexing:
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": "*Indexing*\n" + _slack_bullets(indexing)}})
    for title, rows in _numbers_groups(headline) if headline else []:
        lines = [
            f"{label.replace(chr(0x21b3) + ' ', 'of which ')}: " + (f"{before} \u2192 " if before != "-" else "") + f"*{now}*" + (f" \u00b7 {change}" if change not in ("-", "") else "")
            for label, before, now, change in rows
            if now not in ("-", "n/a")
        ]
        if lines:
            blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": f"*{title}*\n" + _slack_bullets(lines)}})
    buttons: list[dict[str, Any]] = [
        {"type": "button", "text": {"type": "plain_text", "text": button_label}, "url": link, "style": "primary"}
    ]
    if report_url:
        buttons.append({"type": "button", "text": {"type": "plain_text", "text": "Open report"}, "url": report_url})
    if run_url and status == "blocked":
        buttons.append({"type": "button", "text": {"type": "plain_text", "text": "Workflow run"}, "url": run_url})
    blocks.append({"type": "actions", "elements": buttons})
    fallback = f"{site_name} organic {period}: {title}"
    return {"text": fallback, "blocks": blocks}


def send_slack(webhook_url: str, payload: dict[str, Any], *, post: PostCallable | None = None) -> None:
    if not webhook_url:
        raise NotifyError("SLACK_WEBHOOK_URL is required")
    headers = {"Content-Type": "application/json"}
    status, body = (post or _default_post)(webhook_url, json.dumps(payload).encode("utf-8"), headers)
    if status < 200 or status >= 300:
        excerpt = body.replace(webhook_url, "***")[:200].replace("\n", " ")
        raise NotifyError(f"Slack request failed with HTTP {status}: {excerpt}")



def load_headline(path: Path) -> tuple[str, dict[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "unknown", {}
    headline = payload.get("headline") if isinstance(payload.get("headline"), dict) else {}
    if isinstance(payload.get("windows"), dict):
        headline = {**headline, "windows": payload["windows"]}
    plausible = payload.get("plausible") if isinstance(payload.get("plausible"), dict) else {}
    conversion = plausible.get("conversion") if isinstance(plausible.get("conversion"), dict) else {}
    if isinstance(conversion.get("secondary"), list):
        headline = {**headline, "conversion_secondary": conversion["secondary"]}
    return str(payload.get("report_week") or "unknown"), headline


def run_summary(
    *,
    status: str,
    body_file: Path,
    link: str,
    run_url: str | None,
    reason: str | None,
    dry_run: bool,
    api_key: str | None,
    to: str | None,
    site: dict[str, Any],
    latest_path: Path,
    slack_webhook: str | None = None,
    report_url: str | None = None,
    post: PostCallable | None = None,
    articles: Sequence[dict[str, Any]] = (),
) -> int:
    body = body_file.read_text(encoding="utf-8") if body_file.is_file() else ""
    week, headline = load_headline(latest_path)
    needs = extract_needs_you(body)
    conversion_changes = extract_conversion_changes(body)
    slack_payload = build_slack_summary(
        site_name=str(site["name"]),
        status=status,
        report_week=week,
        email_summary=extract_email_summary(body) if body else "",
        needs_you=needs,
        headline=headline,
        link=link,
        run_url=run_url,
        reason=reason,
        report_url=report_url,
        conversion_changes=conversion_changes,
        articles=articles,
    )
    # Slack first and never fatal: a Slack problem must not stop the email.
    if slack_webhook and not dry_run:
        try:
            send_slack(slack_webhook, slack_payload, post=post)
            print("Slack message sent.")
        except NotifyError as error:
            print(f"Slack skipped: {error}", file=sys.stderr)
    elif slack_webhook and dry_run:
        print(json.dumps(slack_payload, indent=2))
    if status == "quiet" and not any(block["url"] for block in articles) and not [i for i in needs if not i.lower().startswith("nothing")] and not _indexing_lines(headline):
        print("Quiet week, nothing needs the owner and no indexing requests. No email.")
        return 0
    subject, html_body, text_body = build_summary_email(
        site_name=str(site["name"]),
        status=status,
        report_week=week,
        email_summary=extract_email_summary(body) if body else "",
        needs_you=needs,
        headline=headline,
        link=link,
        run_url=run_url,
        reason=reason,
        conversion_changes=conversion_changes,
        articles=articles,
    )
    if dry_run:
        print(subject)
        print(text_body)
        return 0
    if not api_key or not to:
        raise NotifyError("RESEND_API_KEY and ORGANIC_EMAIL_TO are required to send.")
    send_email(subject, html_body, text_body, api_key=api_key, to=to, sender=sender_for(site))
    print("Summary email sent.")
    return 0


KEY_LIFETIME_DAYS = 180
KEY_REMINDER_DAYS = (30, 14, 7, 3, 2, 1, 0)


def key_days_left(created: dt.date, today: dt.date, lifetime_days: int = KEY_LIFETIME_DAYS) -> int:
    """Whole days until the key expires. Negative once it has expired."""
    return (created + dt.timedelta(days=lifetime_days) - today).days


def should_send_key_reminder(days_left: int) -> bool:
    """Remind on fixed days before expiry, then every day once expired."""
    return days_left in KEY_REMINDER_DAYS or days_left < 0


def build_key_expiry_email(
    *, site_name: str, days_left: int, expires: dt.date, secrets_url: str
) -> tuple[str, str, str]:
    if days_left < 0:
        subject = f"[Action] The Cursor API key for the {site_name} organic agent has expired"
        status = f"The key expired on {expires.isoformat()}. The weekly organic agent cannot run until you replace it."
    elif days_left == 0:
        subject = f"[Action] The Cursor API key for the {site_name} organic agent expires today"
        status = "The key expires today. The weekly organic agent stops working after this."
    else:
        unit = "day" if days_left == 1 else "days"
        subject = f"[Action] The Cursor API key for the {site_name} organic agent expires in {days_left} {unit}"
        status = f"The key expires on {expires.isoformat()}."
    steps = [
        "Create a new key at https://cursor.com/dashboard/api.",
        f"Store it as the repository secret CURSOR_API_KEY: {secrets_url}",
        "Set the repository variable CURSOR_KEY_CREATED to today's date (YYYY-MM-DD). This stops these reminders.",
    ]
    text = status + "\n\n" + "\n".join(f"{index}. {step}" for index, step in enumerate(steps, 1)) + "\n"
    items = "".join(f"<li style='margin:0 0 8px 0;'>{_linkify(step)}</li>" for step in steps)
    html_body = _layout(
        subject=subject,
        title=site_name,
        subtitle="Cursor API key",
        preheader=status,
        content=_card(html.escape(status), accent=WARN) + _card(f"<ol style='{LIST_STYLE}'>{items}</ol>"),
    )
    return subject, html_body, text


def run_key_expiry(*, site: dict[str, Any], dry_run: bool, api_key: str | None, to: str | None, today: dt.date | None = None) -> int:
    created_raw = os.environ.get("CURSOR_KEY_CREATED", "").strip()
    if not created_raw:
        print("CURSOR_KEY_CREATED is not set. No key reminder.")
        return 0
    try:
        created = dt.date.fromisoformat(created_raw)
    except ValueError as error:
        raise NotifyError(f"CURSOR_KEY_CREATED must be YYYY-MM-DD, got {created_raw!r}") from error
    today = today or dt.datetime.now(dt.timezone.utc).date()
    days_left = key_days_left(created, today)
    print(f"Cursor API key: {days_left} days left.")
    if not should_send_key_reminder(days_left):
        return 0
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    subject, html_body, text_body = build_key_expiry_email(
        site_name=str(site["name"]),
        days_left=days_left,
        expires=created + dt.timedelta(days=KEY_LIFETIME_DAYS),
        secrets_url=f"https://github.com/{repo}/settings/secrets/actions",
    )
    if dry_run:
        print(subject)
        print(text_body)
        return 0
    if not api_key or not to:
        raise NotifyError("RESEND_API_KEY and ORGANIC_EMAIL_TO are required to send.")
    send_email(subject, html_body, text_body, api_key=api_key, to=to, sender=sender_for(site))
    print("Key expiry reminder sent.")
    return 0


def run_test_email(
    *,
    site: dict[str, Any],
    dry_run: bool,
    api_key: str | None,
    to: str | None,
    slack_webhook: str | None = None,
    post: PostCallable | None = None,
) -> int:
    """Send (or print) one sample email so the Resend setup can be verified end to end."""
    subject, html_body, text_body = build_summary_email(
        site_name=str(site["name"]),
        status="quiet",
        report_week="test",
        email_summary="- This is a test of the organic growth email. Nothing was changed.",
        needs_you=["Nothing needs you. This is only a test."],
        headline={},
        link=f"https://{urlparse(str(site['base_url'])).netloc}/",
    )
    subject = f"[Test] {subject}"
    slack_payload = build_slack_summary(
        site_name=f"[Test] {site['name']}",
        status="quiet",
        report_week="test",
        email_summary="- This is a test of the organic growth message. Nothing was changed.",
        needs_you=[],
        headline={},
        link=f"https://{urlparse(str(site['base_url'])).netloc}/",
    )
    if dry_run:
        print(subject)
        print(text_body)
        if slack_webhook:
            print(json.dumps(slack_payload, indent=2))
        return 0
    if slack_webhook:
        send_slack(slack_webhook, slack_payload, post=post)
        print("Test Slack message sent.")
    if not api_key or not to:
        if slack_webhook:
            return 0
        raise NotifyError("RESEND_API_KEY and ORGANIC_EMAIL_TO are required to send.")
    send_email(subject, html_body, text_body, api_key=api_key, to=to, sender=sender_for(site))
    print("Test email sent.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=organic_config.default_root())
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--dry-run", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True)
    summary = subparsers.add_parser("summary", parents=[common], help="Email the result of a weekly run")
    summary.add_argument("--status", required=True, choices=sorted(STATUS_STYLE))
    summary.add_argument("--body-file", type=Path, required=True)
    summary.add_argument("--link", required=True)
    summary.add_argument("--run-url", default=None)
    summary.add_argument("--reason", default=None)
    summary.add_argument("--article-file", type=Path, default=None, help="result.json of the article writer")
    subparsers.add_parser("key-expiry", parents=[common], help="Remind before the Cursor API key expires")
    subparsers.add_parser("test-email", parents=[common], help="Send one sample email")
    args = parser.parse_args(argv)

    api_key = os.environ.get("RESEND_API_KEY", "")
    to = os.environ.get("ORGANIC_EMAIL_TO", "")
    slack_webhook = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    default_branch = os.environ.get("DEFAULT_BRANCH", "") or "main"
    report_url = (
        f"https://github.com/{repository}/blob/{default_branch}/{organic_config.ORGANIC_DIR}/reports/latest.md" if repository else None
    )
    try:
        site = organic_config.load_site_config(args.root / organic_config.SITE_FILE)
        if args.command == "summary":
            articles = organic_article.digest_blocks(
                organic_article.read_log(organic_article.log_path(args.root)),
                organic_article.read_json(args.article_file) if args.article_file else None,
                os.environ.get("ARTICLE_RESULT", ""),
                str(site["base_url"]),
                organic_article.today_utc(),
            )
            return run_summary(
                articles=articles,
                status=args.status,
                body_file=args.body_file,
                link=args.link,
                run_url=args.run_url,
                reason=args.reason,
                dry_run=args.dry_run,
                api_key=api_key,
                to=to,
                site=site,
                latest_path=args.root / LATEST_JSON_PATH,
                slack_webhook=slack_webhook,
                report_url=report_url,
            )
        if args.command == "key-expiry":
            return run_key_expiry(site=site, dry_run=args.dry_run, api_key=api_key, to=to)
        return run_test_email(site=site, dry_run=args.dry_run, api_key=api_key, to=to, slack_webhook=slack_webhook)
    except (NotifyError, organic_config.ConfigError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
