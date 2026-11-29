#!/usr/bin/env python3
"""Compare Chinese candidates in two existing sandboxes, before/after a Japanese round trip."""
import argparse
from pathlib import Path
import subprocess

KEYS = ('siys', 'pzwj', 'srfa', 'wojntmsftibusihfsufu', 'wozlxbls',
        'xmzldazidexcgofzchdesufu', 'siyszegedachju', 'niziji',
        'jbds', 'rgns', 'jntmxwbjzihbwomfyiqiqucifj')


def replay(binary, sandbox, shared, schema):
    inputs = '\n'.join((*KEYS, '@jp', *KEYS)) + '\n'
    proc = subprocess.run([binary, sandbox, shared, schema], input=inputs,
                          text=True, encoding='utf-8', capture_output=True, check=True, timeout=60)
    rows = [line.split('\t') for line in proc.stdout.splitlines()]
    if len(rows) != 2 * len(KEYS) + 1 or rows[len(KEYS)] != ['@jp', 'jaroomaji', 'sbzr']:
        raise ValueError('unexpected replay or failed language-switch round trip')
    expected_keys = [*KEYS, '@jp', *KEYS]
    if [row[0] for row in rows] != expected_keys:
        raise ValueError('replay keys mismatch')
    if any(len(row) < 3 or not row[2] for row in rows if row[0] != '@jp'):
        raise ValueError('Chinese replay returned an empty candidate list')
    return [row if row[0] == '@jp' else [row[0], *row[2:]] for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('replay', 'baseline', 'modified', 'shared'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    baseline, modified = a.baseline.resolve(), a.modified.resolve()
    root = Path(__file__).resolve().parents[2]
    if baseline == modified or baseline == root or modified == root:
        parser.error('provide two different sandboxes, never the live Rime directory')
    for schema in ('sbzr', 'sbzr_nova'):
        for directory in (baseline, modified):
            if not (directory / 'build' / (schema + '.schema.yaml')).is_file():
                parser.error(f'{schema}: missing compiled schema')
        before, after = [replay(a.replay.resolve(), directory, a.shared.resolve(), schema)
                         for directory in (baseline, modified)]
        if before != after:
            raise ValueError(f'{schema}: candidate or language-switch regression')
        print(f'{schema}: {2 * len(KEYS)} candidate lists identical; Japanese round trip passed')


if __name__ == '__main__':
    main()
