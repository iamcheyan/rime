#!/usr/bin/env python3
"""Debian/libRime integration replay. All generated state stays in a new sandbox."""
import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'analysis/sbzz-integration'
UPSTREAM = 'd64ef0d15cb559b7a79870e66b433b9e6964563d'
MODEL_SHA = 'b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3'
SCHEMAS = ('sbzr', 'sbzz', 'easy_en', 'jaroomaji')


def sha(path):
    with path.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--include', required=True, type=Path, help='directory containing rime_api.h')
    p.add_argument('--lua-plugin', required=True, type=Path)
    p.add_argument('--nova-runtime', required=True, type=Path, help='directory containing Nova runtime.txt and weights')
    p.add_argument('--shared', type=Path, default=Path('/usr/share/rime-data'))
    p.add_argument('--scratch', type=Path, default=Path('/dev/shm'))
    args = p.parse_args()
    runtime = args.nova_runtime.resolve(strict=True)
    shared = args.shared.resolve(strict=True)
    manifest = (runtime / 'runtime.txt').read_text().splitlines()
    require(manifest and re.fullmatch(r'sbzr_nova_native-[0-9a-f]+\.so', manifest[0]), 'invalid Linux Nova manifest')
    require(sha(runtime / 'gpt2.gguf') == MODEL_SHA, 'unexpected Nova weights')
    work = Path(tempfile.mkdtemp(prefix='sbzz-replay-', dir=args.scratch.resolve()))
    print(f'Sandbox: {work}', flush=True)
    user, home, tmp = (work / x for x in ('user', 'home', 'tmp'))
    home.mkdir(); tmp.mkdir()
    env = {'PATH': os.environ['PATH'], 'HOME': str(home), 'TMPDIR': str(tmp), 'LANG': 'C.UTF-8',
           **{f'XDG_{k.upper()}_HOME': str(home / k) for k in ('data', 'config', 'cache', 'state')}}

    def command(argv, label):
        with (work / f'{label}.log').open('w') as f:
            subprocess.run(argv, env=env, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, check=True, timeout=150)

    command([sys.executable, '-B', 'scripts/install-rime.py', '--language', 'all', '--skip-model',
             '--no-deploy', '--rime-dir', user], 'install')
    shutil.copytree(runtime, user / 'sbzr-nova-local', ignore=lambda _, names:
                    set(names) - {'gpt2.gguf', 'runtime.txt', manifest[0]})
    for schema in SCHEMAS:
        config = user / f'{schema}.custom.yaml'
        data = yaml.safe_load(config.read_text()) if config.exists() else {}
        data = data or {}
        patch = data.get('patch') or {}
        patch['translator/enable_user_dict'] = False
        patch['easy_en/enable_user_dict'] = False
        if schema == 'sbzr':
            # The Lua learned-sentence store is independent of native learning.
            # Both sides of the comparison must start history-free.
            src = user / 'sbzr.schema.yaml'
            text = src.read_text()
            src.write_text(text.replace('    - lua_translator@sbzr_learned_sentence\n', ''))
        data['patch'] = patch
        config.write_text(yaml.safe_dump(data, allow_unicode=True))
    build = user / 'build'
    command(['rime_deployer', '--build', user, shared, build], 'build')
    errors = [x for x in (work / 'build.log').read_text().splitlines() if re.match(r'^E\d{8} ', x)]
    require(not errors, f'build errors: {errors[:3]}')
    ids = tuple(x['schema'] for x in yaml.safe_load((build / 'default.yaml').read_text())['schema_list'])
    require(ids == SCHEMAS, f'wrong menu: {ids}')
    for schema in SCHEMAS:
        require((build / f'{schema}.table.bin').stat().st_size > 0, f'{schema}: no compiled table')
        config = yaml.safe_load((build / f'{schema}.schema.yaml').read_text())
        require(config['translator']['enable_user_dict'] is False, f'{schema}: learning not disabled')
    replay = work / 'replay'
    command(['cc', '-O2', '-Wall', '-Wextra', '-I', args.include.resolve(), ROOT / 'experiments/nova-lm/replay.c',
             '-l:librime.so.1', '-o', replay], 'compile-replay')

    def run(schema, keys, label, *, nova=False, commit=True, proof=False, switches=None):
        if switches is None:
            data = ('@toggle\n' if nova else '') + ''.join(k + '\n' for k in keys)
        else:
            require(not nova and len(switches) == len(keys), 'invalid switch sequence')
            data = ''.join(f'@schema {s}\n{k}\n' for s, k in zip(switches, keys))
        extra = {'LD_PRELOAD': str(args.lua_plugin.resolve()), 'RIME_REPLAY_KEY_TIMES': '1'}
        if commit:
            extra['RIME_REPLAY_SPACE_COMMIT'] = '1'
        with (work / f'{label}.in').open('w+') as inputs, (work / f'{label}.out').open('w') as out, (work / f'{label}.err').open('w') as err:
            inputs.write(data); inputs.seek(0)
            proc = subprocess.Popen([replay, user, shared, schema], env=env | extra,
                                    stdin=inputs, stdout=out, stderr=err)
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
        require(proc.returncode == 0, f'{label}: replay exited {proc.returncode}')
        rows = [s.split('\t') for s in (work / f'{label}.out').read_text().splitlines()]
        if nova:
            require(rows and rows.pop(0) == ['@toggle', '1'], f'{label}: Nova switch did not activate')
        if switches is not None:
            require(rows[::2] == [['@schema', s] for s in switches], f'{label}: schema switch failed')
            rows = rows[1::2]
        require([r[0] for r in rows] == keys, f'{label}: code alignment failed')
        lines = (work / f'{label}.err').read_text().splitlines()
        key_times = [float(x.split('\t')[1]) for x in lines if x.startswith('key-ms\t')]
        diagnostics = [x for x in lines if not x.startswith('key-ms\t')]
        require(len(key_times) == sum(map(len, keys)), f'{label}: missing timing records')
        require(all(proof and re.fullmatch(r'NOVA_SCORE [2-9]|NOVA_SCORE 1[012]', x) for x in diagnostics),
                f'{label}: unexpected diagnostics: {diagnostics[:4]}')
        if proof:
            require(diagnostics, 'Nova must return actual scores; a switch alone is not proof')
        p95 = lambda values: round(sorted(values)[math.ceil(0.95 * len(values)) - 1], 3)
        m = dict(key_p95_ms=p95(key_times), slowest_p95_ms=p95([float(r[1]) for r in rows]),
                 keys=len(key_times), over20=sum(t > 20 for t in key_times), peak_rss_kib=usage.ru_maxrss)
        if commit:
            m['space_p95_ms'] = p95([float(r[2]) for r in rows])
        if proof:
            m['scored_batches'] = len(diagnostics)
        return rows, m

    for schema, key, expected in zip(SCHEMAS, ('womf', 'womf', 'hello', 'nihon'), ('我们', '我们', 'hello', '日本')):
        rows, _ = run(schema, [key], f'smoke-{schema}')
        require(rows[0][3] == expected, f'{schema}: expected {expected!r}, got {rows[0][3]!r}')
        print(f'PASS {schema}: {key} → {expected}', flush=True)
    # Use one session, as the front end does when switching from the menu.
    switch_steps = [
        ('sbzr', 'womf', '我们'), ('sbzz', 'womf', '我们'),
        ('easy_en', 'hello', 'hello'), ('jaroomaji', 'nihon', '日本'),
        ('sbzr', 'womf', '我们'),
    ]
    switch_keys = [key for _, key, _ in switch_steps]
    rows, _ = run('sbzr', switch_keys, 'switch-four-modes', switches=[s for s, _, _ in switch_steps])
    require([r[3] for r in rows] == [t for _, _, t in switch_steps], 'same-session switch changed commit')
    print('PASS same session: sbzr → sbzz → easy_en → jaroomaji → sbzr', flush=True)
    rows, _ = run('sbzz', ['xnli', 'jmze'], 'collision')
    require([r[3] for r in rows] == ['心里', '见着'], f'weight regression: {rows}')
    rank = user / 'lua/sbzr_nova_rank.lua'
    original = rank.read_text()
    needle = "      if ok and type(scores) == 'table' then\n"
    require(original.count(needle) == 1, 'Nova proof hook no longer matches ranker')
    try:
        rank.write_text(original.replace(needle, needle + "        io.stderr:write('NOVA_SCORE ', #scores, '\\n')\n"))
        _, proof = run('sbzz', ['niglwjzijicesiyixw'], 'nova-proof', nova=True, proof=True)
        print(f"PASS Nova actual scoring: {proof['scored_batches']} batches, weights {MODEL_SHA}", flush=True)
    finally:
        rank.write_text(original)

    with (DATA / 'article-cases.tsv').open() as f:
        cases = list(csv.DictReader(f, delimiter='\t'))
    keys = [c['code'] for c in cases]
    per_mode, summaries = {}, {}
    for mode, i in (('off', 0), ('on', 0), ('on', 1), ('off', 1)):
        rows, metrics = run('sbzz', keys, f'sbzz-article-{mode}-{i}', nova=mode == 'on')
        commits = [r[3] for r in rows]
        if i == 0:
            per_mode[mode] = commits
        else:
            require(commits == per_mode[mode], f'{mode}: repeat changed space commits')
        hits = {s: sum(c['target'] == t for c, t in zip(cases, commits) if c['split'] == s)
                for s in ('dev', 'holdout')}
        metrics['hits'] = hits
        summaries[f'{mode}-{i}'] = metrics
        print(f'{mode}-{i}: {metrics}', flush=True)
    menus = {mode: run('sbzz', keys, f'sbzz-article-{mode}-menu', nova=mode == 'on', commit=False)[0]
             for mode in ('off', 'on')}
    with (work / 'article-results.tsv').open('w') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['split', 'source', 'code', 'target', 'off_commit', 'on_commit', 'off_rank', 'on_rank'])
        for i, c in enumerate(cases):
            target = c['target']
            candidates = [menus[m][i][2:] for m in ('off', 'on')]
            ranks = [a.index(target) + 1 if target in a else 'absent' for a in candidates]
            w.writerow([c[k] for k in ('split', 'source', 'code', 'target')]
                       + [per_mode[m][i] for m in ('off', 'on')] + ranks)
    with (ROOT / 'analysis/lexicon-quality/probes.tsv').open() as f:
        zr_keys = list(dict.fromkeys([c['code'] for c in csv.DictReader(f, delimiter='\t')] + keys))
    try:
        old = subprocess.check_output(['git', 'show', f'{UPSTREAM}:lua/sbzr_nova_rank.lua'], cwd=ROOT)
        for commit in (False, True):
            mode = 'commit' if commit else 'menu'
            rank.write_bytes(old)
            base, _ = run('sbzr', zr_keys, f'zr-upstream-{mode}', commit=commit)
            rank.write_text(original)
            new, _ = run('sbzr', zr_keys, f'zr-integrated-{mode}', commit=commit)
            start = 3 if commit else 2
            require([r[start:] for r in base] == [r[start:] for r in new], f'SBZR regression: {mode}')
            print(f'PASS SBZR {mode}: {len(zr_keys)}/{len(zr_keys)} exact parity', flush=True)
    finally:
        rank.write_text(original)
    # The installer deliberately leaves private tables out. Exercise the full
    # checkout's import order with synthetic overrides, never real user data.
    full_dict = (ROOT / 'sbzz.dict.yaml').read_text()
    for layer, entry in [('shortcut', '心理\txnli\t25000'),
                         ('userdb', '见责\tjmze\t16000'),
                         ('userdb.full', '')]:
        name = f'sbzr.chrome.extension/dicts/sbzr.{layer}'
        require(f'  - {name}\n' in full_dict, f'missing sbzz import: {name}')
        (user / f'{name}.dict.yaml').write_text(
            f'---\nname: {name}\nversion: fixture\ncolumns: [text, code, weight]\n...\n{entry}\n')
    (user / 'sbzz.dict.yaml').write_text(full_dict)
    command(['rime_deployer', '--build', user, shared, build], 'build-overrides')
    rows, _ = run('sbzz', ['xnli', 'jmze'], 'synthetic-overrides')
    require([r[3] for r in rows] == ['心理', '见责'], 'SBZZ base swallowed a synthetic override')
    print('PASS SBZZ shortcut and user table keep priority over base', flush=True)
    (work / 'summary.json').write_text(json.dumps(summaries, indent=2) + '\n')
    print('PASS: four-mode integration, actual Nova scoring, repeatable articles, SBZR parity and SBZZ overrides')


if __name__ == '__main__':
    main()
