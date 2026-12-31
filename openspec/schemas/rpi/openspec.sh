#!/bin/sh
# OpenSpec for this project, always the same version and without its telemetry. From the root of the project:
#   sh openspec/schemas/rpi/openspec.sh             checks the specs and the plans; part of the verify command
#   sh openspec/schemas/rpi/openspec.sh list ...    any other command of OpenSpec
set -eu
VERSION=2.4.2
BEFORE=2026-12-22 # the day after that version. Its libraries are the ones of that day too, and not the last ones
export OPENSPEC_TELEMETRY=0
cd "$(dirname "$0")/../../.."

run() {
  if [ "$(openspec --version 2>/dev/null || true)" = "$VERSION" ]; then
    openspec "$@"
  elif command -v npx >/dev/null 2>&1; then
    # --ignore-scripts: no library runs a program of its own when it is installed.
    # Without --prefer-offline, it asks the network each time, and waits more than a minute if there is none.
    # An empty --prefix: the .npmrc and the node_modules of the project cannot change what runs.
    EMPTY=$(mktemp -d)
    status=0
    npx --prefix="$EMPTY" --before="$BEFORE" --prefer-offline --ignore-scripts --yes "@fission-ai/openspec@$VERSION" "$@" || status=$?
    rm -rf "$EMPTY"
    return "$status"
  else
    echo "[FAIL] OpenSpec is not available." >&2
    echo "What to do: install Node.js 22.20 or later, or OpenSpec $VERSION without it: https://openspec.dev/docs/installation" >&2
    return 1
  fi
}

if [ $# -gt 0 ]; then
  run "$@"
  exit
fi

if [ -z "$(ls -d openspec/specs/* openspec/changes/* 2>/dev/null)" ]; then
  echo "[OK] No specs or plans yet: nothing to check, and no need of OpenSpec"
  exit
fi

failed=0
for plan in openspec/changes/*/plan.md openspec/changes/archive/*/plan.md; do
  [ -f "$plan" ] || continue
  # OpenSpec does not know who approved what, and it archives a change with tasks to do.
  if grep -Eq '^[[:space:]]*([-*+]|[0-9]+[.)])[[:space:]]+\[[xX]\]' "$plan" && ! { grep -Eq "^approved_at: *[\"']?[0-9]{4}-[0-9]{2}-[0-9]{2}" "$plan" &&
    grep -Eq "^approved_with: *[\"']*[^\"'[:space:]]" "$plan"; }; then
    echo "[FAIL] $plan: work has started and nobody has approved the plan" >&2
    echo "What to do: show the plan to the user. After a clear yes, write the date in approved_at and their words in approved_with." >&2
    failed=1
  fi
done
run validate --all --strict || failed=1
if [ -d openspec/changes/archive ]; then
  run validate --archived || failed=1
fi
exit $failed
