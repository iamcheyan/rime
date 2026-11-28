#!/usr/bin/env python3
"""Sandbox-only test of long automatic phrases at short SBZR codes."""
import argparse
from collections import Counter
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('sandbox', type=Path)
    p.add_argument('--max-chars', type=int, choices=(4, 6), default=4)
    p.add_argument('--disable-derived3', action='store_true',
                   help='instead remove only automatic four-to-three-code derivation in sandbox source')
    a = p.parse_args()
    sandbox = a.sandbox.resolve()
    if sandbox == ROOT or sandbox.is_relative_to(ROOT) or ROOT.is_relative_to(sandbox):
        p.error('use an external sandbox, never the live source')
    if a.disable_derived3:
        path = sandbox / 'sbzr.schema.yaml'
        if path.is_symlink() or not path.resolve().is_relative_to(sandbox):
            p.error('unsafe schema path')
        lines = path.read_text(encoding='utf-8').splitlines()
        needle = 'derive/^([a-z]{3})[a-z]$/$1/'
        count = sum(needle in line for line in lines)
        if count != 1:
            p.error('expected exactly one automatic four-to-three-code rule')
        path.write_text('\n'.join(line for line in lines if needle not in line) + '\n', encoding='utf-8')
        print('removed one derived-code rule; explicit short codes unchanged; rebuild sandbox prism next')
        return
    tables = re.findall(r'^  - (\S+)$', (sandbox / 'sbzr.dict.yaml').read_text().split('import_tables:\n', 1)[1], re.M)
    stats = Counter()
    for table in tables:
        if any(s in table for s in ('shortcut', 'userdb', 'zdy')):
            continue
        path = sandbox / (table + '.dict.yaml')
        if path.is_symlink() or not path.resolve().is_relative_to(sandbox):
            p.error(f'unsafe path {path}')
        kept = []
        for line in path.read_text(encoding='utf-8').splitlines():
            row = line.split('\t')
            if (len(row) >= 2 and re.fullmatch('[a-z]{1,4}', row[1])
                    and re.fullmatch('[\u4e00-\u9fff]+', row[0]) and len(row[0]) > a.max_chars):
                stats['removed_rows'] += 1
            else:
                kept.append(line)
        path.write_text('\n'.join(kept) + '\n', encoding='utf-8')
    print(dict(stats))


if __name__ == '__main__':
    main()
