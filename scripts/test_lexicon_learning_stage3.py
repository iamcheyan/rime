#!/usr/bin/env python3
"""Stage 3 reproducible learning harness.

Verifies that phrase learning works end-to-end:
  1. Start fresh sandbox (Stage 1 baseline)
  2. Enable user dict & encoder (don't modify repo defaults outside sandbox)
  3. Input a novel four-character phrase not in any word table
  4. Commit it (space key)
  5. Re-input the same code
  6. Assert: phrase ranks in top 6 candidates

Output JSON includes:
  - Full replay I/O transcript
  - Candidate rankings before & after
  - TableTranslator.Memorize() side effects (encoder phrase entries)
  - Diagnostic: does user_dict have the entry?

Usage:
  python3 scripts/test_lexicon_learning_stage3.py \\
    --stage1-acceptance /tmp/sbzr-lexicon-accept-X/acceptance.json \\
    --test-phrase 春天西瓜 \\
    --test-code cptmxigw --tmp-root /dev/shm \\
    --output analysis/lexicon-quality/learning.final.json

Returns 0 (PASS) or 1 (FAIL) or 2 (ERROR).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import yaml


def sha256(data):
    if isinstance(data, str):
        data = data.encode('utf-8')
    return hashlib.sha256(data).hexdigest()


def run_checked(cmd, env, cwd, label, timeout=30):
    """Run command and capture output."""
    result = subprocess.run(cmd, env=env, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f'{label} failed (exit {result.returncode}):\nstdout: {result.stdout}\nstderr: {result.stderr}')
    return result.stdout, result.stderr


def prepare_learning_sandbox(acceptance_json, shared, rime_include, rime_library, lua_plugin, tmp_root):
    """
    Clone Stage 1 sandbox and patch for learning.

    Returns: (run_dir, user_dir, build_dir, replay_exe)
    """
    acceptance = json.loads(acceptance_json.read_text(encoding='utf-8'))

    stage = acceptance.get('stage')
    if acceptance.get('result') != 'PASS' or stage not in (1, 2):
        raise ValueError(f'expected a passing Stage 1 or Stage 2 acceptance, got stage={stage} result={acceptance.get("result")}')

    stage1_user = Path(acceptance['provenance']['sandbox'])
    if not stage1_user.exists():
        raise FileNotFoundError(f'acceptance sandbox not found: {stage1_user}')

    # Create fresh learning sandbox
    run = Path(tempfile.mkdtemp(prefix='sbzr-learning-', dir=str(tmp_root)))
    user = run / 'user'
    user.mkdir(parents=True, exist_ok=True)

    # Copy all config & build artifacts from stage 1
    for name in ('sbzr.schema.yaml', 'sbzr.custom.yaml', 'sbzr.dict.yaml',
                 'easy_en.schema.yaml', 'easy_en.custom.yaml', 'easy_en.dict.yaml',
                 'rime.lua', 'default.custom.yaml', 'user.yaml',
                 'key_bindings.yaml', 'key_bindings.custom.yaml',
                 'punctuation.yaml', 'pinyin.yaml', 'symbols.yaml', 'grammar.yaml'):
        src = stage1_user / name
        if src.exists():
            shutil.copy2(src, user / name)

    # Copy subdirectories
    for subdir in ('lua', 'opencc', 'sbzr.chrome.extension'):
        src = stage1_user / subdir
        if src.exists():
            shutil.copytree(src, user / subdir, dirs_exist_ok=True)

    # Copy base dicts
    for name in ('sbzr_common34.dict.yaml', 'sbzr_extra.dict.yaml'):
        src = stage1_user / name
        if src.exists():
            shutil.copy2(src, user / name)

    # Copy build artifacts: the learning variant recompiles its own schema and
    # must never deploy into (or otherwise mutate) the Stage 2 acceptance build.
    build_src = stage1_user / 'build'
    build_dst = user / 'build'
    if build_src.exists():
        shutil.copytree(build_src, build_dst)

    # Patch sbzr.custom.yaml to ENABLE user learning
    custom_path = user / 'sbzr.custom.yaml'
    if custom_path.exists():
        custom = custom_path.read_text(encoding='utf-8')
        # Remove disable lines added by stage1 preparation
        custom = re.sub(r'\n  "translator/enable_user_dict": false\n', '\n', custom)
        custom = re.sub(r'\n  "easy_en/enable_user_dict": false\n', '\n', custom)
        for key in ('translator/enable_user_dict', 'translator/encode_commit_history', 'translator/enable_encoder'):
            custom = re.sub(rf'\n  "{re.escape(key)}": (?:true|false)\n', '\n', custom)
            custom = custom.rstrip() + f'\n  "{key}": true\n'
        custom_path.write_text(custom, encoding='utf-8')

    # Build the temporary learning-enabled schema. Stage 1/2 acceptance
    # templates intentionally compile user dictionaries off.
    home = run / 'home'
    home.mkdir(parents=True, exist_ok=True)
    deploy_env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home/'config'),
                      XDG_DATA_HOME=str(home/'data'), XDG_CACHE_HOME=str(home/'cache'))
    build_log = run / 'learning-enable-deploy.log'
    with build_log.open('w', encoding='utf-8') as log:
        result = subprocess.run(['rime_deployer', '--build', str(user), str(shared), str(user/'build')],
                                env=deploy_env, cwd=run, stdout=log, stderr=subprocess.STDOUT, timeout=120)
    if result.returncode:
        raise RuntimeError(f'learning-enabled sandbox deploy failed: {build_log}')
    compiled = (user/'build/sbzr.schema.yaml').read_text(encoding='utf-8')
    translator = yaml.safe_load(compiled).get('translator', {})
    if not translator.get('enable_user_dict') or not translator.get('encode_commit_history') or not translator.get('enable_encoder'):
        raise RuntimeError(f'compiled SBZR learning settings are not enabled: {translator}')

    replay_exe = stage1_user.parent / 'replay'
    if not replay_exe.exists():
        replay_exe = build_dst / 'replay'
    if not replay_exe.exists():
        raise FileNotFoundError(f'replay binary not found for {stage1_user}')

    return run, user, build_dst, replay_exe, home


def run_replay(replay_exe, user_dir, shared_dir, schema, input_sequence, home_dir, lua_plugin=None):
    """
    Run replay binary with Rime session.

    input_sequence: list of strings, each one line of replay input
      - Regular text: type characters one by one
      - '@commit': press Space key
      - '@candidate N': select candidate N

    Returns: (stdout, stderr, exit_code)
    """
    env = dict(os.environ,
               PATH=os.environ.get('PATH', os.defpath),
               LANG='C.UTF-8',
               HOME=str(home_dir),
               XDG_CONFIG_HOME=str(home_dir / 'config'),
               XDG_DATA_HOME=str(home_dir / 'data'),
               XDG_CACHE_HOME=str(home_dir / 'cache'),
               XDG_STATE_HOME=str(home_dir / 'state'),
               TMPDIR=str(user_dir),
               PYTHONDONTWRITEBYTECODE='1')
    if lua_plugin:
        env['LD_PRELOAD'] = str(lua_plugin)

    input_text = '\n'.join(input_sequence) + '\n'

    result = subprocess.run(
        [str(replay_exe), str(user_dir), str(shared_dir), schema],
        input=input_text,
        capture_output=True,
        text=True,
        env=env,
        timeout=30
    )

    return result.stdout, result.stderr, result.returncode


def parse_replay_output(stdout):
    """
    Parse replay output.

    Format per line (unless @-prefixed):
      code<TAB>elapsed_ms<TAB>candidate1<TAB>candidate2<TAB>...

    Returns: list of (code, [candidates])
    """
    rounds = []
    for line in stdout.strip().split('\n'):
        if not line.strip():
            continue
        if line.startswith('@commit\t'):
            # Commit output: @commit<TAB>text
            text = line.split('\t', 1)[1] if '\t' in line else ''
            rounds.append(('@commit', text))
        elif line.startswith('@'):
            continue
        else:
            parts = line.split('\t')
            if len(parts) >= 2:
                code = parts[0]
                candidates = parts[2:] if len(parts) > 2 else []
                rounds.append((code, candidates))

    return rounds


def test_phrase_learning(acceptance_json, phrase, code, shared, rime_include, rime_library, lua_plugin, tmp_root):
    """
    Execute full Stage 3 learning test.

    Returns: (exit_code, report_dict)
    """
    acceptance = json.loads(acceptance_json.read_text(encoding='utf-8'))
    report = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'test_phrase': phrase,
        'test_code': code,
        'stage': 'phase1_prepare',
        'result': 'PENDING',
        'details': {}
    }

    try:
        # Prepare sandbox
        report['stage'] = 'phase1_prepare'
        run, user, build, replay_exe, home = prepare_learning_sandbox(
            acceptance_json, shared, rime_include, rime_library, lua_plugin, tmp_root)
        report['sandbox'] = str(user)
        report['details']['sandbox_created'] = True

        # The target must be absent from every imported public dictionary. Do not
        # read any user DB; the sandbox is newly created and contains none.
        report['stage'] = 'phase2_static_absence_check'
        schema = (user / 'sbzr.schema.yaml').read_text(encoding='utf-8')
        dict_header = (user / 'sbzr.dict.yaml').read_text(encoding='utf-8').split('import_tables:\n', 1)[1].split('\n...', 1)[0]
        imports = re.findall(r'^  - (\S+)$', dict_header, re.M)
        tables = []
        for table in imports:
            if 'userdb' in table or table.endswith('.user'):
                continue
            dictionary = user / (table + '.dict.yaml')
            if not dictionary.is_file():
                raise FileNotFoundError(f'imported public dictionary is missing: {dictionary}')
            tables.append(dictionary)
        static_hits = []
        for dictionary in tables:
            for line_number, line in enumerate(dictionary.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
                if line and not line.startswith('#') and line.split('\t', 1)[0] == phrase:
                    static_hits.append(f'{dictionary.name}:{line_number}')
        report['details']['static_dictionary_files_checked'] = len(tables)
        report['details']['static_target_hits'] = static_hits
        report['details']['stage3_snapshot_stage'] = acceptance.get('stage')
        if static_hits:
            raise ValueError(f'test phrase already exists in a static dictionary: {static_hits}')

        # Phase 1: Input code before commit. This may surface an LM-generated
        # composition, but it is not a stored lexicon entry (proved above).
        report['stage'] = 'phase3_initial_input'
        stdout1, stderr1, rc1 = run_replay(replay_exe, user, shared, 'sbzr', [code], home, lua_plugin)
        if rc1:
            raise RuntimeError(f'initial API replay failed: {stderr1}')
        rounds1 = parse_replay_output(stdout1)
        report['details']['initial_input_rc'] = rc1

        candidates_before = []
        if rounds1 and isinstance(rounds1[0], tuple) and rounds1[0][0] == code:
            candidates_before = rounds1[0][1][:6]
        report['details']['candidates_before_commit'] = candidates_before

        if not candidates_before or candidates_before[0] != phrase:
            raise RuntimeError(f'test phrase not available for a real candidate selection before commit: {candidates_before}')

        # Phase 2: Select and commit the generated composition through Rime.
        report['stage'] = 'phase4_commit'
        stdout_commit, stderr_commit, rc_commit = run_replay(
            replay_exe, user, shared, 'sbzr', [code, '@commit'], home, lua_plugin)
        rounds_commit = parse_replay_output(stdout_commit)
        report['details']['commit_rc'] = rc_commit
        if rc_commit:
            raise RuntimeError(f'commit API replay failed: {stderr_commit}')

        committed_text = None
        for entry in rounds_commit:
            if entry[0] == '@commit':
                committed_text = entry[1]
                break
        report['details']['committed_text'] = committed_text
        if committed_text != phrase:
            raise RuntimeError(f'Rime committed {committed_text!r}, expected {phrase!r}')
        learned_store = user / 'sbzr_learned_sentence.userdb'
        report['details']['synthetic_user_databases'] = sorted(
            str(p.relative_to(user)) for p in user.rglob('*.userdb'))
        report['details']['synthetic_learned_store'] = str(learned_store.relative_to(user)) if learned_store.exists() else None
        if not learned_store.exists():
            raise RuntimeError('the local learned-sentence store was not created by the synthetic commit')

        # Disable both other phrase sources in this temporary sandbox before
        # requery: the second result must now come from persisted user learning.
        report['stage'] = 'phase5_rebuild_without_phrase_generation'
        if schema.count('enable_sentence: true') != 1:
            raise RuntimeError('expected one source enable_sentence: true setting')
        schema = schema.replace('enable_sentence: true', 'enable_sentence: false', 1)
        if schema.count('    reset: 1') < 1:
            raise RuntimeError('expected the sandbox Nova switch reset value')
        schema = re.sub(r'(name: sbzr_nova_on\n\s+reset:) 1', r'\1 0', schema, count=1)
        (user / 'sbzr.schema.yaml').write_text(schema, encoding='utf-8')
        custom_path = user / 'sbzr.custom.yaml'
        custom = custom_path.read_text(encoding='utf-8')
        sentence_setting = '  "translator/enable_sentence": true'
        if custom.count(sentence_setting) == 1:
            custom = custom.replace(sentence_setting, '  "translator/enable_sentence": false', 1)
        else:
            custom = custom.rstrip() + '\n  "translator/enable_sentence": false\n'
        custom_path.write_text(custom, encoding='utf-8')
        deployment_log = run / 'learning-redeploy.log'
        env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home/'config'),
                   XDG_DATA_HOME=str(home/'data'), XDG_CACHE_HOME=str(home/'cache'))
        with deployment_log.open('w', encoding='utf-8') as log:
            deploy = subprocess.run(['rime_deployer', '--build', str(user), str(shared), str(user/'build')],
                                    env=env, cwd=run, stdout=log, stderr=subprocess.STDOUT, timeout=120)
        report['details']['learning_deploy_exit'] = deploy.returncode
        report['details']['learning_deploy_log'] = str(deployment_log)
        if deploy.returncode or not (user/'build/sbzr.table.bin').is_file():
            raise RuntimeError('temporary user-learning schema redeploy failed')

        # Phase 3: Re-input with GPT-2 and table sentence generation disabled.
        report['stage'] = 'phase6_requery_user_dictionary_only'
        stdout2, stderr2, rc2 = run_replay(replay_exe, user, shared, 'sbzr', [code], home, lua_plugin)
        if rc2:
            raise RuntimeError(f'requery API replay failed: {stderr2}')
        rounds2 = parse_replay_output(stdout2)
        report['details']['requery_rc'] = rc2

        candidates_after = []
        if rounds2 and isinstance(rounds2[0], tuple) and rounds2[0][0] == code:
            candidates_after = rounds2[0][1][:30]  # Keep more for ranking check
        report['details']['candidates_after_commit'] = candidates_after[:6]

        # Phase 4: Check ranking
        report['stage'] = 'phase5_analysis'
        rank_in_first = None
        rank_in_second = None

        for idx, cand in enumerate(candidates_before, 1):
            if cand == phrase:
                rank_in_first = idx
                break

        for idx, cand in enumerate(candidates_after, 1):
            if cand == phrase:
                rank_in_second = idx
                break

        report['details']['rank_before'] = rank_in_first
        report['details']['rank_after'] = rank_in_second

        # Determine result
        report['stage'] = 'phase7_verdict'
        if rank_in_second is not None and rank_in_second <= 6:
            report['result'] = 'PASS'
            report['exit_code'] = 0
            report['details']['pass_reason'] = f'phrase ranked #{rank_in_second} in top 6 after learning'
        else:
            report['result'] = 'FAIL'
            report['exit_code'] = 1
            if rank_in_second is None:
                report['details']['fail_reason'] = f'phrase not found in top 30 candidates after learning'
            else:
                report['details']['fail_reason'] = f'phrase ranked #{rank_in_second} (outside top 6)'

        # Store raw transcripts
        report['details']['replay_first_stdout'] = stdout1[:2000]
        report['details']['replay_commit_stdout'] = stdout_commit[:2000]
        report['details']['replay_second_stdout'] = stdout2[:2000]

    except Exception as e:
        report['result'] = 'ERROR'
        report['exit_code'] = 2
        report['details']['error'] = str(e)
        import traceback
        report['details']['traceback'] = traceback.format_exc()

    return report['exit_code'], report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage1-acceptance', type=Path, required=True,
                   help='passing acceptance.json from Stage 1 or Stage 2')
    p.add_argument('--test-phrase', type=str, default='春天西瓜',
                   help='Four-character phrase to learn')
    p.add_argument('--test-code', type=str, default='cptmxigw',
                   help='Code for the test phrase')
    p.add_argument('--shared', type=Path, default=Path('/usr/share/rime-data'))
    p.add_argument('--rime-include', type=Path, default=Path('/usr/include'))
    p.add_argument('--rime-library', default='-l:librime.so.1')
    p.add_argument('--lua-plugin', type=Path,
                   default=Path('/usr/lib/x86_64-linux-gnu/rime-plugins/librime-lua.so'))
    p.add_argument('--tmp-root', type=Path, default=Path('/tmp'), help='isolated scratch directory with enough room for sandbox metadata')
    p.add_argument('--output', type=Path)
    a = p.parse_args()

    if not a.stage1_acceptance.exists():
        print(f'error: {a.stage1_acceptance} not found', file=sys.stderr)
        return 2

    if not a.shared.exists():
        print(f'error: {a.shared} not found', file=sys.stderr)
        return 2

    exit_code, report = test_phrase_learning(
        a.stage1_acceptance, a.test_phrase, a.test_code,
        a.shared, a.rime_include, a.rime_library, a.lua_plugin, a.tmp_root.resolve())

    # Output
    out_path = a.output or Path(f'test_learning_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f'\n--- Stage 3 Learning Test: {report["result"]} ---')
    print(f'Phrase: {report["test_phrase"]} | Code: {report["test_code"]}')
    print(f'Rank before: {report["details"].get("rank_before")} | Rank after: {report["details"].get("rank_after")}')
    print(f'Output: {out_path}')

    return exit_code


if __name__ == '__main__':
    sys.exit(main())
