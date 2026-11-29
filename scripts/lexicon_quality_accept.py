#!/usr/bin/env python3
"""Check SBZR lexicon-quality gates using fresh, history-free Rime and Node runs."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from freeze_lexicon_quality import PIN, ROOT
from gen_sbzr_dict import word_to_code

FREEZE = 'efa83df510a04719526e55b9c8bf061346f91518'
ANALYSIS = 'analysis/lexicon-quality'
EXT = 'sbzr.chrome.extension'
DICT = EXT + '/dicts/'
CORE = DICT + 'sbzr.core-rank.dict.yaml'
GAP = DICT + 'sbzr.gap-highfreq.dict.yaml'
SHORTCUT = DICT + 'sbzr.shortcut.dict.yaml'
BASE = DICT + 'base.dict.yaml'
IDIOMS = DICT + 'chengyu.dict.yaml'
JAPAN = DICT + 'sbzr.extended.japan.dict.yaml'
FULL = DICT + 'sbzr.full.dict.yaml'
GATES = [f'A{i}' for i in range(1, 14)] + [f'B{i}' for i in range(1, 8)]
STAGE2 = {'A7', 'A8', 'B3', 'B4', 'B5', 'B7'}
PROTECTED = re.compile(r'(^|/)jaroomaji\.|^lua/(jp_gpt2|sbzr_nova)|(^|/)sync/|tencent|rimeice\.[345]字', re.I)
PRIVATE = re.compile(r'(^|/)sync/|\.userdb(?:\.|/|$)|(^|/)dynamic_freq\.local\.txt$', re.I)
SHORTCUT_RULE = 'first ten distinct words in pinned file order; exact four lowercase keys, 24000–25000, no other shortcut surface on the same code; no filtering by measured rank'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args, root=ROOT):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', root, *args],
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_OPTIONAL_LOCKS='0'), timeout=30)


def blob(commit, path):
    return git('show', f'{commit}:{path}')


def source(path):
    file = ROOT / path
    if PRIVATE.search(path) or file.resolve() != file or not file.is_file():
        raise ValueError(f'expected regular public source: {path}')
    return file.read_bytes()


def imports(data):
    header = data.decode().split('\n...\n', 1)[0]
    block = re.search(r'^import_tables:\s*\n((?:[ \t]+[^\n]*\n|\n)+)', header + '\n', re.M)
    if not block:
        raise ValueError('missing import_tables')
    names = []
    for line in block[1].splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        m = re.fullmatch(r'  - ((?:sbzr\.chrome\.extension/dicts(?:\.en)?/)?[\w.+-]+)', line)
        if not m:
            raise ValueError(f'unsupported import syntax: {line}')
        names.append(m[1] + '.dict.yaml')
    if not names or len(set(names)) != len(names):
        raise ValueError('empty or duplicate imports')
    return names


def public(paths):
    return [p for p in paths if not PRIVATE.search(p)]


def body(data):
    _, marker, lines = data.decode().partition('\n...\n')
    if not marker:
        raise ValueError('missing dictionary body marker')
    for line in lines.splitlines():
        if line.strip() and not line.lstrip().startswith('#'):
            yield line.split('\t')


def rank(menu, word):
    if menu is None:
        return 'error'
    return menu.index(word) + 1 if word in menu else 'absent'


def top(value, limit):
    return type(value) is int and 1 <= value <= limit


def parse_replay(codes, text):
    menus = {}
    for expected, line in zip(codes, text.splitlines(), strict=True):
        code, timing, *menu = line.split('\t')
        if code != expected or not re.fullmatch(r'\d+\.\d+', timing) or len(menu) > 30 or '' in menu:
            raise ValueError(f'malformed replay response for {expected}')
        menus[code] = menu
    return menus


def select_shortcuts(rows):
    by_code = defaultdict(set)
    for word, code, *_ in rows:
        by_code[code].add(word)
    conflicts = {c: sorted(words) for c, words in sorted(by_code.items()) if len(words) > 1}
    selected = {}
    for word, code, weight in rows:
        if re.fullmatch('[a-z]{4}', code) and code not in conflicts and 24000 <= int(weight) <= 25000:
            selected.setdefault(word, code)
    return list(selected.items())[:10], conflicts


def variant_misses(words, baseline, current):
    return sorted((w, c) for w, c in baseline - current if w in words)


def sample_ok(word, code, menu, weights):
    if not top(rank(menu, word), 3):
        return False
    target = weights.get((word, code))
    first = weights.get((menu[0], code))
    return menu[0] == word or (target is not None and first is not None and first >= target)


def regressions(before, after):
    failures = []
    if set(before) != set(after):
        raise ValueError('stage-1 snapshot probe IDs differ')
    for key in before:
        for engine in ('rime', 'extension'):
            old, new = before[key][engine], after[key][engine]
            if not all(top(r, 30) or r == 'absent' for r in (old, new)):
                raise ValueError(f'query error or invalid rank: {key}/{engine}')
            if top(old, 30) and (new == 'absent' or new > old):
                failures.append(f'{key}/{engine}:{old}→{new}')
    return failures


def tsv(data, header):
    rd = csv.DictReader(io.StringIO(data.decode()), delimiter='\t')
    if rd.fieldnames != header.split():
        raise ValueError(f'invalid TSV columns: {rd.fieldnames}')
    result = list(rd)
    if any(None in row or not all(row.values()) for row in result):
        raise ValueError('missing or empty TSV fields')
    return result


def frozen_inputs():
    names = ('baseline-manifest.json', 'probes.tsv', 'aliases-baseline.tsv', 'idioms-baseline.tsv', 'missing-frozen.tsv')
    data = {n: blob(FREEZE, f'{ANALYSIS}/{n}') for n in names}
    for name, value in data.items():
        if source(f'{ANALYSIS}/{name}') != value:
            raise ValueError(f'frozen evidence changed: {name}')
    manifest = json.loads(data[names[0]])
    if manifest['rime_base'] != PIN:
        raise ValueError('baseline pin mismatch')
    ranks = 'baseline_rime_rank baseline_ext_rank'
    probes = tsv(data[names[1]], f'id text code set {ranks}')
    aliases = tsv(data[names[2]], f'text code {ranks}')
    idioms = tsv(data[names[3]], f'text code {ranks}')
    missing = tsv(data[names[4]], 'text pinyin ice_weight')
    if (len(probes) != 216 or sum(p['set'] == 'mandatory' for p in probes) != 16
            or len(aliases) != 5 or len(idioms) != 30 or not 0 < len(missing) <= 200):
        raise ValueError('frozen probe counts differ')
    return manifest, probes, aliases, idioms, missing, {n: sha(v) for n, v in data.items()}


def weighted(data):
    weights, invalid = {}, []
    rows = list(body(data))
    for index, row in enumerate(rows, 1):
        if len(row) != 3 or not row[0] or not re.fullmatch('[a-z]+', row[1]) or not re.fullmatch(r'[0-9]+', row[2]):
            invalid.append(f'row {index}')
            continue
        key = tuple(row[:2])
        if key in weights:
            invalid.append(f'duplicate {key[0]}/{key[1]}')
        weights[key] = int(row[2])
    return weights, len(rows), invalid


def pin_tables(manifest):
    tables = {}
    for p in public(imports(blob(PIN, 'sbzr.dict.yaml'))):
        data = blob(PIN, p)
        if sha(data) != manifest['source_sha256'][p]:
            raise ValueError(f'pinned table digest mismatch: {p}')
        tables[p] = data
    return tables


def public_codes(tables, words):
    # Use actual spellable entries, not inferred pinyin. Multi-syllable spaced
    # codes are not literal keystroke codes; longer explicit aliases still count.
    return {(r[0], r[1]) for data in tables.values() for r in body(data)
            if len(r) >= 2 and r[0] in words and re.fullmatch('[A-Za-z]+', r[1])}


def encode(word, pinyin):
    if len(word) != len(pinyin.split()):
        return None
    code = word_to_code(pinyin)
    return code if code and re.fullmatch('[a-z]{4}', code) else None


def encoder_audit(ice_clone, manifest, base):
    if ice_clone is None:
        raise ValueError('pass --ice-clone with the pinned rime-ice Git object')
    data = git('show', f"{manifest['rime_ice']}:cn_dicts/base.dict.yaml", root=ice_clone)
    if sha(data) != manifest['rime_ice_base_sha256']:
        raise ValueError('pinned rime-ice base digest mismatch')
    current = defaultdict(set)
    for row in body(base):
        if len(row) >= 2:
            current[row[0]].add(row[1])
    upstream = {}
    for row in body(data):
        if len(row) < 2 or row[0] not in current or not re.fullmatch('[a-z]+(?: +[a-z]+)*', row[1].strip()):
            continue
        word, pinyin = row[:2]
        weight = int(row[2]) if len(row) >= 3 and re.fullmatch('[0-9]+', row[2]) else 0
        if word not in upstream or weight > upstream[word][0]:
            upstream[word] = (weight, pinyin.strip())
    intersection = sorted(upstream)
    step = len(intersection) // 50
    if not step:
        raise ValueError('encoder intersection does not contain 50 words')
    audit = []
    for word in intersection[::step][:50]:
        # Most frequent contextual reading; ties retain upstream file order.
        weight, pinyin = upstream[word]
        code = word_to_code(pinyin)
        audit.append(dict(text=word, pinyin=pinyin, ice_weight=weight, code=code, existing=sorted(current[word]),
                          match=code in current[word]))
    return audit, step


JS = """
const fs = require('node:fs'), path = require('node:path');
const root = process.argv[1]; global.window = {};
require(path.join(root, 'shared/dicts.js')); require(path.join(root, 'shared/sbzr-core.js'));
const tables = window.SBZR_DICTS.DEFAULT_RIME_PATHS;
const config = window.SBZR_DICTS.TABLES;
const {codes, allowed} = JSON.parse(fs.readFileSync(0, 'utf8'));
if (!Array.isArray(tables) || tables.some(p => !allowed.includes(p))) {
  throw new Error('extension defaults include a table outside the public allowlist');
}
const index = window.SBZRShared.buildCodeIndexFromTexts(tables.map(p => fs.readFileSync(path.join(root,p),'utf8')));
const menus = Object.fromEntries(codes.map(c => [c, (index[c] || []).slice(0,30)]));
console.log(JSON.stringify({tables, config, menus}));
"""


def stage_sources(run, manifest, files, prov, stage):
    """Copy only named public inputs; use the stock prepare script on that snapshot."""
    staged = run / 'sources'
    fixed = '''scripts/prepare_lexicon_baseline.py experiments/nova-lm/replay.c
        sbzr.schema.yaml sbzr.custom.yaml easy_en.schema.yaml easy_en.custom.yaml
        easy_en.dict.yaml rime.lua key_bindings.yaml key_bindings.custom.yaml punctuation.yaml
        pinyin.yaml symbols.yaml grammar.yaml'''.split()
    # Pin the set of Lua and OpenCC source names, not their contents. Ignore
    # accidental local files that the preparation helper would otherwise copy.
    fixed += [p for p in git('ls-tree', '-r', '--name-only', '-z', PIN, '--', 'lua', 'opencc').decode().split('\0')
              if p and not PRIVATE.search(p) and p != 'lua/sbzr_dict_data.lua']
    if (ROOT / 'lua/sbzr_learned_sentence.lua').is_file():
        fixed.append('lua/sbzr_learned_sentence.lua')
    for path in fixed:
        files[path] = source(path)
    for path in ('scripts/prepare_lexicon_baseline.py', 'experiments/nova-lm/replay.c'):
        if files[path] != blob(FREEZE, path):
            raise ValueError(f'baseline runtime helper changed: {path}')
    allowed_ext = {p for p in manifest['source_sha256'] if p.startswith(DICT)} | {CORE, GAP}
    for path in sorted(allowed_ext):
        if path not in files and (ROOT / path).is_file():
            files[path] = source(path)
    for path in public(imports(files['easy_en.dict.yaml'])):
        if not path.startswith(EXT + '/dicts.en/') or path not in git('ls-tree', '-r', '--name-only', PIN, '--', path).decode().splitlines():
            raise ValueError(f'nonpublic English import: {path}')
        files[path] = source(path)
    for path in (f'{EXT}/shared/dicts.js', f'{EXT}/shared/sbzr-core.js'):
        files[path] = source(path)
    if stage == 1:
        dictionary = 'sbzr.dict.yaml'
        if f'  - {GAP.removesuffix(".dict.yaml")}\n'.encode() in files[dictionary]:
            raise ValueError('stage-1 source snapshot unexpectedly imports the gap table')
        config = f'{EXT}/shared/dicts.js'
        table_row = f"    {{ path: '{GAP.removeprefix(EXT + "/")}', defaultEnabled: true, editorEnabled: false }},\n"
        if files[config].decode('utf-8').count(table_row) != 1:
            raise ValueError('stage-1 extension config must contain exactly one gap row to omit from its snapshot')
        files[config] = files[config].replace(table_row.encode(), b'')
    for path, data in files.items():
        dst = staged / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    prov['inputs_sha256'] = {p: sha(data) for p, data in sorted(files.items())}
    return staged, sorted(p.removeprefix(EXT + '/') for p in allowed_ext if p in files)


def isolated_env(run):
    home = run / 'home'
    home.mkdir(exist_ok=True)
    return dict(PATH=os.environ.get('PATH', os.defpath), LANG='C.UTF-8', HOME=str(home),
                XDG_CONFIG_HOME=str(home / 'config'), XDG_DATA_HOME=str(home / 'data'),
                XDG_CACHE_HOME=str(home / 'cache'), XDG_STATE_HOME=str(home / 'state'),
                TMPDIR=str(run), PYTHONDONTWRITEBYTECODE='1')


def run_checked(command, run, env, log, *, stdin=None, timeout=180, strict_stderr=False):
    res = subprocess.run(command, cwd=run, env=env, input=stdin, capture_output=True, text=True, timeout=timeout)
    (run / f'{log}.stdout').write_text(res.stdout, encoding='utf-8')
    (run / f'{log}.stderr').write_text(res.stderr, encoding='utf-8')
    if res.returncode or (strict_stderr and res.stderr):
        raise ValueError(f'{log} failed (exit {res.returncode}); logs in {run}')
    return res.stdout


def no_history(run):
    return [str(p.relative_to(run)) for p in run.rglob('*') if PRIVATE.search(str(p.relative_to(run))) or p.suffix == '.ldb']


def build_rime(args, run, staged, env, prov):
    if args.shared is None or not (args.shared / 'default.yaml').is_file():
        raise ValueError('pass --shared with system Rime data')
    if args.rime_include is None or not (args.rime_include / 'rime_api.h').is_file():
        raise ValueError('pass --rime-include with the installed librime API header')
    if args.lua_plugin is None or not args.lua_plugin.is_file():
        raise ValueError('pass --lua-plugin with the librime Lua plugin')
    output = run_checked([sys.executable, staged / 'scripts/prepare_lexicon_baseline.py', '--shared', args.shared,
                          '--rime-include', args.rime_include, '--rime-library=' + args.rime_library],
                         run, env, 'prepare', timeout=300)
    build_run = Path(output.strip())
    if build_run.parent != Path('/tmp') or not build_run.name.startswith('sbzr-lexicon-baseline-'):
        raise ValueError('invalid sandbox path from preparation')
    user = build_run / 'user'
    table = user / 'build/sbzr.table.bin'
    prov.update(sandbox=str(user), build_log=str(build_run / 'deploy.log'), shared=str(args.shared),
                lua_plugin=str(args.lua_plugin), lua_plugin_sha256=sha(args.lua_plugin.read_bytes()),
                replay_sha256=sha((build_run / 'replay').read_bytes()),
                rime_include_sha256=sha((args.rime_include / 'rime_api.h').read_bytes()),
                sbzr_table_sha256=sha(table.read_bytes()), sbzr_table_bytes=table.stat().st_size)
    return build_run


def rime_version(args, run, env):
    # Version of the library linked by replay (rime_deployer lacks --version).
    cfile = run / 'rime-version.c'
    cfile.write_text('#include <stdio.h>\n#include <rime_api.h>\nint main(void) { puts(rime_get_api()->get_version()); }\n', encoding='utf-8')
    binary = run / 'rime-version'
    run_checked(['cc', '-I', args.rime_include, cfile, args.rime_library, '-o', binary], run, env, 'version-build')
    version = run_checked([binary], run, env, 'version').strip()
    if not version:
        raise ValueError('librime did not report a version')
    return version


def first_sources(tables, pairs):
    result = {pair: None for pair in pairs}
    for path, data in tables.items():
        for row in body(data):
            key = tuple(row[:2])
            if key in result and result[key] is None:
                result[key] = path
    return result


def snapshot_before(path, prov, pairs):
    if path is None:
        raise ValueError('pass --stage1-snapshot from an earlier stage-1 run')
    # Read only an acceptance artifact in /tmp, never an arbitrary local file.
    if path.name != 'acceptance.json' or not path.resolve().is_relative_to('/tmp') or path.resolve() != path:
        raise ValueError('expected a generated /tmp/.../acceptance.json')
    data = path.read_bytes()
    old = json.loads(data)
    prior = old['provenance']
    if old['format'] != 1 or old['stage'] != 1 or prior['frozen_sha256'] != prov['frozen_sha256']:
        raise ValueError('invalid stage-1 snapshot provenance')
    required = set(GATES) - STAGE2
    if not required <= old['checks'].keys():
        raise ValueError('incomplete stage-1 gate results')
    failed = sorted(g for g in required if old['checks'][g]['status'] == 'FAIL')
    if failed:
        return None, failed, sha(data)
    if old['result'] != 'PASS' or any(old['checks'][g]['status'] != 'PASS' for g in required):
        raise ValueError('invalid stage-1 gate results')
    if prior['inputs_sha256'][CORE] != prov['inputs_sha256'][CORE] or GAP in prior['rime_imports'] or GAP.removeprefix(EXT + '/') in prior['extension_tables']:
        raise ValueError('stage-1 core digest differs or stage-1 snapshot included gap')
    runtime = ('librime', 'shared', 'lua_plugin_sha256', 'node', 'rime_base', 'rime_ice')
    if any(prior[k] != prov.get(k) for k in runtime):
        raise ValueError('stage-1 runtime or baseline provenance differs')
    # Stage 3 may add the isolated user-sentence writer; it cannot affect
    # Stage-2 scoring unless an isolated synthetic user commit populated its DB.
    entrypoints = {'sbzr.dict.yaml', f'{EXT}/shared/dicts.js', GAP, 'sbzr.schema.yaml',
                   'rime.lua', 'lua/sbzr_learned_sentence.lua'}
    if {p: v for p, v in prior['inputs_sha256'].items() if p not in entrypoints} != {
            p: v for p, v in prov['inputs_sha256'].items() if p not in entrypoints}:
        raise ValueError('public inputs other than the two entrypoints and gap changed after stage 1')
    if prior['rime_imports'] != [p for p in prov['rime_imports'] if p != GAP] or prior['extension_tables'] != [
            p for p in prov['extension_tables'] if p != GAP.removeprefix(EXT + '/')]:
        raise ValueError('runtime table order other than gap changed after stage 1')
    before = {}
    for key, pair in pairs.items():
        row = old['ranks'][key]
        if (row['text'], row['code']) != pair:
            raise ValueError(f'stage-1 query identity differs: {key}')
        before[key] = {e: rank(old['menus'][e][pair[1]], pair[0]) for e in ('rime', 'extension')}
        if any(before[key][e] != row[e] for e in before[key]):
            raise ValueError(f'inconsistent stage-1 rank evidence: {key}')
    return before, [], sha(data)


def measure(a, run, report):
    checks, prov, ranks = (report[k] for k in ('checks', 'provenance', 'ranks'))

    def check(gate, ok, detail):
        checks[gate] = dict(status='PASS' if ok else 'FAIL', detail=detail)

    def count(gate, failures, total, label):
        check(gate, not failures, f'{total - len(failures)}/{total} {label}; failures={failures}')

    # Use pathname-only Git operations; no private file contents are needed.
    changed = git('diff', '--no-ext-diff', '--no-renames', '--name-only', '-z', PIN, '--').decode().split('\0')
    changed += git('ls-files', '--others', '--exclude-standard', '-z', '--').decode().split('\0')
    forbidden = sorted({p for p in changed if PROTECTED.search(p)})
    check('A13', not forbidden, f'{len(forbidden)} forbidden changed paths: {forbidden}')

    manifest, probes, aliases, idioms, missing, frozen_sha = frozen_inputs()
    prov.update(rime_base=PIN, freeze_commit=FREEZE, frozen_sha256=frozen_sha, rime_ice=manifest['rime_ice'],
                rime_ice_base_sha256=manifest['rime_ice_base_sha256'], head=git('rev-parse', 'HEAD').decode().strip())
    expected = pin_tables(manifest)
    entry = source('sbzr.dict.yaml')
    if a.stage == 1:
        gap_import = f'  - {GAP.removesuffix(".dict.yaml")}\n'.encode()
        if entry.count(gap_import) != 1:
            raise ValueError('stage-1 measurement requires exactly one current gap import to omit')
        entry = entry.replace(gap_import, b'')
    all_imports = imports(entry)
    paths = public(all_imports)
    permitted = set(expected) | {CORE, GAP}
    foreign = [path for path in paths if path not in permitted]
    if foreign:
        check('A13', False, f'unexpected Rime imports: {foreign}; forbidden changes: {forbidden}')
        raise ValueError('cannot sandbox unknown Rime imports')
    prov['rime_imports'] = paths
    prov['generator_manifest_sha256'] = {
        name: sha(source(f'{ANALYSIS}/{name}'))
        for name in ('core-rank-manifest.json', 'gap-manifest.json') if (ROOT / ANALYSIS / name).is_file()
    }
    tables = {p: source(p) for p in paths}
    tables = {'sbzr.dict.yaml': entry, **tables}  # A9 includes any inline body entries.
    files = dict(tables)
    for path in (CORE, GAP, SHORTCUT, JAPAN, IDIOMS):
        if path not in files and (ROOT / path).is_file():
            files[path] = source(path)
    prov.update(core_rank_sha256=sha(files[CORE]) if CORE in files else None,
                gap_sha256=sha(files[GAP]) if GAP in files else None)
    core, core_count, core_errors = weighted(files[CORE]) if CORE in files else ({}, 0, ['missing file'])
    prov['core_rank_rows'] = core_count
    check('B1', 20000 < core_count < 40000, f'{core_count} rows; require 20000 < rows < 40000')
    bad_weights = core_errors + [f'{w}/{c}:{n}' for (w, c), n in core.items() if not 8000 <= n <= 11999]
    check('B2', not bad_weights and core_count > 0, f'{core_count} rows; invalid={bad_weights}')
    words = {w for w, _ in core}
    original = public_codes({'sbzr.dict.yaml': blob(PIN, 'sbzr.dict.yaml'), **expected}, words)
    present = public_codes(tables, words)
    misses = variant_misses(words, original, present)
    report['variant_misses'] = misses
    check('B6', bool(words and original) and not misses,
          f'{len(original) - len(misses)}/{len(original)} pinned public word/code pairs retained across {len(words)} core surfaces; misses={misses}')

    shortcut_rows = list(body(expected[SHORTCUT]))
    selected, conflicts = select_shortcuts(shortcut_rows)
    report['shortcuts'] = dict(rule=SHORTCUT_RULE, selected=selected, conflicts=conflicts)
    # Query alphabetic conflicts too, but never substitute a shortcut based on rank.
    queries = {p['id']: (p['text'], p['code']) for p in probes}
    aliases_by_id = {f'V{i:02}': (r['text'], r['code']) for i, r in enumerate(aliases, 1)}
    idioms_by_id = {f'I{i:02}': (r['text'], r['code']) for i, r in enumerate(idioms, 1)}
    shortcut_by_id = {f'H{i:02}': pair for i, pair in enumerate(selected, 1)}
    queries.update(aliases_by_id | idioms_by_id | shortcut_by_id)

    frozen = [(p['text'], p['pinyin'], encode(p['text'], p['pinyin'])) for p in missing] if a.stage == 2 else []
    gap_by_id = {f'G{i:03}': (word, code) for i, (word, _, code) in enumerate(frozen, 1)}
    queries.update(gap_by_id)
    if a.stage == 2:
        gweights, gc, errors = weighted(files[GAP]) if GAP in files else ({}, 0, ['missing file'])
        gs = {w for w, _ in gweights}
        prov.update(gap_rows=gc, gap_surfaces=len(gs))
        bad = errors + [f'{w}/{c}:{n}' for (w, c), n in gweights.items() if not 6000 <= n <= 7999]
        absent = [f'{g}:{w}/{c}' for g, (w, c) in gap_by_id.items() if c and (w, c) not in gweights]
        check('B3', 3000 <= len(gs) <= 8000 and not absent, f'{len(gs)} surfaces; frozen misses={absent}')
        check('B4', not bad and gc > 0, f'{gc} rows; invalid={bad}')
        changed_originals = [p for p in (JAPAN, IDIOMS) if files.get(p) != expected[p]]
        prov['protected_sha256'] = {p: sha(files[p]) if p in files else None for p in (SHORTCUT, JAPAN, IDIOMS)}
        check('B7', not changed_originals, f'{2-len(changed_originals)}/2 original tables unchanged: {changed_originals}')
        try:
            audit, step = encoder_audit(a.ice_clone, manifest, expected[BASE])
            mismatches = [r for r in audit if not r['match']]
            report['encoder_audit'] = dict(step=step, rows=audit, mismatches=mismatches)
            count_matches = len(audit) - len(mismatches)
            check('B5', len(audit) == 50 and count_matches >= 48,
                  f'{count_matches}/50; stride={step}; mismatches={mismatches}')
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            check('B5', False, str(e))

    # A9 is for frozen rank probes plus aliases and accepted gap codes. Idioms
    # and protected shortcuts are separate controls, not reweighting probes.
    ranked_pairs = {p['id']: (p['text'], p['code']) for p in probes} | aliases_by_id
    origin_pairs = ranked_pairs | {k: v for k, v in gap_by_id.items() if v[1]}
    origins = first_sources(tables, set(origin_pairs.values()))
    report['first_import'] = {k: origins[pair] for k, pair in origin_pairs.items()}
    origin_misses = [f'{k}:{origins[p]}' for k, p in origin_pairs.items() if origins[p] not in (CORE, GAP, SHORTCUT)]
    full_at = all_imports.index(FULL) if FULL in all_imports else 0
    expected_layers = [CORE, GAP] if a.stage == 2 else [CORE]
    placement_ok = all_imports[full_at-len(expected_layers):full_at] == expected_layers
    userdb_full = DICT + 'sbzr.userdb.full.dict.yaml'
    placement_ok = placement_ok and userdb_full in all_imports and all_imports.index(userdb_full) == full_at-len(expected_layers)-1
    prior_imports = imports(blob(PIN, 'sbzr.dict.yaml'))
    placement_ok = placement_ok and [p for p in all_imports if p not in (CORE, GAP)] == prior_imports
    placement_ok = placement_ok and (a.stage == 2 or GAP not in all_imports)
    check('A9', not origin_misses and placement_ok,
          f'{len(origin_pairs)-len(origin_misses)}/{len(origin_pairs)} effective layer; placement={placement_ok}; failures={origin_misses}')

    codes = sorted({c for _, c in queries.values() if c} | {c for c in conflicts if re.fullmatch('[A-Za-z]+', c)})
    staged, allowed = stage_sources(run, manifest, files, prov, a.stage)
    env = isolated_env(run)
    rm, em = {}, {}
    try:
        prov['node'] = run_checked(['node', '--version'], run, env, 'node-version').strip()
        data = run_checked(['node', '-e', JS, staged / EXT], run, env, 'extension',
                           stdin=json.dumps(dict(codes=codes, allowed=allowed)))
        ext = json.loads(data)
        if set(ext['menus']) != set(codes) or any(not isinstance(m, list) or len(m) > 30 or
                not all(isinstance(x, str) and x for x in m) for m in ext['menus'].values()):
            raise ValueError('invalid extension menus')
        prov['extension_tables'] = ext['tables']
        extensions = {t['path']: t for t in ext['config']}
        invalid_config = [p for p in expected_layers if (rel := p.removeprefix(EXT + '/')) not in ext['tables']
                          or extensions[rel].get('defaultEnabled') is not True or extensions[rel].get('editorEnabled') is not False]
        if a.stage == 1 and GAP.removeprefix(EXT + '/') in ext['tables']:
            invalid_config.append(GAP)
        if invalid_config:
            check('A9', False, checks['A9']['detail'] + f'; invalid extension layer config: {invalid_config}')
        em = ext['menus']
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as e:
        report['extension_error'] = str(e)
    try:
        build = build_rime(a, run, staged, env, prov)
        check('A10', prov['sbzr_table_bytes'] > 0, f"deployer exit=0; sbzr.table.bin={prov['sbzr_table_bytes']} bytes")
        history = no_history(build)
        check('A12', not history, f'{len(history)} history paths before replay: {history}')
        if not history:
            rime_env = isolated_env(build) | {'LD_PRELOAD': str(a.lua_plugin)}
            prov['librime'] = rime_version(a, run, env)
            try:
                raw = run_checked([build / 'replay', build / 'user', a.shared, 'sbzr'], run, rime_env, 'replay',
                                  stdin='\n'.join(codes) + '\n', strict_stderr=True)
            finally:
                history = no_history(build)
                check('A12', not history, f'{len(history)} history paths after replay: {history}')
            if not history:
                rm = parse_replay(codes, raw)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        report['rime_error'] = str(e)
    report['menus'] = dict(rime=rm, extension=em)
    for key, (w, c) in queries.items():
        ranks[key] = dict(text=w, code=c, rime=rank(rm.get(c), w) if c else 'encode_failed',
                          extension=rank(em.get(c), w) if c else 'encode_failed')
    for p in probes:
        ranks[p['id']].update(baseline_rime=p['baseline_rime_rank'], baseline_extension=p['baseline_ext_rank'])
    for baseline, ids in ((aliases, aliases_by_id), (idioms, idioms_by_id)):
        for row, key in zip(baseline, ids, strict=True):
            ranks[key].update(baseline_rime=row['baseline_rime_rank'], baseline_extension=row['baseline_ext_rank'])

    def describe(key, *sides):
        row = ranks[key]
        return f"{key}:{row['text']}/{row['code']} " + ' '.join(f'{s}={row[s]}' for s in sides)

    mandatory = [p['id'] for p in probes if p['set'] == 'mandatory']
    exemptions = [k for k in mandatory if report['first_import'][k] == SHORTCUT]
    count('A1', [describe(k, 'rime') for k in mandatory if not top(ranks[k]['rime'], 1)
                 and (k not in exemptions or ranks[k]['rime'] == 'error')], 16,
          f'Rime primary #1 or exempt_shortcut: {[describe(k, "rime") for k in exemptions]}')
    count('A2', [describe(k, 'extension') for k in mandatory if not top(ranks[k]['extension'], 1)], 16, 'extension primary #1')
    count('A3', [describe(k, 'rime', 'extension') for k, (_, c) in aliases_by_id.items()
                 if len(c) == 4 and not all(top(ranks[k][e], 1) for e in ('rime', 'extension'))], 3, 'four-key variants #1 in both engines')
    failures = []
    for p in probes:
        if p['set'] == 'sample200':
            w, c, k = p['text'], p['code'], p['id']
            if not all(sample_ok(w, c, menus.get(c), core) for menus in (rm, em)):
                failures.append(describe(k, 'rime', 'extension'))
    count('A4', failures, 200, 'top 3 in both engines, with eligible first choice')
    baseline_first = [(p['id'], engine) for p in probes for engine, column in
                      [('rime', 'baseline_rime_rank'), ('extension', 'baseline_ext_rank')] if p[column] == '1']
    count('A5', [describe(k, e) for k, e in baseline_first if not top(ranks[k][e], 1)], len(baseline_first), 'engine-specific baseline #1 retained')
    count('A6', [describe(k, 'rime') for k in idioms_by_id if not top(ranks[k]['rime'], 30)], 30, 'idioms Rime top 30')

    conflict_ranks = {c: {w: rank(rm.get(c), w) if c in codes else 'not_queried' for w in words}
                      for c, words in conflicts.items()}
    report['shortcuts']['conflict_ranks'] = conflict_ranks
    shortcut_misses = [describe(k, 'rime') for k in shortcut_by_id if not top(ranks[k]['rime'], 1)]
    intact = files.get(SHORTCUT) == expected[SHORTCUT]
    check('A11', intact and len(selected) == 10 and not shortcut_misses,
          f'{len(selected)-len(shortcut_misses)}/10 Rime #1; SHA256 unchanged={intact}; rule={SHORTCUT_RULE}; '
          f'selected={[describe(k, "rime") for k in shortcut_by_id]}; conflicts={conflict_ranks}; failures={shortcut_misses}')
    if not rm and 'rime_error' in report:
        for g in ('A10', 'A12'):
            if g not in checks:
                check(g, False, report['rime_error'])
    if a.stage == 2:
        gap_misses = [describe(k, 'rime') for k in gap_by_id if not top(ranks[k]['rime'], 30)]
        hits = len(gap_by_id) - len(gap_misses)
        needed = math.ceil(len(gap_by_id) * 7 / 10)
        check('A7', bool(rm) and hits >= needed, f'{hits}/{len(gap_by_id)} Rime top 30; required={needed}; misses={gap_misses}')
        try:
            before, prior_failures, prev_sha = snapshot_before(a.stage1_snapshot, prov, ranked_pairs)
            prov['stage1_snapshot_sha256'] = prev_sha
            if prior_failures:
                for g in STAGE2:
                    checks[g] = dict(status='SKIP', detail=f'earlier required stage 1 failed: {prior_failures}', measured=checks.get(g))
            else:
                after = {k: {s: ranks[k][s] for s in ('rime', 'extension')} for k in ranked_pairs}
                report['stage1_ranks'] = before
                failures = regressions(before, after)
                count('A8', failures, 2 * len(ranked_pairs), 'stage-1 ranks not regressed in either engine')
        except (OSError, KeyError, TypeError, ValueError) as e:
            check('A8', False, str(e))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=int, choices=(1, 2), default=2)
    parser.add_argument('--stage1-snapshot', type=lambda p: Path(p).absolute(), help='acceptance.json from stage 1')
    parser.add_argument('--ice-clone', type=Path, help='local public rime-ice Git repository (stage 2)')
    parser.add_argument('--shared', type=lambda p: Path(p).resolve(), default=next(
        (p for p in map(Path, ('/usr/share/rime-data', '/run/current-system/sw/share/rime-data')) if (p / 'default.yaml').is_file()), None))
    parser.add_argument('--rime-include', type=lambda p: Path(p).resolve(), default=Path('/usr/include'))
    parser.add_argument('--rime-library', default='-l:librime.so.1')
    parser.add_argument('--lua-plugin', type=lambda p: Path(p).resolve(), default=next(
        iter(sorted(Path('/usr/lib').glob('*/rime-plugins/librime-lua.so'))), None))
    args = parser.parse_args(argv)
    run = Path(tempfile.mkdtemp(prefix='sbzr-lexicon-accept-', dir='/tmp'))
    report = dict(format=1, stage=args.stage, provenance=dict(acceptance_dir=str(run)), checks={}, ranks={})
    checks = report['checks']
    try:
        measure(args, run, report)
    except (OSError, KeyError, ValueError, TypeError, subprocess.SubprocessError) as e:
        report['error'] = str(e)
    required = set(GATES) - STAGE2 if args.stage == 1 else set(GATES)
    for gate in required:
        checks.setdefault(gate, dict(status='FAIL', detail=report.get('error', 'required evidence unavailable')))
    result = 'PASS' if 'error' not in report and all(checks[g]['status'] == 'PASS' for g in required) else 'FAIL'
    if args.stage == 1:
        for gate in STAGE2:
            checks[gate] = (dict(status='PENDING', detail='requires a separate stage-2 run') if result == 'PASS' else
                            dict(status='SKIP', detail='earlier required stage 1 failed'))
    report['result'] = result
    snapshot = run / 'acceptance.json'
    snapshot.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'STATUS: {result}')
    print(f'stage: {args.stage}')
    for label, key in [('sandbox', 'sandbox'), ('librime', 'librime'), ('rime-ice', 'rime_ice'),
                       ('core-rank', 'core_rank_sha256'), ('gap', 'gap_sha256')]:
        prov = report['provenance']
        suffix = {'core-rank': 'core_rank_rows', 'gap': 'gap_surfaces'}.get(label)
        counts = f' {prov[suffix]}' if suffix in prov else ''
        print(f'{label}: {prov.get(key) or "unavailable"}{counts}')
    print(f'snapshot: {snapshot}')
    for gate in GATES:
        detail = checks[gate]['detail'].replace('\n', ' ')
        print(f'{gate}: {checks[gate]["status"]} {detail}')
    for key in ('error', 'rime_error', 'extension_error'):
        if key in report:
            print(f'{key}: {report[key]}')
    return int(result != 'PASS')


if __name__ == '__main__':
    raise SystemExit(main())
