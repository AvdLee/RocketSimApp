#!/usr/bin/env python3
"""Conversion section of the weekly organic report.

Goal: optimise for business conversions (registration -> verified -> Virtuagym connected ->
activated gym), not for traffic. Sources:

- Plausible (custom events from the site and from the app, same Plausible site).
- Optional internal KPIs from the app: `GET {app_url}/api/admin/kpis?from=..&to=..` with
  `Authorization: Bearer $ADMIN_API_TOKEN`. Authoritative for registrations, verified, connected
  and activated ("activated gym" = milestone `first_intervention`). Skipped when the token is unset.

Everything here takes injected clients and fetchers so tests never touch the network. Thresholds
live in `thresholds.json` under `conversion`. Evidence below the thresholds is classified
`insufficient` and must not be used to draw conclusions.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import ssl
import statistics
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import organic_config  # noqa: E402

USER_AGENT = "OrganicLoopConversion/1.0"
KPI_PATH = "/api/admin/kpis"

DEFAULT_THRESHOLDS: dict[str, Any] = {
    # Visitors a row needs before any rate for it may be interpreted.
    "min_visitors_for_conclusion": 100,
    # Registrations a row needs before registration-to-activation rates or topic quality may be interpreted.
    "min_registrations_for_conclusion": 10,
    # A page is "poor" when its registration (or CTA click) rate is below this share of the site median.
    "poor_conversion_ratio": 0.5,
    # Activated gyms a topic needs before it counts as an "attracts gyms that activate" conclusion.
    "min_activated_for_topic": 2,
    # Experiment monitoring: days of data after the merge before a before/after comparison is made.
    "min_days_after_change": 28,
    # Window length for both the before and the after window of an experiment.
    "experiment_window_days": 28,
    # Relative change in registration rate that counts as up or down (0.25 = 25%).
    "experiment_change_ratio": 0.25,
}

DEFAULT_GOALS: list[dict[str, Any]] = [
    {"key": "registrations", "label": "Registrations", "goal": "Registration Completed", "primary": True},
    {"key": "cta", "label": "CTA clicks", "goal": "Signup CTA Click"},
    {"key": "verified", "label": "Verified", "goal": "Email Verified"},
    {"key": "connected", "label": "Connected", "goal": "Virtuagym Connection Succeeded", "internal": "connected"},
    {"key": "activated", "label": "Activated gyms", "goal": None, "internal": "activated"},
]

DIMENSIONS = ("landing", "article", "source", "campaign", "language", "device")

# How each dimension is read from Plausible. `visitors`: dimension for the visitor denominator.
# `goal`: dimension for app events (props sent with the event). `cta`: dimension for CTA clicks.
DIMENSION_SPECS: dict[str, dict[str, str]] = {
    "landing": {"visitors": "event:page", "goal": "event:props:landing", "cta": "event:page"},
    "article": {"visitors": "event:page", "goal": "event:props:article", "cta": "event:page"},
    "source": {"visitors": "visit:source", "goal": "event:props:source", "cta": "visit:source"},
    "campaign": {"visitors": "visit:utm_campaign", "goal": "event:props:campaign", "cta": "visit:utm_campaign"},
    "language": {"visitors": "event:page", "goal": "event:props:lang", "cta": "event:props:lang"},
    "device": {"visitors": "visit:device", "goal": "event:props:device", "cta": "visit:device"},
}

# Internal KPI response arrays per dimension and the field that holds the key.
INTERNAL_ARRAYS = {
    "landing": ("byLanding", "landing"),
    "article": ("byArticle", "article"),
    "language": ("byLanguage", "language"),
    "device": ("byDevice", "device"),
}

METRIC_FIELDS = ("visitors", "cta_clicks", "registrations", "verified", "connected", "activated")
NONE_KEYS = {"", "(none)", "none", "null", "undefined"}


class ConversionError(RuntimeError):
    """Raised for a failed conversion data request. Messages never contain secrets."""


# --------------------------------------------------------------------------------------
# Thresholds, keys
# --------------------------------------------------------------------------------------


def conversion_thresholds(thresholds: dict[str, Any] | None) -> dict[str, Any]:
    merged = dict(DEFAULT_THRESHOLDS)
    merged.update((thresholds or {}).get("conversion", {}) or {})
    return merged


def normalise_path(value: str) -> str:
    """`https://x/nl/blog/a/?utm=1` -> `/nl/blog/a/`. Returns "" for empty values."""
    text = str(value or "").strip().strip("`")
    if not text:
        return ""
    parsed = urllib.parse.urlparse(text)
    path = parsed.path if (parsed.scheme or parsed.netloc or text.startswith("/")) else "/" + text
    path = path or "/"
    if not path.startswith("/"):
        path = "/" + path
    if not path.endswith("/") and "." not in path.rsplit("/", 1)[-1]:
        path += "/"
    return path.lower()


def article_slug(value: str) -> str:
    """Last path segment without extension: `/nl/blog/x-y/` -> `x-y`, `x-y.md` -> `x-y`."""
    text = urllib.parse.urlparse(str(value or "").strip()).path or str(value or "").strip()
    parts = [part for part in text.split("/") if part]
    if not parts:
        return ""
    slug = parts[-1].lower()
    return slug[:-3] if slug.endswith(".md") else slug


def is_article_path(path: str) -> bool:
    parts = [part for part in normalise_path(path).split("/") if part]
    if parts and parts[0] in ("nl", "en"):
        parts = parts[1:]
    return len(parts) >= 2 and parts[0] == "blog"


def language_of_path(path: str) -> str:
    return "nl" if normalise_path(path).startswith("/nl/") or normalise_path(path) == "/nl/" else "en"


def normalise_key(dimension: str, value: Any) -> str:
    text = str(value if value is not None else "").strip()
    if text.casefold() in NONE_KEYS:
        return ""
    if dimension == "landing":
        return normalise_path(text)
    if dimension == "article":
        return article_slug(text)
    return text.casefold()


# --------------------------------------------------------------------------------------
# Visit-to-goal KPIs from `conversion.kpis` in site.json (normalised by organic_config)
# --------------------------------------------------------------------------------------


def resolve_goal_names(terms: list[str], available: list[str], *, legacy: bool) -> tuple[list[str], list[str]]:
    """Map KPI goal terms to Plausible goal names: (found names, terms with no goal).

    A term matches a goal name exactly (ignoring case). Only for the legacy single-term form a term
    with no exact match may also match a goal name that contains it, and only when exactly one
    does: "newsletter" also matches the impression events, and counting those read 50% for SwiftLee.
    Terms with no goal are left out of the Plausible filter (it rejects unknown goals).
    """
    folded = {name.casefold(): name for name in available}
    found: list[str] = []
    missing: list[str] = []
    for term in terms:
        key = term.strip().casefold()
        name = folded.get(key)
        if name is None and legacy and key:
            partial = [candidate for candidate in available if key in candidate.casefold()]
            name = partial[0] if len(partial) == 1 else None
        if name is None:
            missing.append(term)
        elif name not in found:
            found.append(name)
    return found, missing


def page_path_variants(paths: list[str]) -> list[str]:
    """`/purchased` -> `/purchased`, `/purchased/`: Plausible matches `event:page` exactly."""
    variants: list[str] = []
    for path in paths:
        bare = path.rstrip("/") or "/"
        for candidate in (bare, bare + "/" if bare != "/" else bare):
            if candidate not in variants:
                variants.append(candidate)
    return variants


def kpi_filter(goal_names: list[str], page_paths: list[str]) -> list[Any] | None:
    """Plausible filter for "visitor reached the goal": any of the goals, or a visit to any of the pages."""
    goal = ["is", "event:goal", list(goal_names)] if goal_names else None
    page = ["is", "event:page", page_path_variants(page_paths)] if page_paths else None
    if goal and page:
        return ["or", [goal, page]]
    return goal or page


def kpi_visitors(client: Any, site_id: str, date_range: list[str], kpi_filter_value: list[Any], extra_filters: list[Any] | None = None) -> int:
    """Unique visitors in the window who reached the goal. Raises on a failed request."""
    body = {
        "site_id": site_id,
        "metrics": ["visitors"],
        "date_range": date_range,
        "filters": [*(extra_filters or []), kpi_filter_value],
    }
    results = client.query(body).get("results") or []
    metrics = (results[0].get("metrics") or [0]) if results else [0]
    return int(metrics[0] or 0)


# --------------------------------------------------------------------------------------
# Rows
# --------------------------------------------------------------------------------------


def _new_row(key: str) -> dict[str, Any]:
    row: dict[str, Any] = {field: None for field in METRIC_FIELDS}
    row["key"] = key
    return row


def _add(rows: dict[str, dict[str, Any]], key: str, field: str, value: int | float | None) -> None:
    if not key or value is None:
        return
    row = rows.setdefault(key, _new_row(key))
    row[field] = (row[field] or 0) + int(value)


def _set_internal(rows: dict[str, dict[str, Any]], key: str, item: dict[str, Any]) -> None:
    if not key:
        return
    row = rows.setdefault(key, _new_row(key))
    for field in ("registrations", "verified", "connected", "activated"):
        value = item.get(field)
        if isinstance(value, (int, float)):
            row[field] = (row[field] if row.get("_internal") else 0) + int(value)
    row["_internal"] = True


def _query_rows(
    client: Any,
    site_id: str,
    date_range: list[str],
    dimension: str,
    metric: str,
    goal: str | None,
    warnings: list[str],
) -> list[tuple[str, int]]:
    body: dict[str, Any] = {
        "site_id": site_id,
        "metrics": [metric],
        "date_range": date_range,
        "dimensions": [dimension],
    }
    if goal:
        body["filters"] = [["is", "event:goal", [goal]]]
    try:
        payload = client.query(body)
    except Exception as error:  # noqa: BLE001 - one failed breakdown must not hide the others
        label = f"{goal or 'pageviews'} by {dimension}"
        warnings.append(f"Plausible query failed for {label}: {str(error)[:80]}")
        return []
    result: list[tuple[str, int]] = []
    for item in payload.get("results", []) or []:
        dims = item.get("dimensions") or []
        metrics = item.get("metrics") or []
        if not dims or not metrics:
            continue
        try:
            result.append((str(dims[0]), int(metrics[0] or 0)))
        except (TypeError, ValueError):
            continue
    return result


def _total(client: Any, site_id: str, date_range: list[str], metric: str, goal: str | None, warnings: list[str]) -> int | None:
    body: dict[str, Any] = {"site_id": site_id, "metrics": [metric], "date_range": date_range}
    if goal:
        body["filters"] = [["is", "event:goal", [goal]]]
    try:
        payload = client.query(body)
    except Exception as error:  # noqa: BLE001
        warnings.append(f"Plausible total failed for {goal or 'visitors'}: {str(error)[:80]}")
        return None
    results = payload.get("results") or []
    if not results:
        return 0
    metrics = results[0].get("metrics") or [0]
    try:
        return int(metrics[0] or 0)
    except (TypeError, ValueError):
        return 0


def goal_names(goals: list[dict[str, Any]]) -> dict[str, str]:
    """Map a metric key (`cta`, `registrations`, ...) to its Plausible goal name."""
    return {str(goal["key"]): str(goal["goal"]) for goal in goals if goal.get("goal")}


def collect_plausible_rows(
    client: Any,
    site_id: str,
    date_range: list[str],
    goals: list[dict[str, Any]],
    warnings: list[str],
) -> dict[str, dict[str, dict[str, Any]]]:
    names = goal_names(goals)
    tables: dict[str, dict[str, dict[str, Any]]] = {dimension: {} for dimension in DIMENSIONS}
    for dimension in DIMENSIONS:
        spec = DIMENSION_SPECS[dimension]
        rows = tables[dimension]
        for raw, visitors in _query_rows(client, site_id, date_range, spec["visitors"], "visitors", None, warnings):
            if dimension == "language":
                _add(rows, language_of_path(raw), "visitors", visitors)
            elif dimension == "article":
                if is_article_path(raw):
                    _add(rows, normalise_key("article", raw), "visitors", visitors)
            else:
                _add(rows, normalise_key(dimension, raw), "visitors", visitors)
        for key, field in (("cta", "cta_clicks"), ("registrations", "registrations"), ("verified", "verified"), ("connected", "connected")):
            goal = names.get(key)
            if not goal:
                continue
            if key == "cta":
                query_dim, metric = spec["cta"], "events"
            else:
                query_dim, metric = spec["goal"], "visitors"
            for raw, value in _query_rows(client, site_id, date_range, query_dim, metric, goal, warnings):
                if key == "cta" and dimension == "article":
                    if not is_article_path(raw):
                        continue
                    _add(rows, normalise_key("article", raw), field, value)
                elif key == "cta" and dimension == "language":
                    _add(rows, normalise_key("language", raw), field, value)
                else:
                    _add(rows, normalise_key(dimension, raw), field, value)
    return tables


def collect_internal_rows(kpis: dict[str, Any], tables: dict[str, dict[str, dict[str, Any]]]) -> None:
    """Overlay authoritative internal numbers on the Plausible rows (mutates `tables`)."""
    acquisition = kpis.get("acquisition") or {}
    for dimension, (array_name, field) in INTERNAL_ARRAYS.items():
        for item in acquisition.get(array_name, []) or []:
            if isinstance(item, dict):
                key = normalise_key(dimension, item.get(field))
                if key:
                    _set_internal(tables[dimension], key, item)
    for item in acquisition.get("bySource", []) or []:
        if not isinstance(item, dict):
            continue
        source = normalise_key("source", item.get("source"))
        if source:
            _set_internal(tables["source"], source, item)
        campaign = normalise_key("campaign", item.get("campaign"))
        if campaign:
            _set_internal(tables["campaign"], campaign, item)


# --------------------------------------------------------------------------------------
# Evidence, flags
# --------------------------------------------------------------------------------------


def classify_evidence(row: dict[str, Any], th: dict[str, Any]) -> str:
    """`insufficient`: do not conclude anything. `limited`: rates up to registration may be read,
    but not activation quality. `sufficient`: conclusions allowed."""
    visitors = row.get("visitors")
    if visitors is None or visitors < th["min_visitors_for_conclusion"]:
        return "insufficient"
    if (row.get("registrations") or 0) < th["min_registrations_for_conclusion"]:
        return "limited"
    return "sufficient"


def _rate(numerator: int | None, denominator: int | None) -> float | None:
    if not denominator or numerator is None:
        return None
    return numerator / denominator


def finalise_rows(rows: dict[str, dict[str, Any]], th: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for row in rows.values():
        row = {k: v for k, v in row.items() if not k.startswith("_")}
        row["cta_rate"] = _rate(row.get("cta_clicks"), row.get("visitors"))
        row["registration_rate"] = _rate(row.get("registrations"), row.get("visitors"))
        row["activation_rate"] = _rate(row.get("activated"), row.get("registrations"))
        row["evidence"] = classify_evidence(row, th)
        result.append(row)
    # Qualified outcomes first, traffic last.
    result.sort(
        key=lambda r: (r.get("activated") or 0, r.get("connected") or 0, r.get("registrations") or 0, r.get("visitors") or 0),
        reverse=True,
    )
    return result


def find_poor_pages(
    tables: dict[str, list[dict[str, Any]]],
    th: dict[str, Any],
    site_totals: dict[str, int | None],
) -> dict[str, Any]:
    """Pages with enough traffic whose rates are poor relative to the site median.

    The median is taken over landing rows with enough visitors. With fewer than 3 such rows the
    site-wide rate is used. When the reference rate is zero nothing is flagged (no reference).
    """
    flags: list[dict[str, Any]] = []
    reference: dict[str, Any] = {}
    min_visitors = th["min_visitors_for_conclusion"]
    eligible = [r for r in tables.get("landing", []) if (r.get("visitors") or 0) >= min_visitors]
    for kind, rate_key, field in (("registration", "registration_rate", "registrations"), ("cta", "cta_rate", "cta_clicks")):
        rates = [r[rate_key] for r in eligible if r.get(rate_key) is not None]
        if len(rates) >= 3:
            median, basis = statistics.median(rates), "median of landing pages"
        else:
            median, basis = _rate(site_totals.get(field), site_totals.get("visitors")), "site-wide rate (fewer than 3 landing pages with enough visitors)"
        reference[kind] = {"rate": median, "basis": basis}
        if not median:
            continue
        for dimension in ("landing", "article", "source", "campaign", "language", "device"):
            for row in tables.get(dimension, []):
                if (row.get("visitors") or 0) < min_visitors or row.get(rate_key) is None:
                    continue
                ratio = row[rate_key] / median
                if ratio < th["poor_conversion_ratio"]:
                    flags.append(
                        {
                            "kind": kind,
                            "dimension": dimension,
                            "key": row["key"],
                            "visitors": row["visitors"],
                            "rate": row[rate_key],
                            "reference_rate": median,
                            "ratio": ratio,
                            "evidence": row["evidence"],
                        }
                    )
    flags.sort(key=lambda f: f["visitors"], reverse=True)
    return {"flags": flags, "reference": reference}


def topics_attracting_gyms(tables: dict[str, list[dict[str, Any]]], th: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for dimension in ("article", "landing"):
        for row in tables.get(dimension, []):
            if (row.get("activated") or 0) > 0 or (row.get("connected") or 0) > 0:
                activated = row.get("activated") or 0
                conclusion = (
                    activated >= th["min_activated_for_topic"]
                    and (row.get("registrations") or 0) >= th["min_registrations_for_conclusion"]
                )
                result.append(
                    {
                        "dimension": dimension,
                        "key": row["key"],
                        "registrations": row.get("registrations"),
                        "connected": row.get("connected"),
                        "activated": row.get("activated"),
                        "conclusion": conclusion,
                    }
                )
    result.sort(key=lambda r: (r["activated"] or 0, r["connected"] or 0, r["registrations"] or 0), reverse=True)
    return result


# --------------------------------------------------------------------------------------
# Internal KPI endpoint
# --------------------------------------------------------------------------------------


def fetch_internal_kpis(
    app_url: str,
    token: str,
    start: str,
    end: str,
    *,
    timeout: float = 30.0,
    opener: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Authenticated aggregates from the app. Never logs or returns the token."""
    base = str(app_url or "").rstrip("/")
    if not base.startswith("https://"):
        raise ConversionError("app_url must be an https URL")
    query = urllib.parse.urlencode({"from": start, "to": end})
    request = urllib.request.Request(
        f"{base}{KPI_PATH}?{query}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json", "User-Agent": USER_AGENT},
        method="GET",
    )
    open_url = opener or (lambda req, timeout: urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()))
    try:
        with open_url(request, timeout=timeout) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        raise ConversionError(f"KPI endpoint answered HTTP {error.code}") from error
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise ConversionError("KPI endpoint request failed") from error
    if not isinstance(data, dict) or not isinstance(data.get("acquisition"), dict) or not isinstance(data.get("totals"), dict):
        raise ConversionError("KPI endpoint returned an unexpected shape")
    return data


def default_kpi_fetcher(app_url: str, environ: dict[str, str] | None = None) -> Callable[[str, str], dict[str, Any]] | None:
    token = (environ if environ is not None else os.environ).get("ADMIN_API_TOKEN", "").strip()
    if not token or not app_url:
        return None
    return lambda start, end: fetch_internal_kpis(app_url, token, start, end)


# --------------------------------------------------------------------------------------
# Section
# --------------------------------------------------------------------------------------


def build_conversion_section(
    client: Any,
    *,
    site_id: str,
    date_range: list[str],
    goals: list[dict[str, Any]] | None,
    thresholds: dict[str, Any] | None,
    kpi_fetcher: Callable[[str, str], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    th = conversion_thresholds(thresholds)
    goals = goals or DEFAULT_GOALS
    warnings: list[str] = []
    tables = collect_plausible_rows(client, site_id, date_range, goals, warnings)
    names = goal_names(goals)

    site_totals: dict[str, int | None] = {"visitors": _total(client, site_id, date_range, "visitors", None, warnings)}
    for key, field, metric in (("cta", "cta_clicks", "events"), ("registrations", "registrations", "visitors"), ("verified", "verified", "visitors"), ("connected", "connected", "visitors")):
        site_totals[field] = _total(client, site_id, date_range, metric, names[key], warnings) if key in names else None

    internal: dict[str, Any] = {"status": "unavailable", "reason": "ADMIN_API_TOKEN is not set"}
    if kpi_fetcher is not None:
        try:
            kpis = kpi_fetcher(date_range[0], date_range[1])
            collect_internal_rows(kpis, tables)
            totals = kpis.get("totals") or {}
            internal = {
                "status": "ok",
                "definitions_version": kpis.get("definitionsVersion"),
                "window": kpis.get("window"),
                "totals": totals,
                "min_sample_note": kpis.get("minSampleNote"),
            }
            # Internal numbers are authoritative for the site totals too.
            for field in ("registrations", "verified", "connected"):
                if isinstance(totals.get(field), (int, float)):
                    site_totals[field] = int(totals[field])
            if isinstance(totals.get("firstIntervention"), (int, float)):
                site_totals["activated"] = int(totals["firstIntervention"])
        except Exception as error:  # noqa: BLE001
            internal = {"status": "unavailable", "reason": str(error)[:120] or "request failed"}

    final = {dimension: finalise_rows(rows, th) for dimension, rows in tables.items()}
    poor = find_poor_pages(final, th, site_totals)
    topics = topics_attracting_gyms(final, th)
    return {
        "status": "ok",
        "window": date_range,
        "thresholds": {k: th[k] for k in ("min_visitors_for_conclusion", "min_registrations_for_conclusion", "poor_conversion_ratio", "min_activated_for_topic")},
        "goals": [{"key": g["key"], "label": g.get("label"), "goal": g.get("goal"), "primary": bool(g.get("primary"))} for g in goals],
        "internal": internal,
        "totals": site_totals,
        "tables": final,
        "poor_pages": poor["flags"],
        "reference_rates": poor["reference"],
        "topics": topics,
        "warnings": warnings,
    }


# --------------------------------------------------------------------------------------
# Experiments: before / after for merged changes
# --------------------------------------------------------------------------------------

EXPERIMENT_COLUMNS = {
    "date": "date",
    "page": "page",
    "change": "change",
    "hypothesis": "hypothesis",
    "primary kpi": "primary_kpi",
    "baseline (28 days)": "baseline",
    "baseline conversions": "baseline_conversions",
    "check on": "check_on",
    "outcome": "outcome",
}


def parse_experiments(markdown: str) -> list[dict[str, str]]:
    """Rows of the first experiments table, keyed by normalised header. Old tables without the
    conversion columns parse too (the new fields are simply empty)."""
    rows: list[dict[str, str]] = []
    header: list[str] | None = None
    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            if header and rows:
                break
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if header is None:
            if cells and cells[0].casefold() == "date":
                header = [EXPERIMENT_COLUMNS.get(cell.casefold(), cell.casefold()) for cell in cells]
            continue
        if all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells if cell):
            continue
        row = {name: (cells[i] if i < len(cells) else "") for i, name in enumerate(header)}
        if any(row.values()):
            rows.append(row)
    return rows


def experiment_page_path(page_cell: str) -> str:
    match = re.search(r"https?://[^\s|)\]`]+|/[^\s|,;)\]`]*", page_cell or "")
    return normalise_path(match.group(0)) if match else ""


def git_merge_date(root: Path, experiment_date: dt.date) -> dt.date | None:
    """Date the run's pull request landed on the checked-out branch, or None when it did not.

    Looks for the squash commit `Organic <ISO week>: ...` (or a merge commit of branch
    `<branch prefix>/<ISO week>`). The notes-only commit `Organic <week>: log` is not a site change.
    Needs full history (the workflow checks out with fetch-depth 0).
    """
    year, week, _ = experiment_date.isocalendar()
    label = f"{year}-W{week:02d}"
    try:
        out = subprocess.run(
            ["git", "log", "--format=%cI%x09%s", "-n", "600", "--", organic_config.ORGANIC_DIR],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        ).stdout
    except OSError:
        return None
    dates: list[dt.date] = []
    for line in out.splitlines():
        stamp, _, subject = line.partition("\t")
        if subject.startswith(f"Organic {label}:") and not re.search(r":\s*log\b", subject):
            pass
        elif f"{organic_config.BRANCH_PREFIX}/{label}" in subject:
            pass
        else:
            continue
        try:
            dates.append(dt.datetime.fromisoformat(stamp).astimezone(dt.timezone.utc).date())
        except ValueError:
            continue
    return min(dates) if dates else None


def window_metrics(
    client: Any,
    site_id: str,
    path: str,
    start: dt.date,
    end: dt.date,
    goals: list[dict[str, Any]],
    kpi_fetcher: Callable[[str, str], dict[str, Any]] | None,
) -> dict[str, Any]:
    """Page-level metrics for one window: visitors, CTA clicks, registrations, connected, activated."""
    names = goal_names(goals)
    date_range = [start.isoformat(), end.isoformat()]
    warnings: list[str] = []

    def count(metric: str, goal: str | None, prop: str | None) -> int | None:
        body: dict[str, Any] = {"site_id": site_id, "metrics": [metric], "date_range": date_range}
        filters: list[Any] = []
        if goal:
            filters.append(["is", "event:goal", [goal]])
        filters.append(["is", prop or "event:page", [path]])
        body["filters"] = filters
        try:
            results = client.query(body).get("results") or []
        except Exception as error:  # noqa: BLE001
            warnings.append(str(error)[:80])
            return None
        return int((results[0].get("metrics") or [0])[0] or 0) if results else 0

    metrics: dict[str, Any] = {
        "window": date_range,
        "visitors": count("visitors", None, None),
        "cta_clicks": count("events", names["cta"], None) if "cta" in names else None,
        "registrations": count("visitors", names["registrations"], "event:props:landing") if "registrations" in names else None,
        "connected": count("visitors", names["connected"], "event:props:landing") if "connected" in names else None,
        "activated": None,
    }
    if kpi_fetcher is not None:
        try:
            kpis = kpi_fetcher(date_range[0], date_range[1])
            for item in (kpis.get("acquisition") or {}).get("byLanding", []) or []:
                if isinstance(item, dict) and normalise_path(item.get("landing", "")) == path:
                    for field in ("registrations", "connected", "activated"):
                        if isinstance(item.get(field), (int, float)):
                            metrics[field] = int(item[field])
                    break
            else:
                metrics["activated"] = 0
        except Exception as error:  # noqa: BLE001
            warnings.append(str(error)[:80])
    metrics["warnings"] = warnings
    return metrics


def monitor_experiments(
    experiments_markdown: str,
    *,
    today: dt.date,
    thresholds: dict[str, Any] | None,
    merge_lookup: Callable[[dt.date], dt.date | None],
    metrics_fetcher: Callable[[str, dt.date, dt.date], dict[str, Any]],
) -> list[dict[str, Any]]:
    """Compare conversion before and after for pending experiments that are merged and live.

    A row is only compared when the pull request is on the default branch (`merge_lookup`) and
    the after window (starting the day after the merge) is complete. Otherwise it gets a status
    that says why, and nothing is compared.
    """
    th = conversion_thresholds(thresholds)
    days = int(th["experiment_window_days"])
    last_data_day = today - dt.timedelta(days=1)
    results: list[dict[str, Any]] = []
    for row in parse_experiments(experiments_markdown):
        if not row.get("outcome", "").casefold().startswith("pending"):
            continue
        entry: dict[str, Any] = {
            "date": row.get("date", ""),
            "page": row.get("page", ""),
            "change": row.get("change", ""),
            "primary_kpi": row.get("primary_kpi", "") or "registration rate",
            "baseline_conversions": row.get("baseline_conversions", ""),
        }
        path = experiment_page_path(row.get("page", ""))
        entry["path"] = path
        try:
            run_date = dt.date.fromisoformat(row.get("date", "")[:10])
        except ValueError:
            entry["status"] = "invalid_date"
            results.append(entry)
            continue
        if not path:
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
        entry["merged_on"] = merged.isoformat()
        after_start = merged + dt.timedelta(days=1)
        after_end = after_start + dt.timedelta(days=days - 1)
        if last_data_day < after_end or (last_data_day - merged).days < int(th["min_days_after_change"]):
            entry["status"] = "too_early"
            entry["comparable_from"] = (after_end + dt.timedelta(days=1)).isoformat()
            results.append(entry)
            continue
        before = metrics_fetcher(path, merged - dt.timedelta(days=days), merged - dt.timedelta(days=1))
        after = metrics_fetcher(path, after_start, after_end)
        for window in (before, after):
            window["registration_rate"] = _rate(window.get("registrations"), window.get("visitors"))
            window["cta_rate"] = _rate(window.get("cta_clicks"), window.get("visitors"))
            window["evidence"] = classify_evidence(window, th)
        entry["before"], entry["after"] = before, after
        if "insufficient" in (before["evidence"], after["evidence"]):
            entry["status"] = "inconclusive"
            entry["note"] = "Insufficient evidence in at least one window: do not draw conclusions."
        else:
            b, a = before["registration_rate"] or 0.0, after["registration_rate"] or 0.0
            if "limited" in (before["evidence"], after["evidence"]):
                entry["status"] = "inconclusive"
                entry["note"] = "Too few registrations in at least one window: rates are directional only, do not conclude."
            elif b == 0:
                entry["status"] = "inconclusive"
                entry["note"] = "No registration rate in the before window to compare against."
            else:
                change = a / b - 1
                entry["change_ratio"] = change
                limit = float(th["experiment_change_ratio"])
                entry["status"] = "up" if change >= limit else "down" if change <= -limit else "flat"
        results.append(entry)
    return results


# --------------------------------------------------------------------------------------
# Findings and Markdown
# --------------------------------------------------------------------------------------


def _pct(value: float | None) -> str:
    return "-" if value is None else f"{value * 100:.1f}%"


def _num(value: Any) -> str:
    return "-" if value is None else str(value)


def build_conversion_findings(section: dict[str, Any], experiments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []

    def add(finding_id: str, severity: str, title: str, detail: str, url: str | None = None) -> None:
        findings.append({"id": finding_id, "severity": severity, "title": title, "detail": detail, "url": url})

    if section.get("status") == "ok":
        th = section["thresholds"]
        totals = section.get("totals", {})
        visitors = totals.get("visitors") or 0
        if visitors < th["min_visitors_for_conclusion"] or (totals.get("registrations") or 0) < th["min_registrations_for_conclusion"]:
            add(
                "conversion_insufficient_evidence",
                "info",
                "Conversion evidence is insufficient site-wide",
                f"{visitors} visitors and {_num(totals.get('registrations'))} registrations in the window (need {th['min_visitors_for_conclusion']} visitors and {th['min_registrations_for_conclusion']} registrations). Draw no conclusions about pages, titles or topics. Do not retitle. Content, structure and CTA clarity work are still allowed.",
            )
        for flag in section.get("poor_pages", []):
            url = flag["key"] if flag["dimension"] == "landing" else None
            add(
                f"poor_{flag['kind']}_{flag['dimension']}",
                "attention",
                f"Low {flag['kind']} rate on {flag['dimension']} {flag['key']}",
                f"{flag['visitors']} visitors, rate {_pct(flag['rate'])} against {_pct(flag['reference_rate'])} reference (ratio {flag['ratio']:.2f}, evidence {flag['evidence']}).",
                url,
            )
    for item in experiments:
        if item["status"] in ("up", "down", "flat"):
            add(
                "experiment_conversion",
                "info",
                f"Experiment from {item['date']} on {item['page']}: registration rate {item['status']}",
                f"Change {_pct(item.get('change_ratio'))} relative, after merge on {item.get('merged_on')}.",
            )
    return findings


def render_conversion_markdown(section: dict[str, Any], experiments: list[dict[str, Any]] | None = None) -> list[str]:
    lines: list[str] = ["## Conversion (registration to activated gym)", ""]
    if section.get("status") != "ok":
        lines.extend([f"Unavailable: {section.get('reason', 'unknown')}", ""])
        return lines
    th = section["thresholds"]
    window = section["window"]
    lines.append(f"Window: {window[0]} to {window[1]}. Priority order: activated gyms, then connected, then registrations, then visitors. Traffic alone is not a goal.")
    lines.append(
        f"Evidence rule: below {th['min_visitors_for_conclusion']} visitors a row is `insufficient`, below {th['min_registrations_for_conclusion']} registrations it is `limited` (no activation conclusions). Do not draw conclusions from `insufficient` rows."
    )
    internal = section["internal"]
    if internal.get("status") == "ok":
        lines.append(f"Internal KPIs: ok (definitions {internal.get('definitions_version')}). {internal.get('min_sample_note') or ''}".rstrip())
    else:
        lines.append(f"Internal KPIs unavailable: {internal.get('reason')}. Activated gyms are unknown this week, do not infer them.")
    totals = section["totals"]
    lines.extend(
        [
            "",
            "| Visitors | CTA clicks | Registrations | Verified | Connected | Activated |",
            "| ---: | ---: | ---: | ---: | ---: | ---: |",
            "| " + " | ".join(_num(totals.get(f)) for f in METRIC_FIELDS) + " |",
            "",
        ]
    )
    if (totals.get("visitors") or 0) < th["min_visitors_for_conclusion"] or (totals.get("registrations") or 0) < th["min_registrations_for_conclusion"]:
        lines.extend(["**Evidence: insufficient.** Site-wide volume is below the thresholds. Make no conclusions and no ranking or title changes from this section.", ""])

    titles = {"landing": "Landing pages", "article": "Blog articles", "source": "Sources", "campaign": "Campaigns", "language": "Languages", "device": "Devices"}
    for dimension in DIMENSIONS:
        rows = section["tables"].get(dimension, [])
        if not rows:
            continue
        lines.extend([f"### {titles[dimension]}", "", "| Key | Visitors | CTA clicks | Registrations | Connected | Activated | Reg. rate | Evidence |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"])
        for row in rows[:15]:
            lines.append(
                f"| {row['key']} | {_num(row.get('visitors'))} | {_num(row.get('cta_clicks'))} | {_num(row.get('registrations'))} | {_num(row.get('connected'))} | {_num(row.get('activated'))} | {_pct(row.get('registration_rate'))} | {row['evidence']} |"
            )
        lines.append("")

    lines.extend(["### Pages with traffic but poor conversion", ""])
    flags = section.get("poor_pages", [])
    if flags:
        for flag in flags:
            lines.append(
                f"- {flag['dimension']} `{flag['key']}`: {flag['kind']} rate {_pct(flag['rate'])} vs {_pct(flag['reference_rate'])} reference, {flag['visitors']} visitors (evidence {flag['evidence']})"
            )
    else:
        lines.append("None flagged (or no row has enough visitors, or no reference rate yet).")
    lines.append("")

    lines.extend(["### Topics and pages that attract gyms that connect", ""])
    topics = section.get("topics", [])
    if topics:
        for topic in topics[:10]:
            verdict = "conclusion allowed" if topic["conclusion"] else "single signal, not a conclusion"
            lines.append(
                f"- {topic['dimension']} `{topic['key']}`: registrations {_num(topic['registrations'])}, connected {_num(topic['connected'])}, activated {_num(topic['activated'])} ({verdict})"
            )
    else:
        lines.append("None yet. Do not choose topics by activation until this list has conclusions.")
    lines.append("")

    if experiments is not None:
        lines.extend(["### Experiments: conversion before and after", ""])
        if not experiments:
            lines.append("No pending experiments.")
        for item in experiments:
            head = f"- {item['date']} `{item['page']}` ({item['primary_kpi']}): "
            if item["status"] in ("up", "down", "flat", "inconclusive") and "before" in item:
                b, a = item["before"], item["after"]
                head += (
                    f"{item['status']}. Before {_num(b['visitors'])} visitors, {_num(b['registrations'])} registrations ({_pct(b['registration_rate'])}, {b['evidence']}); "
                    f"after {_num(a['visitors'])} visitors, {_num(a['registrations'])} registrations ({_pct(a['registration_rate'])}, {a['evidence']}). {item.get('note', '')}"
                )
            elif item["status"] == "too_early":
                head += f"too early, comparable from {item['comparable_from']} (merged {item['merged_on']})."
            else:
                head += f"{item['status']}. {item.get('note', '')}"
            lines.append(head.rstrip())
        lines.append("")

    if section.get("warnings"):
        lines.extend(["### Conversion data warnings", ""] + [f"- {warning}" for warning in section["warnings"][:10]] + [""])
    return lines
