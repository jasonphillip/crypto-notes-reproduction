#!/usr/bin/env python3
"""Turns results/papers.jsonl into a table, one row per note.

usage: python3 collate.py REPO RESULTS_JSONL [--markdown | --tsv | --summary]

A note counts as passed only when the repo's check.py exited with status 0. The title is the first heading of the
note's own README. Theorem counts are the PASS lines that check.py printed.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any


def notes(repo: Path) -> dict[str, tuple[int, str]]:
    """Maps a paper's name to its number and the title in its README."""
    lean = repo / 'notes' / '000017-index-of-encryption-and-complexity-notes' / 'lean'
    found: dict[str, tuple[int, str]] = {}
    for name, rel in json.loads((lean / 'projects.json').read_text()).items():
        folder = (lean / rel).resolve().parent
        first = (folder / 'README.md').read_text().splitlines()[0]
        found[name] = (int(folder.name[:6]), re.sub(r'^#\s*\d+:\s*', '', first).strip())
    return found


def load(path: Path) -> dict[str, dict[str, Any]]:
    """The latest record for each paper."""
    latest: dict[str, dict[str, Any]] = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                latest[rec['name']] = rec
    return latest


def from_log(logs: Path, name: str) -> dict[str, int]:
    """What check.py reported: modules built, the size of what a reader has to trust, declarations replayed."""
    text = (logs / (name + '.log')).read_text(errors='replace') if (logs / (name + '.log')).exists() else ''
    built = [int(n) for n in re.findall(r'^built \d+ of (\d+) modules', text, re.M)]
    trusted = re.findall(r'^TRUSTED (\d+) files, (\d+) lines', text, re.M)
    library = re.findall(r'^LIBRARY (\d+) files, (\d+) lines', text, re.M)
    return {'modules': max(built, default=0),
            'trusted_lines': sum(int(n) for _, n in trusted), 'library_lines': max((int(n) for _, n in library), default=0),
            'controls': len(re.findall(r'^CONTROL .* was rejected', text, re.M)),
            'replayed': sum(int(n) for n in re.findall(r'\((\d+) declarations replayed\)', text))}


def minutes(seconds: float | None) -> str:
    return '' if seconds is None else '%.1f' % (seconds / 60)


def main() -> None:
    repo, results = Path(sys.argv[1]), Path(sys.argv[2])
    mode = sys.argv[3] if len(sys.argv) > 3 else '--summary'
    known, recs = notes(repo), load(results)
    rows = sorted((known[name][0], known[name][1], name, rec) for name, rec in recs.items() if name in known)
    passed = [r for r in rows if r[3]['exit'] == 0]
    if mode == '--summary':
        print('checked %d of %d notes; passed %d; not passed %d' % (len(rows), len(known), len(passed), len(rows) - len(passed)))
        print('theorems passed: %d; wall minutes summed: %.0f; processor hours: %.1f' % (
            sum(r[3]['pass_lines'] for r in passed), sum(r[3]['wall_s'] for r in rows) / 60,
            sum(r[3]['cpu_s'] or 0 for r in rows) / 3600))
        logs = results.parent.parent / 'logs' / 'papers'
        seen = [from_log(logs, name) for _, _, name, _ in passed]
        print('modules built: %d; declarations replayed in the kernel: %d; planted faults rejected: %d' % (
            sum(x['modules'] for x in seen), sum(x['replayed'] for x in seen), sum(x['controls'] for x in seen)))
        print('lines a reader has to trust, per note (statements and definitions): total %d, median %d' % (
            sum(x['trusted_lines'] for x in seen), sorted(x['trusted_lines'] for x in seen)[len(seen) // 2] if seen else 0))
        for number, _, name, rec in rows:
            if rec['exit'] != 0:
                print('NOT PASSED %06d %s exit=%s last=%s' % (number, name, rec['exit'], rec['last_line']))
    elif mode == '--tsv':
        print('note\tname\ttitle\tresult\ttheorems\tlemmas_proof_only\twall_min\tcpu_min\tpeak_mb\tstarted_utc')
        for number, title, name, rec in rows:
            print('\t'.join([str(number), name, title, 'pass' if rec['exit'] == 0 else 'fail (exit %s)' % rec['exit'],
                             str(rec['pass_lines']), str(rec['proof_only_lines']), minutes(rec['wall_s']), minutes(rec['cpu_s']),
                             str(rec['max_rss_mb']), rec['started']]))
    else:
        print('| Note | Result | Theorems | Minutes | Title |')
        print('|---:|:---|---:|---:|:---|')
        for number, title, name, rec in rows:
            link = '[%d](https://github.com/anthropics/crypto-notes/tree/main/notes/%06d-%s)' % (number, number, name)
            print('| %s | %s | %d | %s | %s |' % (link, 'pass' if rec['exit'] == 0 else 'fail', rec['pass_lines'],
                                               minutes(rec['wall_s']), title.replace('|', '\\|')))


if __name__ == '__main__':
    main()
