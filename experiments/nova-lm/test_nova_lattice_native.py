#!/usr/bin/env python3
"""Run offline decoder protocol and constraint tests against an explicit binary."""
import argparse
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('model', type=Path)
    args = parser.parse_args()
    fixture = ('begin\tabcdefgh\nedge\t0\t4\t你好\nedge\t4\t8\t世界\nend\n'
               'begin\tijklmnop\nedge\t0\t4\t中国\nend\n'
               'begin\tqrstuvwx\nedge\t0\t4\t的\nedge\t0\t6\t你好\nedge\t6\t8\t世界\nend\n')
    base_env = {k: v for k, v in os.environ.items() if not k.startswith('NOVA_LATTICE_')}

    def run(text, **env):
        return subprocess.run([str(args.binary.resolve()), str(args.model.resolve()), '6'],
                              input=text, text=True, encoding='utf-8', capture_output=True,
                              timeout=30, env={**base_env, **env})

    results = []
    for flags in ({'NOVA_LATTICE_NO_MEMO': '1'}, {}, {'NOVA_LATTICE_PRUNE_DEAD': '1'},
                  {'NOVA_LATTICE_PRUNE_DEAD': '1', 'NOVA_LATTICE_PROGRESS_BEAM': '1'},
                  {'NOVA_LATTICE_PRUNE_DEAD': '1', 'NOVA_LATTICE_PROGRESS_BEAM': '1',
                   'NOVA_LATTICE_TEXT_SLOTS': '1', 'NOVA_LATTICE_STATS': '1'},
                  {'NOVA_LATTICE_PRUNE_DEAD': '1', 'NOVA_LATTICE_PROGRESS_BEAM': '1',
                   'NOVA_LATTICE_TEXT_SLOTS': '1', 'NOVA_LATTICE_REUSE_PREFIXES': '1'},
                  {'NOVA_LATTICE_PRUNE_DEAD': '1', 'NOVA_LATTICE_PROGRESS_BEAM': '1',
                   'NOVA_LATTICE_TEXT_SLOTS': '1', 'NOVA_LATTICE_REUSE_PREFIXES': '1',
                   'NOVA_LATTICE_ADAPT_RESERVE': '1'},
                  {'NOVA_LATTICE_PRUNE_DEAD': '1', 'NOVA_LATTICE_PROGRESS_BEAM': '1',
                   'NOVA_LATTICE_TEXT_SLOTS': '1', 'NOVA_LATTICE_REUSE_PREFIXES': '1',
                   'NOVA_LATTICE_ADAPT_RESERVE': '1', 'NOVA_LATTICE_PREFETCH_FORCED': '1'}):
        result = run(fixture, **flags)
        assert result.returncode == 0, result.stderr
        rows = [line.split('\t') for line in result.stdout.splitlines()]
        assert len(rows) == 3
        assert rows[0][0] == 'abcdefgh' and rows[0][2:] == ['你好世界']
        assert rows[1][0] == 'ijklmnop' and rows[1][2:] == []
        assert rows[2][0] == 'qrstuvwx' and rows[2][2:] == ['你好世界']
        if flags.get('NOVA_LATTICE_STATS'):
            stats = [line.split('\t') for line in result.stderr.splitlines() if line.startswith('lattice-stats\t')]
            assert len(stats) == 3
            for _, paths, created, reused, overflow in stats:
                assert int(paths) == int(created) + int(reused) and int(overflow) == 0
        results.append([(row[0], row[2:]) for row in rows])
    assert all(result == results[0] for result in results[1:])
    repeated = run(fixture * 3, NOVA_LATTICE_REUSE_PREFIXES='1', NOVA_LATTICE_PROGRESS_BEAM='1',
                   NOVA_LATTICE_TEXT_SLOTS='1', NOVA_LATTICE_PRUNE_DEAD='1')
    assert repeated.returncode == 0
    repeated_rows = [line.split('\t') for line in repeated.stdout.splitlines()]
    assert [(r[0], r[2:]) for r in repeated_rows] == results[0] * 3
    for threads in ('1', '2', '4', '6', '8'):
        result = run(fixture, NOVA_LATTICE_THREADS=threads, NOVA_LATTICE_REUSE_PREFIXES='1')
        assert result.returncode == 0
        assert [(r[0], r[2:]) for r in (s.split('\t') for s in result.stdout.splitlines())] == results[0]
    for gap in ('0', '2', '4', '6'):
        result = run(fixture, NOVA_LATTICE_SCORE_GAP=gap, NOVA_LATTICE_PROGRESS_BEAM='1',
                     NOVA_LATTICE_TEXT_SLOTS='1', NOVA_LATTICE_PRUNE_DEAD='1')
        assert result.returncode == 0
        assert [(r[0], r[2:]) for r in (s.split('\t') for s in result.stdout.splitlines())] == results[0]
    for gap in ('-1', '21', 'nan', 'inf', '2x', ''):
        assert run(fixture, NOVA_LATTICE_SCORE_GAP=gap).returncode == 3
    for threads in ('0', '3', '9', '-1', 'abc', '6x'):
        assert run(fixture, NOVA_LATTICE_THREADS=threads).returncode == 3
    accepted = run(fixture, NOVA_LATTICE_DUMP_ACCEPTED='1')
    assert accepted.returncode == 0 and accepted.stdout == fixture
    scoring = run('你好世界\n你好世界\n', NOVA_LATTICE_SCORE_TEXT='1')
    assert scoring.returncode == 0
    lines = [line.split('\t') for line in scoring.stdout.splitlines()]
    assert len(lines) == 2 and lines[0] == lines[1] and lines[0][0] == '你好世界'
    assert float(lines[0][1]) < 0
    for text in ('begin\tabcdefgh\nedge\t0\t4\t你好\n', 'end\n', 'garbage\n'):
        assert run(text).returncode != 0
    print('Native decoder: exact coverage, incomplete graph, dead-edge pruning, cache parity and malformed input PASS')


if __name__ == '__main__':
    main()
