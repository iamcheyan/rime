#!/usr/bin/env python3
"""Test whether alternate clause breaks recover missing complete candidates."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import subprocess
import tempfile

from ajimee import PUNCT


def run(engine, manifest, requests):
    with tempfile.TemporaryDirectory(prefix='jp-split-') as cwd:
        output = subprocess.run([engine, 'daemon', '--emit-alignment', '--manifest', manifest],
                                input=''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in requests),
                                encoding='utf-8', capture_output=True, check=True, timeout=120, cwd=cwd)
    ready, *rows = map(json.loads, output.stdout.splitlines())
    if not ready.get('ready') or any(row['id'] != req['id'] for row, req in zip(rows, requests, strict=True)):
        raise RuntimeError('unexpected engine response')
    return rows


def boundaries(reading, candidate, alignment):
    # Restrict split points to plausible clause endings in the model surface,
    # followed by the same kana in the reading. Avoid cutting a kanji reading.
    markers = ('ました', 'でした', 'ですが', 'ますが', 'したが', 'ながら', 'けれど',
               'ので', 'から', 'して', 'って', 'いて', 'たら', 'ため', 'には')
    core = []
    if len(candidate) != len(alignment):
        return core
    for i, cut in enumerate(alignment[1:], 1):
        if not 8 <= cut <= len(reading) - 8 or not alignment[i - 1] < cut:
            continue
        if any(candidate[:i].endswith(m) and reading[:cut].endswith(m) for m in markers):
            core.append((abs(cut - len(reading) / 2), cut, i))
    return [(cut, i) for _, cut, i in sorted(core)[:2]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('engine', 'manifest', 'dataset'):
        p.add_argument(arg, type=Path)
    p.add_argument('--context-rows', action='store_true')
    p.add_argument('--prefix-candidates', type=int, choices=(1, 3), default=1,
                   help='take clause boundaries from the top one or three whole candidates')
    options = p.parse_args()
    engine, manifest = (p.resolve() for p in (options.engine, options.manifest))
    hira = str.maketrans({cp: cp - 96 for cp in range(0x30A1, 0x30F7)})
    source = [r for r in json.loads(options.dataset.read_text()) if bool(r['context_text']) == options.context_rows]
    requests = [{'id': i, 'reading': PUNCT.sub('', row['input']).translate(hira)} for i, row in enumerate(source)]
    targets = [{PUNCT.sub('', s) for s in row['expected_output']} for row in source]
    baseline = run(engine, manifest, requests)
    suffixes, prefixes, owners = [], [], []
    for req, row in zip(requests, baseline, strict=True):
        reading = req['reading']
        seen = set()
        n = options.prefix_candidates
        for candidate, alignment in zip(row['candidates'][:n], row['candidate_reading_pos'][:n], strict=True):
            for cut, index in boundaries(reading, candidate, alignment):
                prefix = candidate[:index]
                if (cut, prefix) in seen:
                    continue
                seen.add((cut, prefix))
                suffixes.append({'id': len(suffixes), 'reading': reading[cut:], 'context': prefix})
                prefixes.append(prefix)
                owners.append(req['id'])
    variants = run(engine, manifest, suffixes) if suffixes else []
    merged = [list(row['candidates'][:6]) for row in baseline]
    split_present = set(owners)
    counts = Counter(cases=len(baseline), split_cases=len(split_present), suffix_requests=len(variants))
    for i, prefix, row in zip(owners, prefixes, variants, strict=True):
        merged[i].extend(prefix + tail for tail in row['candidates'][:3])
    for i, (expected, row, candidates) in enumerate(zip(targets, baseline, merged, strict=True)):
        original = row['candidates'][:6]
        counts['baseline_top1'] += row['candidates'][0] in expected
        counts['baseline_top6'] += bool(expected.intersection(original))
        counts['whole_top20'] += bool(expected.intersection(row['candidates'][:20]))
        counts['combined_coverage'] += bool(expected.intersection(candidates))
        counts['new_beyond_whole_top20'] += bool(expected.intersection(candidates)) and not expected.intersection(row['candidates'][:20])
        # Prototype selecting the best suffix at the most central split.
        pick = candidates[len(original)] if i in split_present else original[0]
        counts['split_first_top1'] += pick in expected
    if variants:
        times = sorted(row['engine_ms'] for row in variants)
        counts['extra_request_p95_ms'] = round(times[math.ceil(len(times) * .95) - 1], 3)
    print(json.dumps(counts))


if __name__ == '__main__':
    main()
