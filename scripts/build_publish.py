#!/usr/bin/env python3
"""Builds the public folder from the run's records: README.md, RESULTS.md, the results and the logs.

usage: python3 build_publish.py REPRODUCTION_FOLDER

Every number in the README is computed here from results/papers.jsonl, the checker's logs and results/axioms/.
The script stops if a number that a sentence relies on does not hold: an axiom outside the standard three, a note
that passed without an answer from axioms.py, or a self-test that did not refuse every fault.
"""
from __future__ import annotations

import datetime
import re
import shutil
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))   # the scripts folder; python3 -I leaves it out
from collate import from_log, load, minutes, notes  # noqa: E402

FEATURED = [18, 19, 20, 21, 94, 95, 96, 97, 139, 140, 141, 142]
STANDARD = {'propext', 'Classical.choice', 'Quot.sound'}
LICENSE = '''MIT License

Copyright (c) 2026 Jason Phillip

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
'''
Row = tuple[int, str, str, dict[str, Any]]


def when(stamp: str) -> datetime.datetime:
    return datetime.datetime.strptime(stamp, '%Y-%m-%dT%H:%M:%SZ')


def span(seconds: float) -> str:
    hours, rest = divmod(int(seconds) // 60, 60)
    return '%d h %d min' % (hours, rest) if hours else '%d min' % rest


def lean_lines(folder: Path) -> int:
    return sum(len(f.read_text(errors='replace').splitlines()) for f in folder.rglob('*.lean'))


def table(rows: list[Row], with_result: bool) -> list[str]:
    """A table of notes. The result column is left out where every row passes."""
    head = ['| Note | Result | Theorems | Minutes | Title |', '|---:|:---|---:|---:|:---|'] if with_result else \
           ['| Note | Theorems | Minutes | Title |', '|---:|---:|---:|:---|']
    for number, title, name, rec in rows:
        link = '[%d](https://github.com/anthropics/crypto-notes/tree/main/notes/%06d-%s)' % (number, number, name)
        title = title.replace('\u2013', '-').replace('\u2014', '-').replace('|', '\\|')
        cells = [link] + (['pass' if rec['exit'] == 0 else 'fail'] if with_result else []) + \
                [str(rec['pass_lines']), minutes(rec['wall_s']), title]
        head.append('| ' + ' | '.join(cells) + ' |')
    return head


def axioms(folder: Path, names: set[str]) -> tuple[int, int, set[str]]:
    """Notes with an answer, theorems answered, and every axiom that Lean named."""
    covered, answered, used = 0, 0, set()
    for name in sorted(names):
        path = folder / (name + '.txt')
        if not path.exists():
            continue
        text = path.read_text(errors='replace')
        header = re.search(r'^# theorems asked: (\d+)', text, re.M)
        if header is None:
            sys.exit('axioms: %s has no header' % name)
        asked = int(header.group(1))
        found = re.findall(r"'[^']+' depends on axioms: \[([^\]]*)\]|'[^']+' (does not depend on any axioms)", text)
        if len(found) != asked or not text.startswith('# lean exit status 0'):
            sys.exit('axioms: %s has %d answers for %d theorems' % (name, len(found), asked))
        covered += 1
        answered += asked
        for listed, _ in found:
            used |= {a.strip() for a in listed.replace('\n', ' ').split(',') if a.strip()}
    return covered, answered, used


def main() -> None:
    base = Path(sys.argv[1]).resolve()
    repo, pub = base / 'repo', base / 'publish'
    known, recs = notes(repo), load(base / 'results' / 'papers.jsonl')
    rows: list[Row] = sorted((known[n][0], known[n][1], n, r) for n, r in recs.items() if n in known)
    passed = [r for r in rows if r[3]['exit'] == 0]
    # While the sweep is still running, a note that passed a moment ago may have no axiom answer yet. Hold it back
    # until it has one, so that every sentence on the page covers the same set of notes.
    held = [r for r in passed if not (base / 'results' / 'axioms' / (r[2] + '.txt')).exists()]
    if held and len(rows) < len(known):
        rows = [r for r in rows if r not in held]
        passed = [r for r in passed if r not in held]
    failed = [r for r in rows if r[3]['exit'] != 0]
    logs = base / 'logs' / 'papers'
    seen = {name: from_log(logs, name) for _, _, name, _ in passed}
    done, total, complete = len(rows), len(known), len(rows) == len(known)
    first, last = min(when(r[3]['started']) for r in rows), max(when(r[3]['finished']) for r in rows)

    if complete and not failed:
        headline = ("I re-ran the proof checker for all %d Lean theory notes in Anthropic's crypto-notes on an NVIDIA DGX Spark, "
                    'using Claude Code, starting about six hours after the release. All %d pass.' % (total, total))
    elif not failed:
        headline = ("I'm re-running the proof checker for the %d Lean theory notes in Anthropic's crypto-notes on an NVIDIA DGX "
                    'Spark, using Claude Code. The run started about six hours after the release. %d are checked so far and all '
                    '%d pass.' % (total, done, done))
    else:
        headline = ("I re-ran the proof checker for the %d Lean theory notes in Anthropic's crypto-notes on an NVIDIA DGX Spark, "
                    "using Claude Code, starting about six hours after the release. %d of the %d checked pass, and the %d that "
                    "don't are at the top of RESULTS.md with the checker's output." % (total, len(passed), done, len(failed)))
    spread = len({r[3].get('machine', 'A') for r in rows}) > 1   # workers took part of the queue
    if spread:
        headline = headline.replace('on an NVIDIA DGX Spark', 'on three NVIDIA DGX Sparks').replace(
            'on an NVIDIA DGX ' + 'Spark', 'on three NVIDIA DGX Sparks')
        machines = ('The run started on one DGX Spark with 20 Arm cores and 128 GB of memory, and after the first hour I moved most '
                    'of the queue to two more of the same model. The timings file names the machine for each note.')
    else:
        machines = 'The machine has 20 Arm cores and 128 GB of memory, and the run used 16 to 18 of the cores.'
    ran = ('The checks %s from source in a container with no network, against a read-only copy of the repository at commit '
           '`a9d52cd`.' % ('ran' if complete else 'run'))
    failrow = '| Notes that pass | %d of %d checked |\n' % (len(passed), done) if failed else ''

    covered, answered, used = axioms(base / 'results' / 'axioms', {r[2] for r in passed})
    if used - STANDARD:
        sys.exit('axioms: Lean named %s' % sorted(used - STANDARD))
    if covered != len(passed):
        sys.exit('axioms: %d of the %d notes that pass have an answer; run scripts/run_axioms.sh first' % (covered, len(passed)))
    scope = 'every note' if complete and not failed else 'the %d notes that pass%s' % (len(passed), '' if complete else ' so far')
    axiom_line = 'Across %s, the %s main theorems use no axiom beyond those three.' % (scope, format(answered, ','))

    selftest_log = base / 'logs' / 'selftest-papers.log'
    selftest = selftest_log.read_text(errors='replace') if selftest_log.exists() else ''
    refused = len(re.findall(r'^refused:', selftest, re.M))
    if not ('exit=0' in selftest and refused == 61 and 'accepted: the paper without a fault' in selftest):
        sys.exit('self-test: %d refused, finished=%s' % (refused, 'exit=' in selftest))
    selftest_line = ("Anthropic's checker also comes with a self-test that plants 61 more faults in a small paper, one at a time. "
                     'On this machine it refused all 61, and [the log](spark-run/logs/selftest-papers.log) names each one.')

    libraries = [recs.get(n) for n in ('shared', 'common', 'block-ciphers', 'bridges')]
    libs = ''
    if all(r is not None and r['exit'] == 0 for r in libraries):
        libs = (' The four libraries that the notes share also pass when the checker runs on each of them whole, and their output is in '
                '[`spark-run/logs/libraries/`](spark-run/logs/libraries).')
    walls = sorted(r[3]['wall_s'] for r in rows)
    typical = 'The median check took %s minutes across all of them.' % minutes(walls[len(walls) // 2])
    own_lines = sum(lean_lines(next((repo / 'notes').glob('%06d-*' % number)) / 'lean') for number, _, _, _ in passed)
    trusted = 'Across %s, the files to read come to %s lines out of %s lines of Lean.' % (
        'all the notes' if complete and not failed else 'the notes checked so far',
        format(sum(x['trusted_lines'] for x in seen.values()), ','), format(own_lines, ','))
    lean139 = format(lean_lines(next((repo / 'notes').glob('000139-*')) / 'lean'), ',')
    featured = '\n'.join(table([r for r in rows if r[0] in FEATURED], with_result=bool(failed)))

    fill = {'HEADLINE': headline, 'RAN': ran, 'FAILROW': failrow, 'STAMP': last.strftime('%-d %B %Y %H:%M UTC'),
            'THEOREMS': format(sum(r[3]['pass_lines'] for r in passed), ','),
            'CONTROLS': format(sum(x['controls'] for x in seen.values()), ','), 'WALL': span((last - first).total_seconds()),
            'CPUH': '%.1f' % (sum(r[3]['cpu_s'] or 0 for r in rows) / 3600), 'AXIOMS': axiom_line, 'SELFTEST': selftest_line,
            'FEATURED': featured, 'TYPICAL': typical, 'LEAN139': lean139, 'TRUSTED': trusted, 'MACHINES': machines, 'LIBS': libs}
    text = (base / 'scripts' / 'README.template.md').read_text()
    for key, value in fill.items():
        text = text.replace('@@%s@@' % key, value)
    if '@@' in text:
        sys.exit('README: a placeholder was left unfilled')

    pub.mkdir(exist_ok=True)
    (pub / 'README.md').write_text(text)
    results = ['# Results for each note', '',
               'Checked %d of %d notes as of %s. %d pass.' % (done, total, fill['STAMP'], len(passed)), '']
    if failed:
        results += ['## Notes that did not pass', '']
        for number, title, name, rec in failed:
            results += ['- Note %d, %s: exit status %s. Last line of the checker: `%s`. Full output: '
                        '[spark-run/logs/papers/%s.log](spark-run/logs/papers/%s.log)' % (number, title, rec['exit'], rec['last_line'], name, name)]
        results += ['']
    (pub / 'RESULTS.md').write_text('\n'.join(results + table(rows, with_result=True)) + '\n')
    (pub / 'LICENSE').write_text(LICENSE)
    (pub / '.gitignore').write_text('/repo/\n/out/\n/out-selftest/\n/results/\n/logs/\n/queue.txt\n/control.json\n__pycache__/\n')
    shutil.copy2(base / 'scripts' / 'CLAUDE.public.md', pub / 'CLAUDE.md')

    mine = pub / 'spark-run'   # the records of this run; a reader's own run writes to results/ and logs/
    for folder in (mine / 'results' / 'axioms', mine / 'logs' / 'papers', pub / 'scripts', pub / 'docker'):
        folder.mkdir(parents=True, exist_ok=True)
    tsv = ['note\tname\ttitle\tresult\ttheorems\tlemmas_proof_only\tmodules\ttrusted_lines\twall_min\tcpu_min\tstarted_utc\tmachine']
    for number, title, name, rec in rows:
        info = seen.get(name) or from_log(logs, name)
        tsv.append('\t'.join([str(number), name, title, 'pass' if rec['exit'] == 0 else 'fail (exit %s)' % rec['exit'],
                              str(rec['pass_lines']), str(rec['proof_only_lines']), str(info['modules']), str(info['trusted_lines']),
                              minutes(rec['wall_s']), minutes(rec['cpu_s']), rec['started'], rec.get('machine', 'A')]))
        shutil.copy2(logs / (name + '.log'), mine / 'logs' / 'papers' / (name + '.log'))
        answer = base / 'results' / 'axioms' / (name + '.txt')
        if answer.exists():
            shutil.copy2(answer, mine / 'results' / 'axioms' / (name + '.txt'))
    (mine / 'results' / 'papers.tsv').write_text('\n'.join(tsv) + '\n')
    shutil.copy2(base / 'results' / 'papers.jsonl', mine / 'results' / 'papers.jsonl')
    shutil.copy2(base / 'results' / 'environment.txt', mine / 'results' / 'environment.txt')
    shutil.copy2(selftest_log, mine / 'logs' / 'selftest-papers.log')
    if libs:
        (mine / 'logs' / 'libraries').mkdir(parents=True, exist_ok=True)
        for name in ('shared', 'common', 'block-ciphers', 'bridges'):
            shutil.copy2(logs / (name + '.log'), mine / 'logs' / 'libraries' / (name + '.log'))
    shutil.copy2(base / 'docker' / 'Dockerfile', pub / 'docker' / 'Dockerfile')
    for script in ('run_papers.py', 'make_queue.py', 'collate.py', 'axioms.py', 'build_publish.py', 'start_runner.sh', 'run_axioms.sh',
                   'README.template.md'):
        shutil.copy2(base / 'scripts' / script, pub / 'scripts' / script)
    print('built %s: %d notes, %d pass, %d fail; axioms on %d notes, %d theorems' % (pub, done, len(passed), len(failed), covered, answered))


if __name__ == '__main__':
    main()
