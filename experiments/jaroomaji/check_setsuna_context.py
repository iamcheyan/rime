#!/usr/bin/env python3
"""Verify committed context using separate compiled Setsuna sandboxes."""
import argparse
from pathlib import Path
import subprocess


def run(replay, sandbox, shared):
    lines = subprocess.check_output(
        [replay, sandbox, shared, 'jaroomaji'], text=True, encoding='utf-8',
        input='shashinwotoru\n@commit\ntoruyounishimasu\n', timeout=20,
    ).splitlines()
    previous, committed, next_ = [line.split('\t') for line in lines]
    assert previous[:1] == ['shashinwotoru']
    assert previous[2] == '写真を撮る'
    assert committed == ['@commit', '写真を撮る']
    assert next_[:1] == ['toruyounishimasu']
    return next_[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('replay', 'shared', 'without_context', 'with_context'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    off = args.without_context.resolve()
    on = args.with_context.resolve()
    live = Path(__file__).resolve().parents[2]
    if off == on or any(p == live or not (p / 'build/jaroomaji.schema.yaml').is_file() for p in (off, on)):
        parser.error('provide two distinct compiled sandboxes')
    without, with_ = (run(args.replay.resolve(), p, args.shared.resolve()) for p in (off, on))
    assert without == '取るようにします', without
    assert with_ == '撮るようにします', with_
    print(f'actual Rime commit -> off: {without}; on: {with_}')


if __name__ == '__main__':
    main()
