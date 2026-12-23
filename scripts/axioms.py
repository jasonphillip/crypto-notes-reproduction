#!/usr/bin/env python3
"""Asks Lean which axioms each main theorem of a paper rests on, and prints the proposition that it proves.

This does not use the repo's checker. It reads only the list of theorems in the paper's project.json, imports the
modules that our run compiled, and runs Lean's own `#print axioms` and `#print` on them.

usage (in the container): python3 axioms.py NAME [NAME ...]
Writes /work/results/axioms/NAME.txt and prints one summary line per paper.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

WORK = Path('/work')
OUT = WORK / 'out'
LEAN_DIR = Path('/repo/notes/000017-index-of-encryption-and-complexity-notes/lean')
MATHLIB = Path(os.environ.get('MATHLIB', '/opt/mathlib4'))
STANDARD = {'propext', 'Classical.choice', 'Quot.sound'}


def lean_path() -> str:
    ours = [d for d in sorted(OUT.iterdir()) if d.is_dir() and d.name != 'programs' and not d.name.startswith('statements-')]
    given = [MATHLIB / '.lake/build/lib/lean'] + sorted(MATHLIB.glob('.lake/packages/*/.lake/build/lib/lean'))
    return ':'.join(str(p) for p in ours + given)


def statements(name: str) -> dict[str, str]:
    """Theorem -> the proposition that check.py reported for it, from our log of that run."""
    log = (WORK / 'logs' / 'papers' / (name + '.log')).read_text(errors='replace')
    return dict(re.findall(r'^PASS (\S+) : (\S+)', log, re.M))


def run(name: str) -> tuple[int, int, set[str]]:
    projects = json.loads((LEAN_DIR / 'projects.json').read_text())
    config = json.loads(((LEAN_DIR / projects[name]).resolve() / 'project.json').read_text())
    modules: list[str] = []
    theorems: list[str] = []
    for group in config['checks'].values():
        modules += [m for m in group.get('modules', []) if m not in modules]
        theorems += [t for t in group.get('theorems', []) if t not in theorems]
    proves = statements(name)
    lines = ['import ' + m for m in modules] + ['set_option maxRecDepth 100000', 'set_option format.width 150']
    for t in theorems:
        lines += ['#print axioms ' + t]
        if t in proves:
            lines += ['#print ' + proves[t]]
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'Ask.lean'
        src.write_text('\n'.join(lines) + '\n')
        got = subprocess.run(['lean', '--tstack=65536', str(src)], env=dict(os.environ, LEAN_PATH=lean_path()),
                             capture_output=True, text=True)
    text = got.stdout + got.stderr
    complete = got.returncode == 0 and len(re.findall(r"depends on axioms|does not depend on any axioms", text)) == len(theorems)
    target = WORK / 'results' / 'axioms' / (name + ('.txt' if complete else '.failed.txt'))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('# lean exit status %d\n# theorems asked: %d\n%s' % (got.returncode, len(theorems), text))
    used: set[str] = set()
    answered = 0
    for m in re.finditer(r"'([^']+)' depends on axioms: \[([^\]]*)\]|'([^']+)' does not depend on any axioms", text):
        answered += 1
        if m.group(2):
            used |= {a.strip() for a in m.group(2).replace('\n', ' ').split(',')}
    return len(theorems), answered, used


def main() -> None:
    for name in sys.argv[1:]:
        asked, answered, used = run(name)
        extra = sorted(used - STANDARD)
        verdict = 'ok' if asked == answered and not extra else 'LOOK'
        print('%s %s: %d theorems, %d answered, axioms %s%s' % (
            verdict, name, asked, answered, sorted(used & STANDARD), ' OTHER ' + str(extra) if extra else ''), flush=True)


if __name__ == '__main__':
    main()
