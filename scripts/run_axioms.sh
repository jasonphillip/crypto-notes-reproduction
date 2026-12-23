#!/usr/bin/env bash
# Runs scripts/axioms.py for every note that has passed and has no answer yet. No network; the repo is read-only.
# usage: run_axioms.sh [CPUSET]
set -euo pipefail
L="$(cd "$(dirname "$0")/.." && pwd)"
CPUS="${1:-}"
todo=$(python3 -I - "$L" <<'PY'
import json, sys
from pathlib import Path
base = Path(sys.argv[1])
names = {}
for line in (base / 'results' / 'papers.jsonl').read_text().splitlines():
    rec = json.loads(line)
    if 'machine' not in rec:   # a note that another machine checked has its compiled modules there
        names[rec['name']] = rec['exit']
known = json.loads((base / 'repo/notes/000017-index-of-encryption-and-complexity-notes/lean/projects.json').read_text())
print(' '.join(n for n, code in names.items() if code == 0 and n in known and not (base / 'results' / 'axioms' / (n + '.txt')).exists()))
PY
)
[[ -n "$todo" ]] || { echo "nothing to do"; exit 0; }
# shellcheck disable=SC2086
exec env -i PATH=/usr/bin:/bin HOME="$HOME" docker run --rm --init --network none --user "$(id -u):$(id -g)" \
  ${CPUS:+--cpuset-cpus "$CPUS"} --memory 16g -e HOME=/tmp \
  -v "$L/repo:/repo:ro" -v "$L:/work" -v "$L/repo:/work/repo:ro" -v "$L/scripts:/work/scripts:ro" \
  cn-lean:4.34.1 sh -c 'printf "%s\n" "$@" | xargs -P 3 -n 1 python3 /work/scripts/axioms.py' sh $todo
