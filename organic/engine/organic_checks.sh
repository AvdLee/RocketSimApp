#!/usr/bin/env bash
# Runs checks.commands from $ORGANIC_DIR/site.json (default organic) inside checks.working_directory, stops at the first
# failure and appends the output to the log file given as the first argument.
# Run from the repository root. AGENT_KEY (the Cursor key) is removed from the check environment.
set -u -o pipefail
log="${1:?usage: organic_checks.sh <log file>}"
root="$(pwd)"
config="$root/${ORGANIC_DIR:-organic}/engine/organic_config.py"
# Fail closed: an unreadable config must never look like passing checks.
directory="$(python3 "$config" get checks.working_directory)" || exit 1
commands="$(python3 "$config" get checks.commands)" || exit 1
[ -n "$commands" ] || { echo "No checks.commands configured." >&2; exit 1; }
cd "${directory:-.}" || exit 1
while IFS= read -r command; do
  [ -z "$command" ] && continue
  echo "::group::$command"
  echo "\$ $command" >> "$log"
  env -u AGENT_KEY bash -c "$command" 2>&1 | tee -a "$log"
  status=${PIPESTATUS[0]}
  echo "::endgroup::"
  [ "$status" -ne 0 ] && exit "$status"
done <<< "$commands"
exit 0
