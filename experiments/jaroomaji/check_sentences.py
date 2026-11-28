#!/usr/bin/env python3
"""Check the Japanese sentence, verb form and shortcut release regressions."""
import argparse
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('replay', 'rime_dir', 'shared_dir'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    groups = {}
    for name in ('sentences', 'sentences-holdout', 'verb-forms'):
        groups[name] = [(parts[0], parts[-1].split('|'), 6 if name == 'verb-forms' else 1)
                        for line in (HERE / f'{name}.tsv').read_text(encoding='utf-8').splitlines()
                        if line and not line.startswith('#') for parts in [line.split('\t')]]
    groups['shortcuts and homophones'] = [(key, [text], 1) for key, text in (
        ('kaku', 'ご確認ください'), ('kakunin', '確認します'),
        ('sukosi', '少しお待ちください'), ('kitahe', '北へ'), ('shita', '下'),
        ('okimasu', '置きます'))]
    cases = [case for group in groups.values() for case in group]
    result = subprocess.run([str(args.replay.resolve()), str(args.rime_dir.resolve()),
                             str(args.shared_dir.resolve()), 'jaroomaji'],
                            input=''.join(key + '\n' for key, _, _ in cases),
                            text=True, encoding='utf-8', capture_output=True, check=True, timeout=60)
    rows = iter(result.stdout.splitlines())
    failed = 0
    for group, group_cases in groups.items():
        hits = 0
        for key, targets, limit in group_cases:
            row = next(rows, '').split('\t')
            if row[0] != key:
                raise RuntimeError(f'Expected replay row for {key!r}, got {row!r}')
            if set(targets).intersection(row[2:2 + limit]):
                hits += 1
            else:
                print(f'{key}: expected {targets}, got {row[2:2 + limit]}')
        failed += len(group_cases) - hits
        print(f'{group}: {hits}/{len(group_cases)}')
    if next(rows, None) is not None:
        raise RuntimeError('Unexpected extra replay rows')
    return bool(failed)


if __name__ == '__main__':
    raise SystemExit(main())
