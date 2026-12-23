#!/usr/bin/env python3
"""Writes queue.txt: the notes that the index features first, then the rest from the smallest Lean project to the largest.

The four notes whose replay needs the most memory by the repo's own README (21, 24, 25, 88) go last.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

repo = Path(sys.argv[1])
lean = repo / 'notes' / '000017-index-of-encryption-and-complexity-notes' / 'lean'
projects: dict[str, str] = json.loads((lean / 'projects.json').read_text())
featured = [139, 140, 141, 142, 94, 95, 96, 97, 20, 19]
heavy = [18, 21, 24, 25, 88]

rows: list[tuple[int, int, str]] = []
for name, rel in projects.items():
    folder = (lean / rel).resolve()
    number = int(folder.parent.name[:6])
    files = sum(1 for _ in folder.rglob('*.lean'))
    rows.append((number, files, name))

by_number = {n: (f, name) for n, f, name in rows}
order = [n for n in featured]
order += [n for n, f, _ in sorted(rows, key=lambda r: (r[1], r[0])) if n not in featured and n not in heavy]
order += heavy
lines = ['# name  note  lean_files'] + ['%s %d %d' % (by_number[n][1], n, by_number[n][0]) for n in order]
Path(sys.argv[2]).write_text('\n'.join(lines) + '\n')
print(len(order), 'papers;', sum(f for _, f, _ in rows), 'Lean files in their folders')
