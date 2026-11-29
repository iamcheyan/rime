#!/usr/bin/env python3
"""Replay AJIMEE JWTD kana input through jaroomaji, without supplying left context."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess

SYLLABLES = dict(zip(
    'アイウエオ カキクケコ ガギグゲゴ サシスセソ ザジズゼゾ タチツテト ダヂヅデド ナニヌネノ ハヒフヘホ バビブベボ パピプペポ マミムメモ ヤユヨ ラリルレロ ワヲン ー'.replace(' ', ''),
    'a i u e o ka ki ku ke ko ga gi gu ge go sa shi su se so za ji zu ze zo ta chi tsu te to da di du de do na ni nu ne no ha hi fu he ho ba bi bu be bo pa pi pu pe po ma mi mu me mo ya yu yo ra ri ru re ro wa wo nn -'.split(), strict=True))
for kana, head in zip('キギシジチニヒビピミリ', ['ky', 'gy', 'sh', 'j', 'ch', 'ny', 'hy', 'by', 'py', 'my', 'ry'], strict=True):
    for small, vowel in zip('ャュョ', 'auo', strict=True):
        SYLLABLES[kana + small] = head + vowel
SYLLABLES.update({'ティ': 'thi', 'ディ': 'dhi', 'ファ': 'fa', 'フィ': 'fi', 'フェ': 'fe', 'フォ': 'fo',
                  'ウィ': 'wi', 'ウェ': 'we', 'ウォ': 'who', 'ジェ': 'je', 'チェ': 'che', 'デュ': 'dhu',
                  'ヴ': 'vu', 'ヴァ': 'va', 'ヴィ': 'vi', 'ヴェ': 've', 'ヴォ': 'vo'})
PUNCT = re.compile(r'[\s、。？！!?，,．（）()「」『』【】・：；…]')


def romaji(kana):
    out = []
    i = 0
    while i < len(kana):
        if kana[i] == 'ッ':
            out.append(None)
            i += 1
            continue
        piece = kana[i:i + 2]
        if piece not in SYLLABLES:
            piece = kana[i]
        out.append(SYLLABLES[piece])
        i += len(piece)
    return ''.join((out[j + 1][0] if j + 1 < len(out) and out[j + 1] else 'xtu') if part is None else part
                   for j, part in enumerate(out))


def verify_frozen(provenance, paths):
    raw = provenance.read_bytes()
    manifest = json.loads(raw.decode('utf-8'))
    found = {}
    for group, path in zip(('daily', 'long'), paths, strict=True):
        data = path.read_bytes()
        entry = manifest['files'][group + '.tsv']
        digest = hashlib.sha256(data).hexdigest()
        count = sum(bool(line and not line.startswith('#')) for line in data.decode('utf-8').splitlines())
        if digest != entry['sha256'] or count != entry['cases']:
            raise ValueError(f'{group}: frozen suite hash or row count mismatch')
        found[group] = {'sha256': digest, 'cases': count}
    return {'provenance_sha256': hashlib.sha256(raw).hexdigest(), 'files': found}


def validate_timings(times, count):
    if len(times) != count or any(not math.isfinite(t) or t < 0 for t in times):
        raise ValueError('missing, negative or non-finite per-key timings')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('replay', 'sandbox', 'shared', 'report'):
        p.add_argument(name, type=Path)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--dataset', type=Path, help='AJIMEE evaluation_items.json')
    source.add_argument('--release', nargs=2, type=Path, metavar=('DAILY_TSV', 'LONG_TSV'),
                        help='score frozen romaji/expected TSV suites instead of the public stress test')
    p.add_argument('--context-rows', action='store_true',
                   help='evaluate the other AJIMEE split, still without feeding its left context')
    p.add_argument('--min-kana', type=int, default=1, help='minimum reading length after removing punctuation')
    p.add_argument('--include-candidates', action='store_true',
                   help='include keys, reference answers and candidates for local error analysis')
    p.add_argument('--provenance', type=Path, help='freeze_acceptance provenance.json; verifies both release suites')
    a = p.parse_args()
    if a.release and 'RIME_REPLAY_REFRESH_MS' in os.environ:
        p.error('post-key refresh is diagnostic only; unset RIME_REPLAY_REFRESH_MS for --release')
    if a.provenance and not a.release:
        p.error('--provenance requires --release')
    frozen = None
    if a.provenance:
        try:
            frozen = verify_frozen(a.provenance, a.release)
        except (ValueError, KeyError, OSError) as error:
            p.error(str(error))
    if a.min_kana < 1 or (a.release and (a.context_rows or a.min_kana != 1)):
        p.error('--context-rows and --min-kana apply only to --dataset; length must be positive')
    sandbox = a.sandbox.resolve()
    live = Path(__file__).resolve().parents[2]
    if sandbox == live or not (sandbox / 'build/jaroomaji.schema.yaml').is_file():
        p.error('use a compiled isolated sandbox')
    cases, skipped = [], []
    suites = {}
    if a.release:
        seen = set()
        for group, path, minimum, threshold in zip(('daily', 'long'), a.release, (200, 60), (95, 90), strict=True):
            start = len(cases)
            for line in path.read_text(encoding='utf-8').splitlines():
                if not line or line.startswith('#'):
                    continue
                keys, answers = line.split('\t')
                if not re.fullmatch(r'[a-z-]{1,1000}', keys) or keys in seen or not all(answers.split('|')):
                    p.error(f'{path}: invalid or repeated input {keys!r}')
                seen.add(keys)
                cases.append((f'{group}:{len(cases)-start+1}', keys, answers.split('|')))
            if len(cases) - start < minimum:
                p.error(f'{path}: requires at least {minimum} distinct cases')
            suites[group] = (start, len(cases), threshold)
    for row in ([] if a.release else json.loads(a.dataset.read_text(encoding='utf-8'))):
        if bool(row['context_text']) != a.context_rows:
            continue
        kana = PUNCT.sub('', row['input'])
        if len(kana) < a.min_kana:
            continue
        try:
            keys = romaji(kana)
        except KeyError as e:
            skipped.append({'index': row['index'], 'unsupported': e.args[0]})
            continue
        cases.append((row['index'], keys, [PUNCT.sub('', t) for t in row['expected_output']]))
    if not cases:
        p.error('no usable cases')
    result = subprocess.run([str(a.replay.resolve()), str(sandbox), str(a.shared.resolve()), 'jaroomaji'],
                            input=''.join(keys + '\n' for _, keys, _ in cases),
                            text=True, encoding='utf-8', capture_output=True, check=True, timeout=180,
                            env={**os.environ, 'RIME_REPLAY_KEY_TIMES': '1'})
    times = [float(s.split('\t')[1]) for s in result.stderr.splitlines() if s.startswith('key-ms\t')]
    validate_timings(times, sum(len(keys) for _, keys, _ in cases))
    if frozen != (verify_frozen(a.provenance, a.release) if a.provenance else None):
        raise ValueError('frozen provenance changed during replay')
    rows = []
    for (index, keys, expected), line in zip(cases, result.stdout.splitlines(), strict=True):
        fields = line.split('\t')
        if fields[0] != keys:
            raise RuntimeError(f'{index}: mismatched replay keys')
        cand = fields[2:]
        rows.append({'index': index, 'top1': bool(cand and cand[0] in expected),
                     'top6': any(t in expected for t in cand[:6]), 'top30': any(t in expected for t in cand[:30])})
        if a.include_candidates:
            rows[-1].update(keys=keys, expected=expected, candidates=cand)
    summary = {k: sum(row[k] for row in rows) for k in ('top1', 'top6', 'top30')}
    def p95(samples):
        return sorted(samples)[math.ceil(.95 * len(samples)) - 1]

    summary.update(cases=len(rows), skipped=len(skipped), keys=len(times), p95_key_ms=p95(times))
    if suites:
        summary['suites'] = {}
        offset = 0
        for group, (start, end, threshold) in suites.items():
            hits = sum(row['top1'] for row in rows[start:end])
            count = sum(len(keys) for _, keys, _ in cases[start:end])
            key_p95 = p95(times[offset:offset + count])
            offset += count
            summary['suites'][group] = {'top1': hits, 'cases': end - start, 'p95_key_ms': key_p95,
                                       'passed': hits * 100 >= threshold * (end - start) and key_p95 <= 20}
        summary['accuracy_latency_passed'] = (summary['p95_key_ms'] <= 20 and
                                               all(s['passed'] for s in summary['suites'].values()))
    with a.report.open('x', encoding='utf-8') as f:
        json.dump({'summary': summary, 'rows': rows, 'skipped': skipped, 'frozen': frozen}, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary))
    return 2 if suites and not summary['accuracy_latency_passed'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
