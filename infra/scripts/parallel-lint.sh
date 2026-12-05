#!/bin/sh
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
#
# **The script is POSIX sh, not bash** (no arrays, no `[[`): the backend's `/bin/sh` is dash and
# the frontend image has only busybox's `sh`. Bash is not installed in the frontend container, so a
# bash-only script cannot run there at all.
set -uo pipefail

if [ "$#" -eq 0 ]; then
  echo "usage: parallel-lint.sh <command> [<command> ...]" >&2
  exit 2
fi

# A working directory per check: the pids, the output files and the commands, one file each. The
# index of a line is the index of a check.
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

n=0
for cmd in "$@"; do
  echo "== $cmd"
  # Each command writes to its own file; the output is printed when it finishes, so the lines of
  # two checks never interleave.
  out="$work/out.$n"
  printf '%s\n' "$cmd" >"$work/cmd.$n"
  sh -c "$cmd" >"$out" 2>&1 &
  printf '%s\n' "$!" >"$work/pid.$n"
  n=$((n + 1))
done

status=0
i=0
while [ "$i" -lt "$n" ]; do
  pid="$(cat "$work/pid.$i")"
  if wait "$pid"; then
    cat "$work/out.$i"
  else
    rc=$?
    cat "$work/out.$i"
    echo "FAILED (exit $rc): $(cat "$work/cmd.$i")" >&2
    status=1
  fi
  i=$((i + 1))
done

exit "$status"
