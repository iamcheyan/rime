#!/usr/bin/env python3
"""Generate repeatable offline prefix/edit requests, never using reference text."""
import argparse
from pathlib import Path

from audit_nova_lattice import graphs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graphs', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--limit', type=int, default=30)
    args = parser.parse_args()
    if args.start < 0 or args.limit < 1:
        parser.error('start must be nonnegative and limit positive')
    source = list(graphs(args.graphs).items())[args.start:args.start + args.limit]
    if not source:
        parser.error('empty selection')
    requests = 0
    with args.output.open('x', encoding='utf-8') as out:
        for key, graph in source:
            if len(key) < 8:
                continue
            lengths = list(range(8, len(key) + 1, 2))
            lengths += [len(key), max(8, len(key) - 2), len(key)]
            for end in lengths:
                out.write('begin\t' + key[:end] + '\n')
                for start, edges in sorted(graph.items()):
                    for stop, text in sorted(edges):
                        if stop <= end:
                            out.write(f'edge\t{start}\t{stop}\t{text}\n')
                out.write('end\n')
                requests += 1
    print(f'{len(source)} source graphs, {requests} offline requests (not live Rime typing)')


if __name__ == '__main__':
    main()
