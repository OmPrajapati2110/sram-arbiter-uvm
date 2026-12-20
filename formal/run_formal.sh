#!/usr/bin/env bash
# Runs every formal job, then one formal "mutant" per arbiter bug hook: each must FAIL.
#   ./formal/run_formal.sh            (from the repo root or formal/)
#   FULL=1 ./formal/run_formal.sh     (adds the N=16 proof, a few minutes)
set -u
cd "$(dirname "$0")"
status=0
run() {  # file expected(PASS|FAIL)
  local f=$1 want=$2
  rm -rf "${f%.sby}"
  local log res
  log=$(sby -f "$f" 2>&1)
  res=$(grep -oE "DONE \((PASS|FAIL|ERROR)" <<<"$log" | awk '{print $2}' | tr -d '(')
  if [[ "$res" == "$want" ]]; then
    echo "ok    $f -> $res"
  else
    echo "WRONG $f -> ${res:-no result} (expected $want)"
    [[ -z "$res" ]] && { echo "      sby did not finish; last lines of its output:"; tail -n 15 <<<"$log" | sed 's/^/      /'; }
    status=1
  fi
}
run rr_arbiter_n4.sby PASS
run rr_arbiter_n8.sby PASS
run rr_arbiter_cover.sby PASS
[[ "${FULL:-0}" == "1" ]] && run rr_arbiter_n16.sby PASS
# Mutants: the formal properties must catch every arbiter bug hook.
for bug in BUG_ARB_NO_ROTATE BUG_ARB_SKIP BUG_ARB_DOUBLE; do
  m="mutant_$(tr 'A-Z' 'a-z' <<<"${bug#BUG_ARB_}").sby"
  sed "s/-DFORMAL/-DFORMAL -D$bug/" rr_arbiter_n4.sby > "$m"
  run "$m" FAIL
  rm -f "$m"
done
exit $status
