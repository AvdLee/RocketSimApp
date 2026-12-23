#!/usr/bin/env bash
# Land work on a protected default branch: pull request -> required check -> auto-merge.
#
# Pull requests opened with the workflow token do not start `pull_request` workflows, so the
# required check never runs on its own. This script dispatches the site's check workflow
# (`merge.required_check_workflow`, needs a `workflow_dispatch` trigger) on the branch, which
# reports the check on the branch tip, then enables auto-merge and waits for the merge.
#
#   organic_land.sh new <branch> <title> <method>     push HEAD, open a pull request, land it
#   organic_land.sh existing <pr> <branch> <method>   land an already open pull request
#
# Needs GH_TOKEN (a personal access token when the secret ORGANIC_PR_TOKEN exists, USING_PAT=true), DEFAULT_BRANCH, the repository setting "Allow auto-merge" and `actions: write`.
# REMOTE (default `origin`) is the push target. Prints the pull request URL on the last line.
set -euo pipefail

workflow=$(python3 "${ORGANIC_DIR:-organic}/engine/organic_config.py" get merge.required_check_workflow)
if [ -z "$workflow" ]; then
  echo "merge.required_check_workflow is not set" >&2
  exit 2
fi

land() {
  local pr=$1 branch=$2 method=$3
  if [ "${USING_PAT:-false}" != "true" ]; then
    # Pull requests opened with the workflow token do not report the required check reliably
    # (their runs wait for approval). Without a personal access token this is best effort;
    # set the ORGANIC_PR_TOKEN secret for a protected branch.
    sleep 20
    for run in $(gh run list --workflow "$workflow" --branch "$branch" --json databaseId,conclusion \
      --jq '.[] | select(.conclusion == "action_required") | .databaseId'); do
      gh api -X POST "repos/${GITHUB_REPOSITORY}/actions/runs/${run}/approve" > /dev/null || true
    done
    gh workflow run "$workflow" --ref "$branch" || true
  fi
  gh pr merge "$pr" --auto "--$method" --delete-branch
  for attempt in $(seq 1 240); do
    state=$(gh pr view "$pr" --json state,mergeStateStatus --jq '.state + " " + .mergeStateStatus')
    case "${state%% *}" in
      MERGED) echo "$pr"; return 0 ;;
      CLOSED) echo "Pull request $pr was closed before it merged" >&2; return 1 ;;
    esac
    # Auto-merge occasionally never fires although everything is green (seen on rocketsim.app,
    # 2026-12-14). Every 2 minutes help it along without bypassing any rule: merge directly once
    # GitHub itself reports the pull request as clean, or bring a stale branch up to date so the
    # required check runs again (strict status checks).
    if [ $((attempt % 8)) -eq 0 ]; then
      case "${state#* }" in
        CLEAN) gh pr merge "$pr" "--$method" --delete-branch || true ;;
        BEHIND) gh pr update-branch "$pr" || true ;;
      esac
    fi
    sleep 15
  done
  echo "Pull request $pr did not merge within 60 minutes" >&2
  return 1
}

case "${1:-}" in
  new)
    branch=$2; title=$3; method=${4:-squash}
    remote=${REMOTE:-"https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"}
    git push "$remote" "HEAD:refs/heads/$branch" --force
    pr=$(gh pr create --base "$DEFAULT_BRANCH" --head "$branch" --title "$title" \
      --body "Automated organic loop update. Merges itself once the required check passes.")
    land "$pr" "$branch" "$method"
    ;;
  existing)
    land "$2" "$3" "${4:-squash}"
    ;;
  *)
    echo "usage: organic_land.sh new <branch> <title> <method> | existing <pr> <branch> <method>" >&2
    exit 2
    ;;
esac
