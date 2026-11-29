#!/usr/bin/env python3
"""Generate the SBZR stage-1 layer from the frozen public dictionaries."""

import csv
import hashlib
import io
import json
import math
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = 'analysis/lexicon-quality/'
DICT = 'sbzr.chrome.extension/dicts/'
SUFFIX = '.dict.yaml'
ENTRY = 'sbzr.dict.yaml'
CORE = DICT + 'sbzr.core-rank' + SUFFIX
SHORTCUT = DICT + 'sbzr.shortcut' + SUFFIX
COMMON = DICT + 'sbzr.common-frequency' + SUFFIX
JAPAN = DICT + 'sbzr.extended.japan' + SUFFIX
EARLIER = {'sbzr_common34.dict.yaml', 'sbzr_extra.dict.yaml'}
# Names only: never open either of the personal imports, even if present.
SKIP = {DICT + f'sbzr.userdb{suffix}' + SUFFIX for suffix in ('', '.full')}
MIN, MAX, GAP = 8000, 11999, 200
CODE = re.compile(r'[a-z]+')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    file = ROOT / path
    if file.resolve() != file:
        raise ValueError(f'expected a non-symlink source: {path}')
    return file.read_bytes()


def dict_rows(data):
    """Yield 1-based physical line numbers and TSV fields; keep original bytes for edits."""
    body = False
    for i, line in enumerate(io.StringIO(data.decode('utf-8-sig')), 1):
        if not body:
            body = line.strip() == '...'
        elif line.strip() and not line.lstrip().startswith('#'):
            yield i, line.rstrip('\r\n').split('\t')
    if not body:
        raise ValueError('missing Rime dictionary header terminator')


def tsv_rows(data):
    return list(csv.DictReader(io.StringIO(data.decode('utf-8')), delimiter='\t'))


def map_weights(original, codes):
    """Lower only, using shared tiers for equal original maxima.

    The gap applies only to distinct original tiers competing on an identical
    code. Process tiers from high to low. A tier may not exceed its log score,
    the preceding tier (global monotonicity), or a higher competitor minus 200.
    Where those bounds would require dropping below the band, 8000 wins.
    """
    tiers = defaultdict(list)
    competitors = defaultdict(list)
    for text in sorted(original):
        tiers[original[text]].append(text)
        for code in codes[text]:
            competitors[code].append(text)
    lo, hi = math.log1p(min(tiers)), math.log1p(max(tiers))
    cap = MAX
    weight_by_tier = {}
    highest_processed = {}
    for tier in sorted(tiers, reverse=True):
        current_codes = {code for text in tiers[tier] for code in codes[text]}
        log_score = MIN + round((MAX - MIN) * (math.log1p(tier) - lo) / (hi - lo)) if hi > lo else MIN
        score = min([cap, log_score] + [highest_processed[c] - GAP for c in current_codes if c in highest_processed])
        cap = weight_by_tier[tier] = max(MIN, score)
        highest_processed.update(dict.fromkeys(current_codes, cap))
    mapped = {text: weight_by_tier[tier] for text, tier in original.items()}
    unresolved = []
    for code, texts in sorted(competitors.items()):
        texts.sort(key=lambda text: (-original[text], text))
        for high, low in combinations(texts, 2):
            if original[high] != original[low] and mapped[high] - mapped[low] < GAP:
                unresolved.append((code, high, low, mapped[high], mapped[low]))
    return mapped, unresolved


def first_imports(probes, paths, sources, removed=None):
    """Collect probe hits in import/physical row order; hits[0] is the winner."""
    hits = defaultdict(list)
    removed = removed or {}
    for path in paths:
        for line, fields in dict_rows(sources[path]):
            key = tuple(fields[:2])
            if key in probes and line not in removed.get(path, ()):
                hits[key].append((path, line, fields))
    return hits


def source_tables(paths, baseline):
    """Allow only the frozen public inputs; recover original small tables on reruns."""
    tables, current = {}, {}
    for path in paths:
        if not (path in EARLIER or re.fullmatch(re.escape(DICT) + r'[\w.+-]+\.dict\.yaml', path)) or 'userdb' in path:
            raise ValueError(f'not a public Stage 1 table: {path}')
        content = current[path] = read(path)
        sha256 = baseline['source_sha256'][path]
        if digest(content) != sha256:
            if path not in EARLIER:
                raise ValueError(f'expected frozen baseline input: {path}')
            # The immutable baseline allows a second run to record the same removed rows.
            content = subprocess.check_output(['git', 'show', f"{baseline['rime_base']}:{path}"], cwd=ROOT)
            if digest(content) != sha256:
                raise ValueError(f'could not recover the frozen baseline for {path}')
        tables[path] = content
    return tables, current


def remove_duplicates(probes, paths, sources, current):
    first = first_imports(probes, paths, sources)
    removed = defaultdict(set)
    records = []
    for text, code in sorted(probes):
        for path, line, fields in first[(text, code)]:
            if path not in EARLIER:
                break
            removed[path].add(line)
            records.append({'path': path, 'line': line, 'text': text, 'code': code, 'weight': fields[2]})
    winners = first_imports(probes, paths, sources, removed)
    for key in probes:
        if not winners[key] or winners[key][0][0] not in {CORE, SHORTCUT}:
            raise ValueError(f'unexpected first import for probe {key}: {winners[key][:1]}')
    updates = {}
    for path in sorted(EARLIER):
        after = b''.join(row for i, row in enumerate(sources[path].splitlines(keepends=True), 1) if i not in removed[path])
        if current[path] not in (sources[path], after):
            raise ValueError(f'refusing to overwrite unrelated changes: {path}')
        if current[path] != after:
            updates[path] = after
    return records, winners, updates


def build():
    inputs = {path: read(path) for path in (ENTRY, ANALYSIS + 'baseline-manifest.json',
                                           ANALYSIS + 'probes.tsv', ANALYSIS + 'aliases-baseline.tsv',
                                           'scripts/build_core_rank.py')}
    baseline = json.loads(inputs[ANALYSIS + 'baseline-manifest.json'])
    import_block = inputs[ENTRY].decode('utf-8').split('import_tables:\n', 1)[1].split('\n...', 1)[0]
    imports = [name + SUFFIX for name in re.findall(r'^  - (\S+)$', import_block, re.M)]
    later_layer = DICT + 'sbzr.gap-highfreq' + SUFFIX
    index = imports.index(CORE)
    if (imports.count(CORE) != 1 or imports[index - 1] != DICT + 'sbzr.userdb.full' + SUFFIX
            or imports[index + 1:index + 2] not in ([DICT + 'sbzr.full' + SUFFIX], [later_layer])):
        raise ValueError('expected core-rank after userdb.full and before sbzr.full')
    paths = [path for path in imports if path not in SKIP | {CORE, later_layer}]
    if set(paths) != baseline['source_sha256'].keys() or len(paths) != len(set(paths)):
        raise ValueError('expected the frozen public imports plus core-rank (and optional gap-highfreq)')
    sources, current = source_tables(paths, baseline)
    inputs.update(sources)
    probes = tsv_rows(inputs[ANALYSIS + 'probes.tsv'])
    aliases = tsv_rows(inputs[ANALYSIS + 'aliases-baseline.tsv'])
    probe_keys = {(row['text'], row['code']) for row in probes + aliases}
    if len(probes) != 216 or len(aliases) != 5 or len(probe_keys) != 221:
        raise ValueError('expected the frozen 216 main probes and five aliases')

    # Exclude overlaps with the dedicated Japanese lexicon conservatively: the
    # public tables alone cannot distinguish Japanese proper nouns from homographs.
    japanese = {fields[0] for _, fields in dict_rows(sources[JAPAN])}
    selected = {fields[0] for _, fields in dict_rows(sources[COMMON]) if len(fields[0]) in (2, 3)}
    selected.update(text for text, _ in probe_keys)
    excluded_japanese = selected & japanese
    selected -= japanese
    codes = defaultdict(set)
    original = {}
    for path in paths:
        for line, fields in dict_rows(sources[path]):
            if len(fields) < 2 or fields[0] not in selected or not CODE.fullmatch(fields[1]):
                continue
            text, code = fields[:2]
            if len(fields) < 3 or not re.fullmatch(r'[0-9]+', fields[2]):
                raise ValueError(f'expected a nonnegative integer weight: {path}:{line}')
            codes[text].add(code)
            original[text] = max(original.get(text, 0), int(fields[2]))
    missing = sorted((text, code) for text, code in probe_keys if code not in codes.get(text, ()))
    if missing or selected != codes.keys():
        raise ValueError(f'no existing code for {missing or sorted(selected - codes.keys())}')

    mapped, unresolved = map_weights(original, codes)
    ordered = sorted(codes, key=lambda text: (-mapped[text], -original[text], text))
    rows = [f'{text}\t{code}\t{mapped[text]}\n' for text in ordered for code in sorted(codes[text])]
    if not 20_000 < len(rows) < 40_000:
        raise ValueError(f'B1: unexpected number of rows: {len(rows)}')
    header = ('# Rime dictionary\n# encoding: utf-8\n# Generated by scripts/build_core_rank.py.\n'
              f'---\nname: {CORE.removesuffix(SUFFIX)}\nversion: "1"\nsort: by_weight\n'
              'use_preset_vocabulary: false\ncolumns:\n  - text\n  - code\n  - weight\n...\n')
    sources[CORE] = (header + ''.join(rows)).encode('utf-8')
    simulated = [p for p in imports if p not in SKIP | {later_layer}]
    removed, winners, updates = remove_duplicates(probe_keys, simulated, sources, current)
    exemptions = [{'text': text, 'code': code} for text, code in sorted(probe_keys)
                  if winners[(text, code)][0][0] == SHORTCUT]

    manifest = {
        'command': 'python3 scripts/build_core_rank.py',
        'input_sha256': {path: digest(data) for path, data in sorted(inputs.items())},
        'dictionary': CORE,
        'sha256': digest(sources[CORE]),
        'row_count': len(rows),
        'surface_count': len(selected),
        'weight_min': min(mapped.values()),
        'weight_max': max(mapped.values()),
        'original_weight_min': min(original.values()),
        'original_weight_max': max(original.values()),
        'original_weight_levels': len(set(original.values())),
        'formula': '8000 + round(3999 * (log1p(w) - log1p(wmin)) / (log1p(wmax) - log1p(wmin))); '
                   '8000 when wmin = wmax. w is the maximum original row weight per surface.',
        'gap_policy': '200 points only for distinct original weights sharing an existing exact code; '
                      'a global gap would allow at most 20 distinct tiers in this band. '
                      'Process original tiers descending. Cap each log score at the preceding tier '
                      'and at every higher same-code tier minus 200; then clamp to 8000. '
                      'All aliases and all surfaces of the same original tier share the final tier score.',
        'row_order': 'Descending mapped weight, descending original surface weight, then Unicode surface and code.',
        'excluded_japanese_table_overlaps': sorted(excluded_japanese),
        'removed_earlier_duplicates': removed,
        'first_import_wins': {
            'scope': 'Frozen main probes and aliases, empty user DB; the later gap layer cannot shadow core-rank.',
            'core_rank': len(probe_keys) - len(exemptions),
            'exempt_shortcut': exemptions,
            'sources': [{'text': text, 'code': code, 'path': winners[(text, code)][0][0]}
                        for text, code in sorted(probe_keys)],
        },
        'unresolved_gap_count': len(unresolved),
        'unresolved_gap_columns': ['code', 'higher_original_surface', 'lower_original_surface',
                                   'higher_original_weight', 'lower_original_weight', 'higher_mapped', 'lower_mapped'],
    }
    # Dense lists keep a complete, machine-readable account of floor conflicts
    # without spending seven separate lines on each word pair.
    pairs = ',\n'.join('    ' + json.dumps([code, high, low, original[high], original[low], h, l], ensure_ascii=False)
                       for code, high, low, h, l in unresolved)
    report = json.dumps(manifest, indent=2, ensure_ascii=False)[:-2] + ',\n  "unresolved_gap_pairs": [\n' + pairs + '\n  ]\n}\n'
    for path, data in updates.items():
        (ROOT / path).write_bytes(data)
    (ROOT / CORE).write_bytes(sources[CORE])
    (ROOT / (ANALYSIS + 'core-rank-manifest.json')).write_text(report, encoding='utf-8')
    print(f'{len(rows)} rows; {len(selected)} surfaces; {len(removed)} earlier duplicates removed; '
          f'{len(exemptions)} shortcut exemptions; {len(unresolved)} unresolved same-code gaps')


if __name__ == '__main__':
    build()
