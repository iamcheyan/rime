#!/usr/bin/env python3
"""Do not accept aggregate accuracy improvements that lose actual user examples."""
import argparse
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('replay', 'sandbox', 'shared'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    root = HERE.parents[1]
    sandbox = args.sandbox.resolve()
    if sandbox == root or not (sandbox / 'build/sbzr.schema.yaml').is_file():
        parser.error('provide a compiled isolated sandbox')
    cases = [line.split('\t') for line in (HERE / 'chinese_regressions.tsv').read_text().splitlines()
             if line and not line.startswith('#')]
    result = subprocess.run([str(args.replay.resolve()), str(sandbox), str(args.shared.resolve()), 'sbzr'],
                            input=''.join(key + '\n' for key, _ in cases), text=True,
                            encoding='utf-8', capture_output=True, check=True, timeout=30)
    if any(line.startswith('E') for line in result.stderr.splitlines()):
        raise RuntimeError(result.stderr)
    top1 = screen = 0
    for (key, expected), line in zip(cases, result.stdout.splitlines(), strict=True):
        fields = line.split('\t')
        if fields[0] != key:
            raise ValueError('replay input mismatch')
        head = fields[2:3]
        top1 += head == [expected]
        screen += expected in fields[2:8]
        print(f'{key}: expected {expected}; top1={head}; rank={fields[2:].index(expected)+1 if expected in fields[2:] else None}')
    print(f'User regressions: top1={top1}/{len(cases)}, top6={screen}/{len(cases)}')
    return 0 if top1 == len(cases) else 2


if __name__ == '__main__':
    raise SystemExit(main())
