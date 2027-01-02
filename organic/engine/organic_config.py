#!/usr/bin/env python3
"""Site configuration shared by the organic loop engine (report, guard, notify).

Every site specific value lives in `organic/site.json`. The engine, the workflows and the
playbook template read it, so rolling the loop out to another domain means writing one JSON
file and the site's own strategy docs, not changing code.
"""

from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

# One repository can hold several sites (a monorepo): each gets its own directory and branch prefix, set
# through the workflow's `env` block (`ORGANIC_DIR=RocketTrace/organic`, `ORGANIC_BRANCH_PREFIX=organic-rockettrace`).
# Site paths in site.json (content_dir, writable, checks.working_directory) stay relative to the repository root.
ORGANIC_DIR = os.environ.get("ORGANIC_DIR", "").strip("/") or "organic"
BRANCH_PREFIX = os.environ.get("ORGANIC_BRANCH_PREFIX", "").strip("/") or "organic"
SITE_FILE = f"{ORGANIC_DIR}/site.json"


def default_root() -> Path:
    """Repository root. The engine lives in <root>/<ORGANIC_DIR>/engine/, so it is that many levels up."""
    return Path(__file__).resolve().parents[1 + len(ORGANIC_DIR.split("/"))]
REQUIRED_KEYS = ("id", "name", "base_url", "gsc_site", "plausible_site")

DEFAULT_SITE: dict[str, Any] = {
    "id": "",
    "name": "",
    "base_url": "",
    "gsc_site": "",
    "plausible_site": "",
    # Directory with markdown articles whose front matter has `publishedAt`/`published` (optional).
    "content_dir": None,
    "sitemap_index": "/sitemap-index.xml",
    # `kpis`: visit-to-goal KPIs, each {"id", "label", "goal_terms" (exact Plausible goal names),
    # "page_paths" (visitors of these paths count as the goal), "primary"}. See `conversion_kpis`.
    # Legacy form without `kpis`: `label` and `goal_terms` are one primary KPI with id "primary";
    # a term matches a goal name exactly, or as a substring of exactly one goal name.
    # `secondary`: more goals reported next to the primary one ([{"label", "goal_terms"}]).
    # `breakdown_props`: Plausible custom properties the primary goal is broken down by.
    # `lane`: the conversion lane. A conversion run (a new `conversion` row in EXPERIMENTS.md, a
    # changed file matching `paths`, or an added line matching a `markers` regex) merges
    # automatically only when `merge_mode` is `auto` (and `merge.mode` is `auto`).
    # `protected_tracking`: regexes for the measuring instrument (event names, store links,
    # analytics calls) that the agent may add to but never remove or alter.
    "conversion": {
        "label": "Conversion visitors",
        "goal_terms": [],
        "kpis": [],
        "secondary": [],
        "breakdown_props": [],
        # Qualified audience: a Plausible `visit:os` value (for example "Mac"). When set, the report adds that
        # OS's visitors, primary KPI visitors and rate as the headline KPI next to the all-traffic numbers.
        "os": "",
        "lane": {
            "enabled": False,
            "merge_mode": "manual",
            "min_page_visitors": 100,
            "page_lock_days": 28,
            "paths": [],
            "markers": [],
            "protected_tracking": [],
        },
    },
    # Multi-goal conversion tracking (read by organic_conversion.py, optional). `app_url` hosts the
    # authenticated KPI endpoint. Each goal: {"key", "label", "goal" (exact Plausible goal name,
    # or null), "internal" (KPI field, optional), "primary" (bool)}.
    "app_url": "",
    "conversion_goals": [],
    # URL Inspection takes about 8 seconds per URL, so large programmatic sections are sampled.
    # `groups`: URLs whose path matches `pattern` (regex) are sampled `sample` per run, rotating
    # by ISO week. URLs that match no group are always inspected, up to `max_urls`.
    "inspection": {"max_urls": 60, "groups": []},
    "http_checks": ["/robots.txt", "/sitemap-index.xml"],
    # Check that `/blog/<slug>.md` exists for each published `/blog/<slug>/` URL.
    "markdown_twins": False,
    "agent": {
        # Paths the agent may write, as glob patterns relative to the repository root.
        "writable": [f"{ORGANIC_DIR}/**"],
        # Paths the agent may never change. Always includes the engine and the reports.
        "protected": [],
        "max_files": 40,
        "max_new_files": 20,
        "max_changed_lines": 2000,
        # Deleting a site file can break a live URL: off unless the site opts in.
        "allow_delete": False,
        # Content rules for added lines: [{"glob": "...", "pattern": "regex", "reason": "..."}].
        "forbidden_additions": [],
        # Locked wording: [{"glob": "...", "pattern": "regex", "reason": "...", "strict": false}].
        # Text matching `pattern` may not disappear from files under `glob`.
        "forbidden_removals": [],
    },
    # Visual check of changes that show on a page (organic_visual.py). `serve` starts a preview of the
    # built site from checks.working_directory on `{port}`; empty means `astro preview` for Astro sites.
    # `paths`: globs that count as visual, empty uses the built-in markup and stylesheet globs.
    # `ignore`: exact texts of elements whose look the owner accepts, so they never block a merge.
    "visual": {"serve": "", "paths": [], "max_pages": 6, "ignore": []},
    "checks": {
        "working_directory": ".",
        "node_version": "22",
        "install": "npm ci",
        # true: fetch the Git LFS files (images, media) before the checks, for sites whose build needs them.
        "lfs": False,
        # Run after the agent finishes. All must pass before an automatic merge.
        "commands": ["npm run build"],
    },
    # mode: "auto" merges the pull request itself when the guard and checks pass,
    # "manual" opens it and emails the owner.
    # required_check_workflow: file name of the site workflow that provides the check the protected
    # default branch requires (it needs a workflow_dispatch trigger). Empty: push and merge directly.
    "merge": {"mode": "manual", "method": "squash", "required_check_workflow": ""},
    # Workflow file to dispatch after an automatic merge (merges made with the workflow token
    # do not trigger `push` workflows). Empty to skip.
    "deploy_workflow": "",
    # Paths that must answer HTTP 200 after an automatic merge has deployed. If one fails the
    # merge is reverted.
    "smoke_urls": ["/"],
    # Optional command run on the first Monday of the month before the agent, with the optional
    # DATAFORSEO secrets in its environment. `{month}` becomes YYYY-MM. Must live in a protected path.
    "monthly_command": "",
    "email": {"from": "Organic Growth <onboarding@resend.dev>"},
    # Article writer (organic_article.py, organic-article.yml): at most one new article per ISO week.
    # `seeds` are the topics to research. `max_shared_results`: how many of the top 10 search results a
    # keyword may share with an existing article before it counts as the same page. `sibling_sitemaps`:
    # the owner's other sites that an article must not compete with.
    "article": {
        "enabled": False,
        "merge_mode": "manual",
        "seeds": [],
        "location_code": 2840,
        "language_code": "en",
        "min_volume": 100,
        "max_kd": 35,
        "max_topics": 5,
        "max_shared_results": 3,
        "sibling_sitemaps": [],
        "url_path": "/articles/{slug}/",
        "dist_dir": "dist",
        "date_fields": ["datePublished", "dateModified"],
        "min_words": 500,
        "max_words": 2000,
        "forbidden": [],
        # 0: no limit. Set it where the site's tables do not fit a phone screen beyond that width.
        "max_table_columns": 0,
        "voice_repo": "AvdLee/antoine-writer",
    },
}

# Course lifecycle emails (organic_lifecycle.py). Off unless a site enables it.
DEFAULT_SITE["lifecycle"] = {
    "enabled": False,
    "emails_dir": "lifecycle/emails",
    "report_command": "git show origin/lifecycle-data:report.json",
}

# Never writable by the agent, whatever the site config says.
ENGINE_PROTECTED = (
    f"{ORGANIC_DIR}/engine/**",
    f"{ORGANIC_DIR}/site.json",
    f"{ORGANIC_DIR}/AGENT_PROMPT.md",
    f"{ORGANIC_DIR}/reports/**",
    ".github/**",
    ".cursor/**",
    ".git/**",
    "**/.env*",
)


class ConfigError(RuntimeError):
    """Raised when the site config is missing or invalid."""


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


KPI_KEYS = {"id", "label", "goal_terms", "page_paths", "primary"}
KPI_ID = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
LEGACY_KPI_ID = "primary"


def _string_list(value: Any, where: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
        raise ConfigError(f"{where} must be a list of non-empty strings")
    return [item.strip() for item in value]


def validate_kpis(kpis: Any) -> None:
    if not isinstance(kpis, list):
        raise ConfigError("conversion.kpis must be a list of objects")
    seen: set[str] = set()
    primaries = 0
    for index, item in enumerate(kpis):
        where = f"conversion.kpis[{index}]"
        if not isinstance(item, dict):
            raise ConfigError(f"{where} must be an object with id, label, goal_terms and/or page_paths, primary")
        unknown = sorted(set(item) - KPI_KEYS)
        if unknown:
            raise ConfigError(f"{where} has unknown keys {unknown}; allowed: {sorted(KPI_KEYS)}")
        kpi_id = item.get("id")
        if not isinstance(kpi_id, str) or not KPI_ID.match(kpi_id):
            raise ConfigError(f"{where}.id must be lowercase letters, digits, '_' or '-' (got {kpi_id!r})")
        if kpi_id in seen:
            raise ConfigError(f"conversion.kpis has a duplicate id {kpi_id!r}")
        seen.add(kpi_id)
        if not isinstance(item.get("label"), str) or not item["label"].strip():
            raise ConfigError(f"{where}.label must be a non-empty string")
        terms = _string_list(item.get("goal_terms"), f"{where}.goal_terms")
        paths = _string_list(item.get("page_paths"), f"{where}.page_paths")
        if not terms and not paths:
            raise ConfigError(f"{where} needs goal_terms or page_paths")
        if any(not path.startswith("/") for path in paths):
            raise ConfigError(f"{where}.page_paths must be paths starting with '/'")
        if "primary" in item and not isinstance(item["primary"], bool):
            raise ConfigError(f"{where}.primary must be true or false")
        primaries += 1 if item.get("primary") else 0
    if primaries > 1:
        raise ConfigError("conversion.kpis may mark only one KPI as primary")


def conversion_kpis(conversion: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Normalised KPIs. Exactly one is primary (the flagged one, else the first).

    `match` is `exact` for `kpis` entries. Without `kpis` the legacy `label` and `goal_terms` are one
    primary KPI with id "primary" and `match` `legacy` (substring fallback, see organic_conversion).
    """
    conversion = conversion or {}
    raw = conversion.get("kpis") or []
    items: list[dict[str, Any]] = []
    if raw:
        for entry in raw:
            items.append(
                {
                    "id": str(entry["id"]),
                    "label": str(entry["label"]).strip(),
                    "goal_terms": [str(term).strip() for term in entry.get("goal_terms") or []],
                    "page_paths": [str(path).strip() for path in entry.get("page_paths") or []],
                    "primary": bool(entry.get("primary")),
                    "match": "exact",
                }
            )
    else:
        terms = [str(term) for term in conversion.get("goal_terms") or [] if str(term).strip()]
        if terms:
            items.append(
                {
                    "id": LEGACY_KPI_ID,
                    "label": str(conversion.get("label") or DEFAULT_SITE["conversion"]["label"]),
                    "goal_terms": terms,
                    "page_paths": [],
                    "primary": True,
                    "match": "legacy",
                }
            )
    if items and not any(item["primary"] for item in items):
        items[0]["primary"] = True
    return items


def primary_kpi(conversion: dict[str, Any] | None) -> dict[str, Any] | None:
    return next((item for item in conversion_kpis(conversion) if item["primary"]), None)


def kpi_line(kpi: dict[str, Any]) -> str:
    """`rocketsim_click`: RocketSim App Store clicks (primary); goals "Go To App Store"; pages /x"""
    parts = [f"`{kpi['id']}`: {kpi['label']}" + (" (primary)" if kpi["primary"] else "")]
    if kpi["goal_terms"]:
        parts.append("goals " + ", ".join(f'"{term}"' for term in kpi["goal_terms"]))
    if kpi["page_paths"]:
        parts.append("visits to " + ", ".join(kpi["page_paths"]))
    return "; ".join(parts)


def validate_conversion(conversion: dict[str, Any]) -> None:
    validate_kpis(conversion.get("kpis", []))
    if not isinstance(conversion.get("os", ""), str):
        raise ConfigError("conversion.os must be a Plausible operating system name, for example \"Mac\"")
    lane = conversion["lane"]
    if lane["merge_mode"] not in ("auto", "manual"):
        raise ConfigError("conversion.lane.merge_mode must be 'auto' or 'manual'")
    if not isinstance(lane["enabled"], bool):
        raise ConfigError("conversion.lane.enabled must be true or false")
    for key in ("min_page_visitors", "page_lock_days"):
        if isinstance(lane[key], bool) or not isinstance(lane[key], int) or lane[key] < 0:
            raise ConfigError(f"conversion.lane.{key} must be a whole number of 0 or more")
    for key in ("paths", "markers", "protected_tracking"):
        if not isinstance(lane[key], list) or not all(isinstance(item, str) for item in lane[key]):
            raise ConfigError(f"conversion.lane.{key} must be a list of strings")
    for key in ("markers", "protected_tracking"):
        for pattern in lane[key]:
            try:
                re.compile(pattern)
            except (re.error, TypeError) as error:
                raise ConfigError(f"conversion.lane.{key} has an invalid regex {pattern!r}: {error}") from error
    for item in conversion["secondary"]:
        if not isinstance(item, dict) or not item.get("label") or not isinstance(item.get("goal_terms"), list):
            raise ConfigError("conversion.secondary entries need a 'label' and a 'goal_terms' list")


def load_site_config(path: Path) -> dict[str, Any]:
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ConfigError(f"Could not read {path}: {error}") from error
    except json.JSONDecodeError as error:
        raise ConfigError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(loaded, dict):
        raise ConfigError(f"{path} must be a JSON object")
    config = _merge(DEFAULT_SITE, loaded)
    missing = [key for key in REQUIRED_KEYS if not str(config.get(key) or "").strip()]
    if missing:
        raise ConfigError(f"{path} is missing: {', '.join(missing)}")
    if config["merge"]["mode"] not in ("auto", "manual"):
        raise ConfigError("merge.mode must be 'auto' or 'manual'")
    validate_conversion(config["conversion"])
    article = config["article"]
    if article["enabled"]:
        if not config.get("content_dir") or not _string_list(article["seeds"], "article.seeds"):
            raise ConfigError("the article writer needs content_dir and article.seeds")
        if article["merge_mode"] not in ("auto", "manual"):
            raise ConfigError("article.merge_mode must be 'auto' or 'manual'")
    config["base_url"] = str(config["base_url"]).rstrip("/")
    config["agent"]["protected"] = list(ENGINE_PROTECTED) + [
        item for item in config["agent"]["protected"] if item not in ENGINE_PROTECTED
    ]
    return config


def default_config_path(root: Path | None = None) -> Path:
    base = root if root is not None else default_root()
    return base / SITE_FILE


def cli_permissions(config: dict[str, Any]) -> dict[str, Any]:
    """Cursor CLI permissions for the headless agent, derived from the site config."""
    agent = config["agent"]
    allow = ["Read(**)", "WebFetch(*)", "Write(.organic-pr/**)"]
    allow += [f"Write({pattern})" for pattern in agent["writable"]]
    deny = ["Shell(git)", "Shell(gh)", "Shell(curl)", "Shell(wget)", "Shell(ssh)", "Shell(scp)"]
    deny += [f"Write({pattern})" for pattern in agent["protected"]]
    return {"permissions": {"allow": allow, "deny": deny}}


CORE_DOCS = ("PLAYBOOK.core.md", "EXPERIMENTS.core.md")


def render_core_docs(config: dict[str, Any], engine_dir: Path | None = None) -> str:
    """The generic playbook and experiments rules shipped with the engine, filled in from `site.json`.

    The workflow hands this to the agent on every run, so these rules reach every site on the next
    run instead of depending on each site's own copy of the docs.
    """
    engine_dir = engine_dir or Path(__file__).resolve().parent
    values = {"name": config["name"], "base_url": config["base_url"], "merge_mode": config["merge"]["mode"]}
    parts = []
    for name in CORE_DOCS:
        text = (engine_dir / name).read_text(encoding="utf-8")
        for key, value in values.items():
            text = text.replace("{{" + key + "}}", str(value))
        text = text.replace("`organic/YYYY-Www`", f"`{BRANCH_PREFIX}/YYYY-Www`")
        if ORGANIC_DIR != "organic":
            # Generic text names files as `organic/...`; this site keeps them elsewhere.
            text = re.sub(r"(?<![\w/-])organic/(?=[A-Za-z.*`])", ORGANIC_DIR + "/", text)
        parts.append(text.rstrip("\n"))
    return "\n\n".join(parts) + "\n"


def main(argv: list[str]) -> int:
    """Helpers for the workflows.

    `organic_config.py get <dotted.key>` prints a value (lists one per line).
    `organic_config.py cli-permissions` prints the Cursor CLI permissions JSON.
    `organic_config.py kpis` prints one line per conversion KPI for the agent prompt.
    `organic_config.py render-docs` prints the engine's playbook and experiments rules for the agent prompt.
    """
    if len(argv) < 2 or argv[1] not in ("get", "cli-permissions", "kpis", "render-docs"):
        print("usage: organic_config.py get <dotted.key> | cli-permissions | kpis | render-docs", file=sys.stderr)
        return 2
    try:
        config = load_site_config(default_config_path())
    except ConfigError as error:
        print(str(error), file=sys.stderr)
        return 1
    if argv[1] == "cli-permissions":
        print(json.dumps(cli_permissions(config), indent=2))
        return 0
    if argv[1] == "render-docs":
        print(render_core_docs(config), end="")
        return 0
    if argv[1] == "kpis":
        for kpi in conversion_kpis(config["conversion"]):
            print(kpi_line(kpi))
        return 0
    if len(argv) != 3:
        print("usage: organic_config.py get <dotted.key>", file=sys.stderr)
        return 2
    value: Any = config
    for part in argv[2].split("."):
        if not isinstance(value, dict) or part not in value:
            print(f"Unknown config key: {argv[2]}", file=sys.stderr)
            return 1
        value = value[part]
    if isinstance(value, list):
        print("\n".join(str(item) for item in value))
    elif isinstance(value, bool):
        print("true" if value else "false")
    elif value is None:
        print("")
    else:
        print(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
