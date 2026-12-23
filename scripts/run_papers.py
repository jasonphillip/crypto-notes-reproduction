#!/usr/bin/env python3
"""Runs the notes' own checker (notes/000017-*/lean/check.py) on each paper named in a queue file and records the outcome.

It runs inside the container. Nothing here decides whether a proof is right: the verdict is the exit status and the
output of the repo's check.py, kept whole in logs/papers/NAME.log. One JSON line per run goes to results/papers.jsonl.

Files, all under /work (the reproduction folder on the host):
  queue.txt       one paper name per line (the folder name without its number); read again before every launch
  control.json    {"papers": N, "jobs": N, "pause": bool, "min_free_gb": N, "timeout_h": N}; read again before every launch
  out/            the checker's build folder (OUT), shared by all runs so that libraries are compiled once
"""
from __future__ import annotations

import datetime
import json
import os
import re
import resource
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

WORK = Path('/work')
LEAN_DIR = Path('/repo/notes/000017-index-of-encryption-and-complexity-notes/lean')
QUEUE = WORK / 'queue.txt'
CONTROL = WORK / 'control.json'
RESULTS = WORK / 'results' / 'papers.jsonl'
LOGS = WORK / 'logs' / 'papers'
DEFAULTS: dict[str, Any] = {'papers': 5, 'jobs': 4, 'pause': False, 'min_free_gb': 12, 'timeout_h': 12}
stopping = False


@dataclass
class Run:
    name: str
    proc: subprocess.Popen[bytes]
    log: Path
    file: IO[str]
    start: float
    started: str
    jobs: int


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def control() -> dict[str, Any]:
    c = dict(DEFAULTS)
    try:
        c.update(json.loads(CONTROL.read_text()))
    except (OSError, ValueError):
        pass
    return c


def queue() -> list[str]:
    try:
        lines = QUEUE.read_text().splitlines()
    except OSError:
        return []
    return [line.split()[0] for line in lines if line.strip() and not line.startswith('#')]


def done() -> set[str]:
    names: set[str] = set()
    if RESULTS.exists():
        for line in RESULTS.read_text().splitlines():
            try:
                names.add(json.loads(line)['name'])
            except (ValueError, KeyError):
                pass
    return names


def free_gb() -> float:
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            return int(line.split()[1]) / 1048576
    return 0.0


def tail_counts(log: Path) -> dict[str, Any]:
    text = log.read_text(errors='replace')
    return {'pass_lines': len(re.findall(r'^PASS\b', text, re.M)),
            'proof_only_lines': len(re.findall(r'^PROOF-ONLY\b', text, re.M)),
            'fail_lines': len(re.findall(r'^FAIL\b', text, re.M)),
            'last_line': (text.strip().splitlines() or [''])[-1][:300]}


def launch(name: str, jobs: int) -> Run:
    log = LOGS / (name + '.log')
    env = dict(os.environ, JOBS=str(jobs), OUT=str(WORK / 'out'), PYTHONDONTWRITEBYTECODE='1')
    f = log.open('w')
    f.write('# %s  check.py %s  JOBS=%d\n' % (now(), name, jobs))
    f.flush()
    p = subprocess.Popen([sys.executable, 'check.py', name], cwd=LEAN_DIR, env=env, stdout=f, stderr=subprocess.STDOUT,
                         start_new_session=True)
    return Run(name=name, proc=p, log=log, file=f, start=time.time(), started=now(), jobs=jobs)


def finish(run: Run, status: int, usage: resource.struct_rusage, note: str = '') -> None:
    run.file.close()
    rec: dict[str, Any] = {
        'name': run.name, 'started': run.started, 'finished': now(), 'wall_s': round(time.time() - run.start, 1),
        'exit': os.waitstatus_to_exitcode(status), 'jobs': run.jobs,
        'cpu_s': round(usage.ru_utime + usage.ru_stime, 1), 'max_rss_mb': round(usage.ru_maxrss / 1024), 'note': note}
    rec.update(tail_counts(run.log))
    with RESULTS.open('a') as out:
        out.write(json.dumps(rec) + '\n')
    print('%s %-45s exit=%s wall=%ss pass=%d' % (rec['finished'], rec['name'], rec['exit'], rec['wall_s'], rec['pass_lines']),
          flush=True)


def stop(*_: object) -> None:
    global stopping
    stopping = True


def main() -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    running: dict[int, Run] = {}
    while True:
        # Reap finished checks.
        for pid in list(running):
            got, status, usage = os.wait4(pid, os.WNOHANG)
            if got:
                finish(running.pop(pid), status, usage)
            elif time.time() - running[pid].start > control()['timeout_h'] * 3600:
                os.killpg(pid, signal.SIGKILL)
                _, status, usage = os.wait4(pid, 0)
                finish(running.pop(pid), status, usage, note='stopped by the runner after the time limit')
        if stopping:
            for pid, run in running.items():
                os.killpg(pid, signal.SIGTERM)
                run.file.write('\n# %s interrupted by the runner; no result recorded\n' % now())
            for pid in list(running):
                os.wait4(pid, 0)
            return
        c = control()
        active = {r.name for r in running.values()}
        finished = done()
        todo = [n for n in queue() if n not in finished and n not in active]
        if not todo and not running:
            print(now(), 'queue empty', flush=True)
            return
        if todo and not c['pause'] and len(running) < c['papers'] and free_gb() >= c['min_free_gb']:
            run = launch(todo[0], c['jobs'])
            running[run.proc.pid] = run
            print('%s start %s' % (now(), run.name), flush=True)
            time.sleep(20)   # let its memory use show before the next launch
            continue
        time.sleep(5)


if __name__ == '__main__':
    main()
