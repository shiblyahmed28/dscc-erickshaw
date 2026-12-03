#!/usr/bin/env bash
# Run several independent lint checks in parallel and fail if ANY of them fails.
#
#   parallel-lint.sh "ruff check ." "ruff format --check ." "mypy apps config"
#
# Each argument is one shell command, run in the current directory. The checks are independent, so
# they overlap instead of running one after the other: mypy and tsc are the slow ones and no longer
# wait for the fast ones. The exit code is 0 only when every command succeeded; the output of each
# command keeps its own label so a failure is still readable.
#
# Why not `cmd1 & cmd2 & wait`: `wait` returns the status of the LAST job only, so a failing first
# check would pass the gate. This script waits for every job and collects each status.
set -uo pipefail

if [ "$#" -eq 0 ]; then
  echo "usage: parallel-lint.sh <command> [<command> ...]" >&2
  exit 2
fi

pids=()
labels=()
cmds=()

for cmd in "$@"; do
  echo "== $cmd"
  # Each command writes to its own file; the output is printed when it finishes, so the lines of
  # two checks never interleave.
  out="$(mktemp)"
  sh -c "$cmd" >"$out" 2>&1 &
  pids+=("$!")
  labels+=("$out")
  cmds+=("$cmd")
done

status=0
for i in "${!pids[@]}"; do
  if wait "${pids[$i]}"; then
    cat "${labels[$i]}"
  else
    rc=$?
    cat "${labels[$i]}"
    echo "FAILED (exit $rc): ${cmds[$i]}" >&2
    status=1
  fi
  rm -f "${labels[$i]}"
done

exit "$status"
