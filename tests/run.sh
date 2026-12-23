#!/usr/bin/env bash
# The case suite: one .tdm file per case, each asserting its own behaviour and
# printing "<case> ok" on success. A case that fails exits non-zero (an `assert`
# is a runtime error) and the runner names it.
#
#   ./tests/run.sh              every case
#   ./tests/run.sh 0002         the cases whose name starts with 0002
#
# TANDEM is the compiler to use; it defaults to `tandem` on the path.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/.." && pwd)
tandem=${TANDEM:-tandem}
filter=${1:-}
pass=0
fail=0
failed=()
for case in "$here"/cases/*.tdm; do
  name=$(basename "$case" .tdm)
  if [ -n "$filter" ] && [[ "$name" != "$filter"* ]]; then continue; fi
  if out=$("$tandem" run "$case" 2>&1); then
    if printf '%s' "$out" | grep -q "$name ok"; then
      pass=$((pass + 1))
      printf 'ok   %s\n' "$name"
    else
      fail=$((fail + 1))
      failed+=("$name")
      printf 'FAIL %s (ran but did not print "%s ok")\n%s\n' "$name" "$name" "$out"
    fi
  else
    fail=$((fail + 1))
    failed+=("$name")
    printf 'FAIL %s\n%s\n' "$name" "$out"
  fi
done
printf '\n%s passed, %s failed\n' "$pass" "$fail"
if [ "$fail" -ne 0 ]; then
  printf 'failed: %s\n' "${failed[*]}"
  exit 1
fi
