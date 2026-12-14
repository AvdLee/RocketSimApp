#!/usr/bin/env python3
"""Site configuration shared by the organic loop engine (report, guard, notify).

Every site specific value lives in `organic/site.json`. The engine, the workflows and the
playbook template read it, so rolling the loop out to another domain means writing one JSON
file and the site's own strategy docs, not changing code.
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

ORGANIC_DIR = "organic"
SITE_FILE = f"{ORGANIC_DIR}/site.json"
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
    # Plausible goal that counts as the site's main conversion. Matched case-insensitively as a
    # substring of the goal name.
    # `secondary`: more goals reported next to the primary one ([{"label", "goal_terms"}]).
    # `breakdown_props`: Plausible custom properties the primary goal is broken down by.
    # `lane`: the conversion lane. Pull requests that touch conversion elements (`paths` globs, or an
    # added line matching a `markers` regex) are never merged automatically unless `merge_mode` is
    # `auto`. `protected_tracking`: regexes for the measuring instrument (event names, store links,
    # analytics calls) that the agent may add to but never remove or alter.
    "conversion": {
        "label": "Conversion visitors",
        "goal_terms": [],
        "secondary": [],
        "breakdown_props": [],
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


def validate_conversion(conversion: dict[str, Any]) -> None:
    lane = conversion["lane"]
    if lane["merge_mode"] not in ("auto", "manual"):
        raise ConfigError("conversion.lane.merge_mode must be 'auto' or 'manual'")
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
    config["base_url"] = str(config["base_url"]).rstrip("/")
    config["agent"]["protected"] = list(ENGINE_PROTECTED) + [
        item for item in config["agent"]["protected"] if item not in ENGINE_PROTECTED
    ]
    return config


def default_config_path(root: Path | None = None) -> Path:
    base = root if root is not None else Path(__file__).resolve().parents[2]
    return base / SITE_FILE


def cli_permissions(config: dict[str, Any]) -> dict[str, Any]:
    """Cursor CLI permissions for the headless agent, derived from the site config."""
    agent = config["agent"]
    allow = ["Read(**)", "WebFetch(*)", "Write(.organic-pr/**)"]
    allow += [f"Write({pattern})" for pattern in agent["writable"]]
    deny = ["Shell(git)", "Shell(gh)", "Shell(curl)", "Shell(wget)", "Shell(ssh)", "Shell(scp)"]
    deny += [f"Write({pattern})" for pattern in agent["protected"]]
    return {"permissions": {"allow": allow, "deny": deny}}


def main(argv: list[str]) -> int:
    """Helpers for the workflows.

    `organic_config.py get <dotted.key>` prints a value (lists one per line).
    `organic_config.py cli-permissions` prints the Cursor CLI permissions JSON.
    """
    if len(argv) < 2 or argv[1] not in ("get", "cli-permissions"):
        print("usage: organic_config.py get <dotted.key> | cli-permissions", file=sys.stderr)
        return 2
    try:
        config = load_site_config(default_config_path())
    except ConfigError as error:
        print(str(error), file=sys.stderr)
        return 1
    if argv[1] == "cli-permissions":
        print(json.dumps(cli_permissions(config), indent=2))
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
