#!/usr/bin/env python3
"""Export observed exact-code edges, without targets, to the offline decoder."""
import argparse
from pathlib import Path
import re


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('trace', 'keys', 'output'):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    selected = a.keys.read_text().splitlines()
    if len(selected) != len(set(selected)) or any(not re.fullmatch('[a-z]{8,112}', k) for k in selected):
        p.error('keys must be unique ASCII input strings')
    graphs = {}
    current = None
    for line in a.trace.open(encoding='utf-8'):
        if not line.startswith('sbzr-trace\t'):
            continue
        _, kind, *fields = line.rstrip('\n').split('\t')
        if kind == 'begin':
            current = fields[0]
            if current in selected:
                graphs[current] = set()
        elif kind == 'edge' and current in selected:
            end, start, *texts = fields
            start, end = int(start), int(end)
            if not 0 <= start < end <= len(current):
                raise ValueError('invalid edge position')
            for text in texts:
                if re.fullmatch('[\u4e00-\u9fff]{1,32}', text):
                    graphs[current].add((start, end, text))
    with a.output.open('x', encoding='utf-8') as out:
        for key in selected:
            if key not in graphs:
                raise ValueError(f'no trace for {key}')
            out.write('begin\t' + key + '\n')
            for start, end, text in sorted(graphs[key]):
                out.write(f'edge\t{start}\t{end}\t{text}\n')
            out.write('end\n')
    print(f'{len(selected)} lattices; reference text not exported')


if __name__ == '__main__':
    main()
