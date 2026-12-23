#!/usr/bin/env bash
# Starts the queue runner in a container with no network. The crypto-notes clone in repo/ is mounted read-only.
# usage: start_runner.sh [CPUSET] [MEMORY]      for example: start_runner.sh 0-15 48g
# The container is named cn-run; set CN_NAME for another name. Stop it with: docker stop cn-run
set -euo pipefail
L="$(cd "$(dirname "$0")/.." && pwd)"
limits=()
[[ -z "${1:-}" ]] || limits+=(--cpuset-cpus "$1")
[[ -z "${2:-}" ]] || limits+=(--memory "$2" --memory-swap "$2")
mkdir -p "$L/logs" "$L/results" "$L/out"
exec env -i PATH=/usr/bin:/bin HOME="$HOME" docker run -d --name "${CN_NAME:-cn-run}" --init --network none --user "$(id -u):$(id -g)" \
  "${limits[@]}" \
  -e HOME=/tmp -e LANG=C.UTF-8 -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e "GIT_CONFIG_VALUE_0=*" \
  -v "$L/repo:/repo:ro" -v "$L:/work" -v "$L/repo:/work/repo:ro" -v "$L/scripts:/work/scripts:ro" \
  cn-lean:4.34.1 sh -c 'exec python3 /work/scripts/run_papers.py >> /work/logs/runner.log 2>&1'
