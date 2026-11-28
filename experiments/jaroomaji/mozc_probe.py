#!/usr/bin/env python3
"""Compare Mozc whole-composition conversion, without installing an IME."""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile

from ajimee import PUNCT, romaji


STRING = re.compile(r'\(value \. ("(?:[^"\\]|\\.)*")\)')
SESSION = re.compile(r'\(emacs-session-id \. (\d+)\)')
EVENT = re.compile(r'\(emacs-event-id \. (\d+)\)')


def preedit(line):
    _, marker, block = line.partition('(preedit . (')
    if not marker:
        raise ValueError(f'Mozc returned no preedit: {line[:160]}')
    block = block.split('(status .', 1)[0].split('(candidates .', 1)[0].split('(all-candidate-words .', 1)[0]
    values = STRING.findall(block)
    if not values or '(annotation . highlight)' not in block:
        raise ValueError(f'Mozc did not enter conversion: {line[:160]}')
    return ''.join(json.loads(s) for s in values)


def replay(helper, cases):
    with tempfile.TemporaryDirectory(prefix='mozc-benchmark-') as temp:
        with (Path(temp) / 'helper.log').open('w+') as log:
            env = {**os.environ, 'HOME': temp, 'XDG_CONFIG_HOME': temp,
                   'XDG_DATA_HOME': temp, 'XDG_CACHE_HOME': temp, 'XDG_STATE_HOME': temp,
                   'XDG_RUNTIME_DIR': temp}
            proc = subprocess.Popen([helper], cwd=temp, env=env, text=True, encoding='utf-8',
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                                    start_new_session=True)
            event = 0
            try:
                hello = proc.stdout.readline()
                if not hello.startswith('((mozc-emacs-helper . t)'):
                    raise ValueError('Mozc helper did not start')

                def exchange(command):
                    nonlocal event
                    proc.stdin.write(f'({event} {command})\n')
                    proc.stdin.flush()
                    line = proc.stdout.readline()
                    match = EVENT.search(line)
                    if not match or int(match[1]) != event:
                        raise ValueError(f'Unexpected response for event {event}: {line[:160]}')
                    event += 1
                    return line

                for keys, _ in cases:
                    session = SESSION.search(exchange('CreateSession'))
                    if not session:
                        raise ValueError('Missing Mozc session ID')
                    sid = int(session[1])
                    for ch in keys:
                        exchange(f'SendKey {sid} {ord(ch)}')
                    yield preedit(exchange(f'SendKey {sid} space'))
                    exchange(f'DeleteSession {sid}')
            finally:
                proc.stdin.close()
                proc.stdout.close()
                # The server started by the helper may outlive the client.
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                proc.wait(timeout=5)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('helper', type=Path)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--ajimee', type=Path)
    source.add_argument('--tsv', type=Path)
    p.add_argument('--context-rows', action='store_true')
    p.add_argument('--report', type=Path)
    p.add_argument('--rime-audit', type=Path, help='paired ajimee.py --include-candidates report')
    p.add_argument('--suite', choices=('daily', 'long'), help='select one suite from a paired release-format report')
    a = p.parse_args()
    if a.suite and not a.rime_audit:
        p.error('--suite requires --rime-audit')
    if a.context_rows and not a.ajimee:
        p.error('--context-rows requires --ajimee')
    cases = []
    if a.ajimee:
        for row in json.loads(a.ajimee.read_text(encoding='utf-8')):
            if bool(row['context_text']) != a.context_rows:
                continue
            try:
                keys = romaji(PUNCT.sub('', row['input']))
            except KeyError:
                continue
            cases.append((keys, [PUNCT.sub('', t) for t in row['expected_output']]))
    else:
        for line in a.tsv.read_text(encoding='utf-8').splitlines():
            if line and not line.startswith('#'):
                keys, target = line.split('\t')
                if not re.fullmatch('[a-z-]+', keys):
                    p.error(f'invalid keys: {keys!r}')
                cases.append((keys, target.split('|')))
    if not cases:
        p.error('no cases')
    # Bound a wedged helper without changing the user's session.
    def alarm(_number, _frame):
        raise TimeoutError('Mozc benchmark exceeded 120 seconds')

    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(120)
    try:
        results = list(replay(str(a.helper.resolve()), cases))
    finally:
        signal.alarm(0)
    rows = [{'keys': keys, 'top1': result in targets, 'candidate': result, 'expected': targets}
            for (keys, targets), result in zip(cases, results, strict=True)]
    summary = {'cases': len(rows), 'top1': sum(row['top1'] for row in rows)}
    if a.rime_audit:
        audit = json.loads(a.rime_audit.read_text(encoding='utf-8'))['rows']
        if a.suite:
            audit = [row for row in audit if row['index'].startswith(a.suite + ':')]
        pairs = list(zip(rows, audit, strict=True))
        if any(m['keys'] != r['keys'] or set(m['expected']) != set(r['expected']) for m, r in pairs):
            raise ValueError('Mozc and Rime reports do not describe the same inputs/references')
        summary.update(
            rime_top1=sum(r['top1'] for _, r in pairs),
            mozc_recovers_missing_top30=sum(m['top1'] and not r['top30'] for m, r in pairs),
            top1_union_oracle=sum(m['top1'] or r['top1'] for m, r in pairs),
            top30_plus_mozc_top1=sum(m['top1'] or r['top30'] for m, r in pairs),
        )
    if a.report:
        with a.report.open('x', encoding='utf-8') as out:
            json.dump({'summary': summary, 'rows': rows}, out, ensure_ascii=False, indent=2)
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
