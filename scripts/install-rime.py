#!/usr/bin/env python3
"""Install selected Triweave schemas into an existing Rime user directory.

The installer is additive: it appends selected schema IDs, installs only the
selected schemas and their public dictionary dependencies, never removes files,
never imports repository user data, and never restarts the input method.
"""
from __future__ import annotations
import argparse
import ctypes
import ctypes.util
import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {
    'all': ['sbzr', 'sbzr_pinyin', 'sbzr_mix', 'easy_en', 'jaroomaji'],
    'chinese': ['sbzr', 'sbzr_pinyin'],
    'english': ['easy_en'],
    'japanese': ['jaroomaji'],
}
MODEL_DIRS = {'sbzr': 'sbzr-nova-local', 'jaroomaji': 'sbzr-japanese-local'}
MERGEABLE_FILES = {Path('rime.lua')}
PRIVATE_TABLES = {
    'rime-data/dicts/sbzr.shortcut',
    'rime-data/dicts/sbzr.userdb',
    'rime-data/dicts/sbzr.userdb.full',
    'rime-data/dicts/sbzr.full',
    'rime-data/dicts/zdy',
    'rime-data/dicts.jp/jaroomaji.user',
}
EXTERNAL_JAPANESE_REV = 'dd225fbf9452f19cc6b51635388f8b563503df75'
EXTERNAL_JAPANESE = {
    'rime-data/dicts.jp/jaroomaji.kana_kigou': 'jaroomaji.kana_kigou.dict.yaml',
    'rime-data/dicts.jp/jaroomaji.mozc': 'jaroomaji.mozc.dict.yaml',
    'rime-data/dicts.jp/jaroomaji.jmdict': 'jaroomaji.jmdict.dict.yaml',
    'rime-data/dicts.jp/jaroomaji.mozcemoji': 'jaroomaji.mozcemoji.dict.yaml',
    'rime-data/dicts.jp/jaroomaji.kanjidic2': 'jaroomaji.kanjidic2.dict.yaml',
}
MODEL_SHA = {
    'sbzr': 'b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3',
    'jaroomaji': '29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673',
}
MODEL_WEIGHT = {'sbzr': 'gpt2.gguf', 'jaroomaji': 'model.gguf'}
WINDOWS_MODELS = {
    'sbzr': {
        'module': 'sbzr_nova_native.dll',
        'module_sha': '0146c371e9eb877c49a8403a0094583aad63d5e25e3a9f1d1dceec5a9220a1b6',
        'url': 'https://github.com/nova-ime/nova-model/releases/download/v1/gpt2.gguf',
    },
    'jaroomaji': {
        'module': 'sbzr_japanese_native.dll',
        'module_sha': '5a4d755cc192ee6365a2d0804811b8c0780cc29ed5615ada5115907678d27b83',
        'url': 'https://huggingface.co/Miwa-Keita/zenz-v3.2-small-gguf/resolve/ef3e66e3665fe6a19598e6578e9b88a994b647fd/ggml-model-Q5_K_M.gguf',
    },
}
FILE_NAME = re.compile(r'^[^/\\\0]+$')


def run(*args, capture=False, check=True):
    proc = subprocess.run([str(a) for a in args], check=False, text=True,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None)
    if check and proc.returncode:
        detail = (proc.stderr or '').strip()
        raise RuntimeError(detail or f'command failed: {args[0]}')
    return proc


def detect_target(frontend):
    system, home = platform.system(), Path.home()
    xdg = Path(os.getenv('XDG_DATA_HOME', home / '.local/share')).expanduser()
    if system == 'Linux':
        frontend = frontend or 'fcitx5'
        paths = {'fcitx5': xdg / 'fcitx5/rime', 'ibus': xdg / 'ibus/rime'}
    elif system == 'Darwin':
        frontend = frontend or 'fcitx5'
        paths = {'fcitx5': home / '.local/share/fcitx5/rime', 'squirrel': home / 'Library/Rime'}
    elif system == 'Windows':
        frontend = frontend or 'weasel'
        appdata = os.getenv('APPDATA')
        if not appdata:
            raise ValueError('APPDATA is unset; pass --rime-dir')
        paths = {'weasel': Path(appdata) / 'Rime'}
    else:
        raise ValueError(f'Unsupported OS: {system}')
    if frontend not in paths:
        raise ValueError(f'Unsupported frontend {frontend!r} on {system}; choose one of {", ".join(paths)}')
    return frontend, paths[frontend]


def tracked_files():
    result = run('git', '-C', ROOT, 'ls-files', '-z', capture=True)
    return {Path(item.decode('utf-8', 'surrogateescape'))
            for item in result.stdout.encode().split(b'\0') if item}


def source_bytes(path, tracked):
    path = Path(path)
    if path.is_absolute() or '..' in path.parts or path not in tracked:
        raise ValueError(f'Not a tracked installer source: {path}')
    candidate = ROOT / path
    if not candidate.is_file() or candidate.is_symlink():
        raise ValueError(f'Installer source is not a regular file: {path}')
    return candidate.read_bytes()


def is_private_table(name):
    return (name in PRIVATE_TABLES or '/userdb' in name or name.endswith(('.shortcut', '.user'))
            or name in ('sync/sbzr.txt', 'sync/dynamic_freq.txt'))


def import_tables(text):
    lines, in_imports, found = text.splitlines(keepends=True), False, False
    for line in lines:
        plain = line.rstrip('\r\n')
        if re.fullmatch(r'import_tables:\s*(?:#.*)?', plain):
            in_imports, found = True, True
            continue
        if in_imports:
            if plain.strip() and not line.startswith((' ', '\t', '#')):
                in_imports = False
            elif line.startswith('  - '):
                yield line[4:].split('#', 1)[0].strip()
    if not found:
        return


def filter_private_imports(data):
    lines, out, in_imports = data.decode('utf-8').splitlines(keepends=True), [], False
    for line in lines:
        plain = line.rstrip('\r\n')
        if re.fullmatch(r'import_tables:\s*(?:#.*)?', plain):
            in_imports = True
            out.append(line)
            continue
        if in_imports and plain.strip() and not line.startswith((' ', '\t', '#')):
            in_imports = False
        if in_imports and line.startswith('  - '):
            name = line[4:].split('#', 1)[0].strip()
            if is_private_table(name):
                continue
        out.append(line)
    return ''.join(out).encode('utf-8')


def schema_dependencies(schema_text):
    match = re.search(r'^  dependencies:\s*\n((?:^    -\s+[A-Za-z0-9_-]+\s*\n)*)', schema_text, re.M)
    return re.findall(r'^    -\s+([A-Za-z0-9_-]+)\s*$', match.group(1), re.M) if match else []


def dictionary_roots(schemas, tracked):
    names = set()
    pending_schemas = list(schemas)
    seen_schemas = set()
    while pending_schemas:
        schema = pending_schemas.pop()
        if schema in seen_schemas:
            continue
        seen_schemas.add(schema)
        text = source_bytes(f'{schema}.schema.yaml', tracked).decode('utf-8')
        pending_schemas.extend(schema_dependencies(text))
        # All translator dictionaries in the selected schema, including inline
        # helper translators and the mixed schema's referenced standalone tables.
        names.update(re.findall(r'^\s+dictionary:\s*([A-Za-z0-9_./-]+)', text, re.M))
    return names, seen_schemas


def lua_modules(schemas, tracked):
    registration = source_bytes('rime.lua', tracked).decode('utf-8')
    bindings = {}
    for line in registration.splitlines():
        match = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*require\([\'\"]([A-Za-z_][A-Za-z0-9_]*)[\'\"]\)', line)
        if match:
            variable, module = match.groups()
            bindings[variable] = (module, line)
    pending, registrations = [], {}
    pattern = r'\blua_(?:translator|filter|processor)@\*?([A-Za-z0-9_]+)'
    for schema in schemas:
        for candidate in (ROOT / f'{schema}.schema.yaml', ROOT / f'{schema}.custom.yaml'):
            if not candidate.is_file() or candidate.is_symlink():
                continue
            try:
                relative = candidate.relative_to(ROOT)
            except ValueError:
                continue
            if relative not in tracked:
                continue
            text = candidate.read_text(encoding='utf-8')
            for match in re.finditer(pattern, text):
                component = match.group(1)
                is_starred = text[match.start():match.end()].split('@', 1)[1].startswith('*')
                if is_starred:
                    pending.append(component)
                elif component not in bindings:
                    raise ValueError(f'Lua component {component!r} is not registered in rime.lua')
                else:
                    module, line = bindings[component]
                    pending.append(module)
                    registrations[component] = line
    modules = set()
    while pending:
        name = pending.pop()
        if name in modules:
            continue
        rel = Path('lua') / f'{name}.lua'
        text = source_bytes(rel, tracked).decode('utf-8')
        modules.add(name)
        pending.extend(re.findall(r'\brequire\([\'\"]([A-Za-z_][A-Za-z0-9_]*)[\'\"]\)', text))
    lines = sorted(set(registrations.values()))
    return modules, ('\n'.join(lines) + ('\n' if lines else '')).encode('utf-8')


def without_missing_schema_switches(data, selected_schemas):
    text = data.decode('utf-8')
    known = set(LANGUAGES['all'])
    missing = known - set(selected_schemas)
    def keep(match):
        stanza = match.group(0)
        selected = re.search(r'\bselect:\s*([A-Za-z0-9_-]+)', stanza)
        return '' if selected and selected.group(1) in missing else stanza
    text = re.sub(r'(?m)^[ \t]*-[ \t]*\{[^}\n]*\bselect:[^}\n]*\}(?:[^\n]*\n|$)', keep, text)
    return text.encode('utf-8')


def collect_bundle(schemas, tracked):
    bundle = {}
    def add(rel, data=None):
        rel = Path(rel)
        if rel.is_absolute() or '..' in rel.parts:
            raise ValueError(f'Unsafe install path: {rel}')
        if data is None:
            data = source_bytes(rel, tracked)
        if rel in bundle and bundle[rel] != data:
            raise ValueError(f'Conflicting staged files: {rel}')
        bundle[rel] = data

    runtime_needed = bool(set(schemas) & {'sbzr', 'sbzr_pinyin', 'jaroomaji', 'sbzr_mix'})
    module_names, rime_lua = lua_modules(schemas, tracked) if runtime_needed else (set(), b'')
    if runtime_needed:
        add('rime.lua', rime_lua)
        for name in sorted(module_names):
            add(Path('lua') / f'{name}.lua')

    roots, schema_files = dictionary_roots(schemas, tracked)
    for schema in sorted(schema_files):
        source_schema = source_bytes(f'{schema}.schema.yaml', tracked)
        add(f'{schema}.schema.yaml', without_missing_schema_switches(source_schema, schemas))
    for schema in schemas:
        custom = Path(f'{schema}.custom.yaml')
        if custom in tracked:
            add(custom, without_missing_schema_switches(source_bytes(custom, tracked), schemas))
    pending = set()
    rewritten = {}
    for name in roots:
        rel = Path(f'{name}.dict.yaml')
        raw = source_bytes(rel, tracked)
        raw_text = raw.decode('utf-8')
        safe = filter_private_imports(raw)
        rewritten[rel] = safe
        pending.update(dep for dep in import_tables(raw_text) if not is_private_table(dep))
    while pending:
        table = pending.pop()
        if is_private_table(table):
            continue
        rel = Path(f'{table}.dict.yaml')
        if rel in rewritten:
            add(rel, rewritten[rel])
            continue
        if rel in tracked:
            raw = source_bytes(rel, tracked)
            raw_text = raw.decode('utf-8')
            safe = filter_private_imports(raw)
            add(rel, safe)
            pending.update(dep for dep in import_tables(raw_text) if not is_private_table(dep))
        elif table in EXTERNAL_JAPANESE:
            filename = EXTERNAL_JAPANESE[table]
            url = f'https://raw.githubusercontent.com/lazyfoxchan/rime-jaroomaji/{EXTERNAL_JAPANESE_REV}/{filename}'
            add(rel, fetch_bytes(url))
        else:
            raise ValueError(f'Missing public dictionary dependency: {table}')
    for rel, data in rewritten.items():
        add(rel, data)
    return bundle, runtime_needed


def fetch_bytes(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'Triweave-Rime-Installer/1'})
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read()


def merge_schema_list(original, schemas):
    lines = original.splitlines(keepends=True)
    if original and not original.endswith('\n'):
        lines[-1] += '\n'
    top = [i for i, line in enumerate(lines) if line.strip() and not line.lstrip().startswith('#') and not line[0].isspace()]
    patch_heads = [i for i in top if re.fullmatch(r'patch:\s*(?:#.*)?\s*', lines[i].rstrip('\n'))]
    if not patch_heads:
        if top:
            raise ValueError('default.custom.yaml has no top-level patch: mapping; left unchanged')
        lines.append('patch:\n')
        patch_idx, patch_end = len(lines) - 1, len(lines)
    else:
        if len(patch_heads) != 1:
            raise ValueError('default.custom.yaml has multiple patch: mappings; left unchanged')
        patch_idx = patch_heads[0]
        patch_end = next((i for i in top if i > patch_idx), len(lines))
    candidates = [i for i in range(patch_idx + 1, patch_end) if re.match(r'^ {2}schema_list:', lines[i])]
    heads = [i for i in candidates if re.match(r'^ {2}schema_list:\s*(?:#.*)?(?:\n)?$', lines[i])]
    if len(heads) != len(candidates):
        raise ValueError('schema_list uses an unsupported YAML shape; left unchanged')
    if len(heads) > 1:
        raise ValueError('default.custom.yaml has multiple schema_list entries; left unchanged')
    if heads:
        idx = heads[0]
        end = next((i for i in range(idx + 1, patch_end)
                    if lines[i].strip() and not lines[i].lstrip().startswith('#')
                    and len(lines[i]) - len(lines[i].lstrip(' ')) <= 2), patch_end)
        block, existing = lines[idx + 1:end], set()
        for line in block:
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            match = re.fullmatch(r' {4}-\s*schema:\s*([A-Za-z0-9_-]+)\s*(?:#.*)?\n?', line)
            if not match:
                raise ValueError('schema_list uses an unsupported YAML shape; left unchanged')
            existing.add(match.group(1))
        lines[end:end] = [f'    - schema: {schema}\n' for schema in schemas if schema not in existing]
    else:
        lines[patch_end:patch_end] = ['  schema_list:\n', *[f'    - schema: {schema}\n' for schema in schemas]]
    return ''.join(lines)


def download_verified(url, dest, expected):
    if dest.is_file() and sha256(dest) == expected:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f'Downloading {dest.name}…', flush=True)
    request = urllib.request.Request(url, headers={'User-Agent': 'Triweave-Rime-Installer/1'})
    with tempfile.TemporaryDirectory(dir=dest.parent) as staging:
        tmp = Path(staging) / dest.name
        with urllib.request.urlopen(request, timeout=120) as response, tmp.open('wb') as out:
            shutil.copyfileobj(response, out, 1024 * 1024)
        if sha256(tmp) != expected:
            raise ValueError(f'SHA-256 mismatch for {dest.name}; existing file left untouched')
        tmp.replace(dest)


def install_windows_model(kind, stage, cache):
    """Copy the repo's prebuilt x64 module into the user config and fetch its weights.

    Weasel cannot load a module compiled for another frontend. The DLLs under
    windows/artifacts are the build already pinned for x64 Weasel Lua 5.4.
    """
    spec = WINDOWS_MODELS[kind]
    package = ROOT / 'windows' / 'artifacts'
    module = package / spec['module']
    if not module.is_file() or sha256(module) != spec['module_sha']:
        raise ValueError(f'Bundled Windows module is missing or does not match its pin: {module}')
    runtime = stage / MODEL_DIRS[kind]
    runtime.mkdir(parents=True, exist_ok=True)
    weight = cache / spec['module'].replace('.dll', '') / MODEL_WEIGHT[kind]
    download_verified(spec['url'], weight, MODEL_SHA[kind])
    digest = sha256(module)[:16]
    name = f'{module.stem}-{digest}{module.suffix}'
    (runtime / name).write_bytes(module.read_bytes())
    (runtime / MODEL_WEIGHT[kind]).write_bytes(weight.read_bytes())
    for extra in ('libc++.dll', 'libunwind.dll'):
        source = package / extra
        if not source.is_file():
            raise ValueError(f'Bundled Windows runtime is missing: {source}')
        (runtime / extra).write_bytes(source.read_bytes())
    (runtime / 'runtime.txt').write_text(f'{name}\n\n', encoding='ascii')


def run_model(script, args, stage, cache):
    command = [sys.executable, ROOT / 'scripts' / script, '--rime-dir', stage, '--no-reload']
    if script == 'install-nova-model.py':
        command += ['--cache-dir', cache / 'sbzr-nova']
        if args.frontend:
            command += ['--frontend', args.frontend]
    else:
        command += ['--cache-dir', cache / 'japanese-gpt2']
        if args.frontend in ('fcitx5', 'ibus'):
            command += ['--frontend', args.frontend]
        elif platform.system() == 'Darwin' and args.frontend != 'fcitx5':
            raise ValueError('The Japanese offline model installer supports macOS Fcitx5 only; pass --skip-model to omit it')
    run(*command)


def model_valid(directory, kind):
    try:
        if not directory.is_dir() or directory.is_symlink():
            return False
        lines = (directory / 'runtime.txt').read_text(encoding='utf-8').splitlines()
        if len(lines) < 2 or not FILE_NAME.fullmatch(lines[0]):
            return False
        weight = directory / MODEL_WEIGHT[kind]
        if not (directory / lines[0]).is_file() or not weight.is_file():
            return False
        return sha256(weight) == MODEL_SHA[kind]
    except (OSError, UnicodeError):
        return False


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def same_as_repository_source(target, relative):
    source = ROOT / relative
    destination = target / relative
    try:
        return source.is_file() and destination.resolve(strict=True) == source.resolve(strict=True)
    except (OSError, RuntimeError):
        return False


def safe_target_file(path):
    if path.is_symlink():
        raise ValueError(f'refusing to follow a symlink in the destination: {path.name}')
    return path.exists()


def merge_lua_registrations(existing, requested):
    def pairs(data):
        result = {}
        for line in data.decode('utf-8').splitlines():
            match = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*require\([\'\"]([A-Za-z_][A-Za-z0-9_]*)[\'\"]\)', line)
            if match:
                result[match.group(2)] = (match.group(1), line)
        return result
    have, need = pairs(existing), pairs(requested)
    lines = existing.decode('utf-8')
    additions = []
    for module, (variable, line) in need.items():
        if module in have:
            if have[module][0] != variable:
                raise ValueError(f'rime.lua already loads {module} as {have[module][0]}, expected {variable}')
            continue
        same_variable = next((m for m, (v, _) in have.items() if v == variable), None)
        if same_variable and same_variable != module:
            raise ValueError(f'rime.lua already assigns {variable} to another Lua module')
        additions.append(line)
    if additions and re.search(r'^\s*return\b', lines, re.M):
        raise ValueError('existing rime.lua ends its top-level chunk before plugin registration; refusing to rewrite it')
    if not additions:
        return existing
    separator = '' if not lines or lines.endswith('\n') else '\n'
    return (lines + separator + '\n'.join(additions) + '\n').encode('utf-8')


def preflight(target, bundle, model_dirs):
    conflicts, model_overwrites = [], []
    for rel, data in bundle.items():
        probe = target
        for part in rel.parts:
            probe = probe / part
            if probe.is_symlink():
                conflicts.append(rel)
                break
        else:
            if same_as_repository_source(target, rel):
                continue
            dest = target / rel
            if not safe_target_file(dest):
                continue
            if not dest.is_file():
                conflicts.append(rel)
            elif dest.read_bytes() != data:
                if rel.parts[0] in model_dirs:
                    model_overwrites.append(rel)
                elif rel in MERGEABLE_FILES:
                    continue
                else:
                    conflicts.append(rel)
    if conflicts:
        raise ValueError('The following existing path conflicts with installation; nothing was written. Back it up or choose another --rime-dir: '
                         + ', '.join(map(str, conflicts[:12])) + (' …' if len(conflicts) > 12 else ''))
    return model_overwrites




def atomic_write(path, data, mode=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.triweave-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if mode is not None:
            os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        try: os.unlink(temp)
        except FileNotFoundError: pass


def write_bundle(target, bundle, model_dirs):
    created, replaced = [], []
    backup_dir = Path(tempfile.mkdtemp(prefix='.triweave-backup-', dir=target))
    try:
        for rel, data in sorted(bundle.items()):
            if same_as_repository_source(target, rel):
                continue
            dest = target / rel
            if safe_target_file(dest):
                old = dest.read_bytes()
                if old == data:
                    continue
                if rel.parts[0] not in model_dirs and rel not in MERGEABLE_FILES:
                    raise ValueError(f'refusing to overwrite existing file: {rel}')
                backup = backup_dir / rel
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, backup)
                replaced.append((dest, backup))
            else:
                created.append(dest)
            atomic_write(dest, data)
        return created, replaced, backup_dir
    except Exception:
        for path in reversed(created):
            try: path.unlink()
            except FileNotFoundError: pass
        for path, backup in reversed(replaced):
            atomic_write(path, backup.read_bytes())
        shutil.rmtree(backup_dir, ignore_errors=True)
        raise


def append_schema_ids(text, schemas):
    result = merge_schema_list(text, schemas)
    if result == text:
        return text
    return result


def choose_language(value):
    aliases = {'zh':'chinese','cn':'chinese','en':'english','ja':'japanese','jp':'japanese'}
    if value: return aliases.get(value, value)
    if not sys.stdin.isatty():
        raise ValueError('Non-interactive use requires --language')
    options = [('all','全部：双拼 + 全拼 + 日语 + 英文'), ('chinese','仅中文：双拼 + 全拼'),
               ('english','仅英文'), ('japanese','仅日语')]
    print('选择安装内容：')
    for i, (_, label) in enumerate(options, 1): print(f'  {i}. {label}')
    answer = input('请输入 1–4 [1]: ').strip() or '1'
    if not answer.isdecimal() or not 1 <= int(answer) <= len(options):
        raise ValueError('无效选项；请输入 1 到 4')
    return options[int(answer)-1][0]


def main():
    parser = argparse.ArgumentParser(description='Install selected Triweave language schemas into a Rime user directory without replacing other products.')
    parser.add_argument('--language', choices=tuple(LANGUAGES) + ('zh','cn','en','ja','jp'))
    parser.add_argument('--frontend', choices=('fcitx5','ibus','squirrel','weasel'))
    parser.add_argument('--rime-dir', type=Path)
    parser.add_argument('--skip-model', action='store_true', help='Do not install the selected Chinese/Japanese offline models')
    parser.add_argument('--lua-version', choices=('5.2','5.3','5.4'), help='Override detected frontend Lua ABI for model builds')
    parser.add_argument('--lua-host', type=Path, help='Lua host library/plugin used by the target frontend')
    parser.add_argument('--no-deploy', action='store_true', help='Install files but leave Rime deployment to the frontend menu')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    try:
        language = choose_language(args.language)
        if language not in LANGUAGES: raise ValueError(f'Unknown language selection: {language}')
        frontend, auto_target = detect_target(args.frontend)
        arg_target = args.rime_dir.expanduser() if args.rime_dir else auto_target
        if arg_target.is_symlink() and not args.rime_dir:
            raise ValueError(f'Rime directory is a symlink. Pass --rime-dir explicitly to confirm: {arg_target}')
        target = arg_target.resolve()
        if target.exists() and not target.is_dir(): raise ValueError(f'Rime target is not a directory: {target}')
        if target.exists() and (target / 'default.custom.yaml').is_symlink():
            raise ValueError('default.custom.yaml is a symlink; refusing to edit an external configuration file')
        if Path(__file__).resolve().parents[1] == target:
            # A repository cloned directly into the Rime directory is a supported layout.
            print('Target is the checked-out Triweave repository; no duplicate copy will be made.')

        schemas = LANGUAGES[language]
        tracked = tracked_files()
        bundle, has_runtime = collect_bundle(schemas, tracked)
        default_path = target / 'default.custom.yaml'
        current_custom = default_path.read_bytes() if default_path.is_file() else b''
        merged_custom = append_schema_ids(current_custom.decode('utf-8'), schemas).encode('utf-8')
        rime_lua = Path('rime.lua')
        existing_lua = target / rime_lua
        if rime_lua in bundle and existing_lua.is_file() and not existing_lua.is_symlink():
            bundle[rime_lua] = merge_lua_registrations(existing_lua.read_bytes(), bundle[rime_lua])

        selected_models = [name for name in ('sbzr','jaroomaji') if name in schemas]
        needed_models = [] if args.skip_model else [name for name in selected_models if not model_valid(target / MODEL_DIRS[name], name)]
        if platform.system() == 'Darwin' and 'jaroomaji' in needed_models and frontend != 'fcitx5':
            raise ValueError('The Japanese model installer currently requires macOS Fcitx5. No files were changed; rerun with --skip-model.')
        model_dir_names = {MODEL_DIRS[name] for name in needed_models}
        conflict = preflight(target, bundle, model_dir_names)
        actions = [f'keep {p} (already in source checkout)' for p in sorted(bundle) if same_as_repository_source(target, p)]
        actions += [f'copy {p}' for p in sorted(bundle) if not same_as_repository_source(target, p) and not (target/p).is_file()]
        actions += [f'keep {p} (identical)' for p,b in bundle.items() if not same_as_repository_source(target, p) and (target/p).is_file() and (target/p).read_bytes()==b]
        actions += [f'add schema to default.custom.yaml: {s}' for s in schemas
                    if not re.search(rf'^\s{{4}}-\s*schema:\s*{re.escape(s)}\s*$', current_custom.decode('utf-8'), re.M)]
        actions += [f'install model: {name}' for name in needed_models]
        print(f'Language: {language}; frontend: {frontend}; Rime directory: {target}')
        print(f'Selected schemas: {", ".join(schemas)}; assets: {len(bundle)} files; models: {", ".join(needed_models) if needed_models else "none"}')
        if args.dry_run:
            for action in actions: print('  '+action)
            print('Dry run: no directories, downloads, files, or settings were changed.')
            return 0

        # Stage and, by default, install selected models before touching the target.
        stage_cache = Path(os.getenv('XDG_CACHE_HOME') or Path.home()/'.cache').expanduser() / 'triweave-rime' / 'install-staging'
        stage_cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='install-', dir=stage_cache) as tempdir:
            stage = Path(tempdir) / 'rime'
            stage.mkdir()
            for rel,data in bundle.items():
                out=stage/rel; out.parent.mkdir(parents=True,exist_ok=True); out.write_bytes(data)
            if needed_models:
                if platform.system() == 'Windows':
                    cache = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'Triweave' / 'RimeModels'
                else:
                    cache = Path(os.getenv('XDG_CACHE_HOME') or Path.home()/'.cache') / 'triweave-rime'
                for name in needed_models:
                    if platform.system() == 'Windows':
                        install_windows_model(name, stage, cache)
                        continue
                    script='install-nova-model.py' if name=='sbzr' else 'install-japanese-gpt2.py'
                    command=[sys.executable,ROOT/'scripts'/script,'--rime-dir',stage,'--no-reload','--cache-dir',cache/name]
                    if frontend in ('fcitx5','ibus'): command += ['--frontend',frontend]
                    if args.lua_version: command += ['--lua-version',args.lua_version]
                    if args.lua_host: command += ['--lua-host',args.lua_host.expanduser()]
                    run(*command)
            staged={}
            for item in stage.rglob('*'):
                if item.is_symlink(): raise ValueError(f'Staged installer created an unexpected symlink: {item.relative_to(stage)}')
                if item.is_file(): staged[item.relative_to(stage)]=item.read_bytes()
            conflicts=preflight(target,staged,model_dir_names)
            if conflicts: print('Model files to update: '+', '.join(map(str,conflicts)))

            target.mkdir(parents=True, exist_ok=True)
            created=[]; replaced=[]; bundle_backup=None
            config_backup=current_custom if default_path.exists() else None
            try:
                created,replaced,bundle_backup=write_bundle(target,staged,model_dir_names)
                if merged_custom != current_custom:
                    if not default_path.exists(): created.append(default_path)
                    atomic_write(default_path,merged_custom)
                if not args.no_deploy:
                    deployer=shutil.which('rime_deployer')
                    if deployer:
                        run(deployer,'--build',target)
                        print('Rime 配置已编译；没有重启或杀掉输入法进程。')
                    else:
                        print('未找到 rime_deployer；文件已安装，请从输入法菜单重新部署。')
                else:
                    print('文件已安装；请之后从输入法菜单重新部署。')
            except Exception:
                if default_path.exists() and config_backup is not None: atomic_write(default_path,config_backup)
                elif default_path in created:
                    try: default_path.unlink()
                    except FileNotFoundError: pass
                for path in reversed(created):
                    try: path.unlink()
                    except FileNotFoundError: pass
                for path, old in reversed(replaced): atomic_write(path,old.read_bytes())
                if bundle_backup: shutil.rmtree(bundle_backup,ignore_errors=True)
                raise
            if bundle_backup: shutil.rmtree(bundle_backup,ignore_errors=True)
        print(f'安装完成：仅为所选方案添加了文件和菜单入口。目标用户目录中的其他方案、配置、词库和学习数据未被清除。')
        if selected_models and not args.skip_model:
            print('中文和日文离线模型按所选语言默认安装；可用 --skip-model 跳过。')
        return 0
    except (OSError,UnicodeError,ValueError,RuntimeError,subprocess.CalledProcessError,URLError) as error:
        print(f'安装失败：{error}',file=sys.stderr)
        return 1


if __name__=='__main__':
    raise SystemExit(main())
