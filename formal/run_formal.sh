#!/usr/bin/env bash
# Runs every formal job and a formal "mutant" that must FAIL.
#   ./formal/run_formal.sh            (from the repo root or formal/)
set -u
cd "$(dirname "$0")"
status=0
run() {  # name expected(PASS|FAIL)
  local f=$1 want=$2
  rm -rf "${f%.sby}"
  local res
  res=$(sby -f "$f" 2>&1 | grep -oE "DONE \((PASS|FAIL|ERROR)" | awk '{print $2}' | tr -d '(')
  if [[ "$res" == "$want" ]]; then echo "ok    $f -> $res"; else echo "WRONG $f -> $res (expected $want)"; status=1; fi
}
run rr_arbiter_n4.sby PASS
run rr_arbiter_n8.sby PASS
run rr_arbiter_cover.sby PASS
[[ "${FULL:-0}" == "1" ]] && run rr_arbiter_n16.sby PASS
# Mutant: the skip bug must be caught by the formal properties.
sed 's/-DFORMAL/-DFORMAL -DBUG_ARB_SKIP/' rr_arbiter_n4.sby > mutant_skip.sby
run mutant_skip.sby FAIL
rm -f mutant_skip.sby
exit $status
