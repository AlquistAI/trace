#!/bin/bash
# Fail when a tracked file contains a local home path or, if LEAK_PATTERNS is set, any of those patterns
# (an extended regex, matched case-insensitively). The maintainers keep the patterns of internal names and hosts
# out of the repository, as a CI secret.
#
#   LEAK_PATTERNS='name-a|name-b' scripts/check_leaks.sh
set -uo pipefail
cd "$(dirname "$0")/.."
status=0
if git ls-files -z | xargs -0 grep -nIE '(/home|/Users)/[a-z][a-z0-9._-]*/'; then
  echo "local home paths found (above)" >&2
  status=1
fi
if [ -n "${LEAK_PATTERNS:-}" ]; then
  if git ls-files -z | xargs -0 grep -nIiE -- "$LEAK_PATTERNS"; then
    echo "internal names found (above)" >&2
    status=1
  fi
else
  echo "LEAK_PATTERNS is not set: internal names not checked" >&2
fi
exit $status
