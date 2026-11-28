#!/usr/bin/env python3
"""Compare repeated real Space commits, not candidate inspection results."""
import argparse
from pathlib import Path


def read(path):
    rows = [line.split('\t') for line in path.read_text(encoding='utf-8').splitlines()]
    if any(len(row) != 4 for row in rows):
        raise ValueError(f'{path}: expected actual Space commit records')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', type=Path)
    parser.add_argument('runs', type=Path, nargs='+')
    args = parser.parse_args()
    cases = [line.split('\t') for line in args.cases.read_text(encoding='utf-8').splitlines()
             if line and not line.startswith('#')]
    runs = [read(path) for path in args.runs]
    for path, run in zip(args.runs, runs):
        if len(run) != len(cases) or any(row[0] != case[1] for row, case in zip(run, cases)):
            raise ValueError(f'{path}: case mismatch')
    for group in sorted({case[0] for case in cases}):
        indices = [i for i, case in enumerate(cases) if case[0] == group]
        counts = [sum(run[i][3] == cases[i][2] for i in indices) for run in runs]
        consistent = sum(len({run[i][3] for run in runs}) == 1 for i in indices)
        always_correct = sum(all(run[i][3] == cases[i][2] for run in runs) for i in indices)
        print(f'{group}: n={len(indices)} correct_per_run={counts} '
              f'consistent_commits={consistent} always_correct={always_correct}')


if __name__ == '__main__':
    main()
