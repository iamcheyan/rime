#!/usr/bin/env python3
"""Build and install the offline Zenzai Japanese candidate reranker for Rime (macOS/Linux)."""
import argparse
import ctypes
import ctypes.util
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
ZENZ_MODELS = {
    'small': {
        'repo': 'Miwa-Keita/zenz-v3.2-small-gguf',
        'rev': 'ef3e66e3665fe6a19598e6578e9b88a994b647fd',
        'sha256': '29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673',
        'desc': 'Zenz v3.2 Small (~70 MB, Q5_K_M)',
    },
    'xsmall': {
        'repo': 'Miwa-Keita/zenz-v3.2-xsmall-gguf',
        'rev': '42cab8392a3727d1cf80932cf2275b7d523fbb9f',
        'sha256': '00c64b3d318045a708d0cad5434faccab10f5481a49e6362864551fd0995fa58',
        'desc': 'Zenz v3.2 XSmall (~20 MB, Q5_K_M)',
    },
}
MODEL_FILE = 'ggml-model-Q5_K_M.gguf'
LLAMA_REV = 'ec3dac26499ca2d5958d4560b4d76386d361b169'
LUA = {
    '5.2': '7ea44b56a883857dc7ba28bd99406491034e254c',
    '5.3': '75ea9ccbea7c4886f30da147fb67b693b2624c26',
    '5.4': '6e22fedb74cf0c9b6656e9fce8b7331db847c605',
}


GIT_ENV_KEYS = (
    'GIT_DIR',
    'GIT_WORK_TREE',
    'GIT_INDEX_FILE',
    'GIT_OBJECT_DIRECTORY',
    'GIT_ALTERNATE_OBJECT_DIRECTORIES',
    'GIT_COMMON_DIR',
    'GIT_PREFIX',
)


def clean_git_env():
    return {k: v for k, v in os.environ.items() if k not in GIT_ENV_KEYS}


def run(*args, env=None):
    subprocess.run([str(a) for a in args], check=True, env=env)


def checkout(path, repo, rev):
    env = clean_git_env()
    if not (path / '.git').exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        run('git', 'init', '-q', path, env=env)
    result = subprocess.run(['git', '-C', str(path), 'rev-parse', 'HEAD'], capture_output=True, text=True, env=env)
    if result.stdout.strip() != rev:
        run('git', '-C', path, 'fetch', '-q', '--depth=1', f'https://github.com/{repo}.git', rev, env=env)
        run('git', '-C', path, 'checkout', '-q', '--detach', rev, env=env)
    return path


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def patch_llama_vocab(llama_dir):
    vocab_file = llama_dir / 'src/llama-vocab.cpp'
    if not vocab_file.is_file():
        return
    source = vocab_file.read_text(encoding='utf-8')
    marker = 'tokenizer_pre == "gpt2-small-japanese-char"'
    if marker in source:
        return
    needle = 'pre_type = LLAMA_VOCAB_PRE_TYPE_ZONOS3;\n                clean_spaces = false;\n            } else {'
    replacement = ('pre_type = LLAMA_VOCAB_PRE_TYPE_ZONOS3;\n                clean_spaces = false;\n'
                   '            } else if (tokenizer_pre == "gpt2-small-japanese-char") {\n'
                   '                pre_type = LLAMA_VOCAB_PRE_TYPE_GPT2;\n            } else {')
    if needle not in source:
        raise ValueError('The pinned llama.cpp checkout does not have the expected tokenizer patch point')
    vocab_file.write_text(source.replace(needle, replacement, 1), encoding='utf-8')
    print('Patched isolated llama.cpp cache for the Zenz tokenizer', flush=True)


def download_file(url, dest, expected_sha):
    if dest.is_file() and sha256(dest) == expected_sha:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.zenz-download-') as temp:
        staged = Path(temp) / dest.name
        print(f'Downloading and verifying {dest.name}…', flush=True)
        request = urllib.request.Request(url, headers={'User-Agent': 'Rime-Zenz-Installer/1'})
        with urllib.request.urlopen(request, timeout=60) as response, staged.open('wb') as output:
            shutil.copyfileobj(response, output, 1024 * 1024)
        if sha256(staged) != expected_sha:
            raise ValueError('Downloaded Zenz model SHA-256 mismatch; existing model left untouched')
        staged.replace(dest)


def linux_lua():
    rime = ctypes.util.find_library('rime')
    providers = []
    if rime:
        ctypes.CDLL(rime, mode=ctypes.RTLD_GLOBAL)
        mapped = (line.split(maxsplit=5)[-1] for line in Path('/proc/self/maps').read_text().splitlines())
        libraries = [Path(path) for path in mapped if path.startswith('/') and Path(path).name.startswith('librime.so')]
        providers.extend(path for lib in libraries for path in lib.parent.glob('rime-plugins/librime-lua.so*'))
        providers.extend(libraries)

    # NixOS keeps frontend libraries in the store, outside ldconfig's search path.
    # Read the running frontend's maps to find the exact Lua host used by Rime.
    for maps_path in Path('/proc').glob('[0-9]*/maps'):
        try:
            if maps_path.with_name('comm').read_text().strip() not in ('fcitx5', 'ibus-daemon'):
                continue
            for line in maps_path.read_text().splitlines():
                fields = line.split(maxsplit=5)
                if len(fields) == 6 and fields[5].startswith('/'):
                    provider = Path(fields[5].removesuffix(' (deleted)'))
                    if provider.is_file() and provider.name.startswith('liblua.so'):
                        providers.append(provider)
        except OSError:
            continue

    for provider in dict.fromkeys(providers):
        try:
            library = ctypes.CDLL(str(provider), mode=ctypes.RTLD_GLOBAL)
            if hasattr(library, 'lua_newuserdatauv'):
                return '5.4', str(provider.resolve())
            if hasattr(library, 'lua_rotate'):
                return '5.3', str(provider.resolve())
            if hasattr(library, 'lua_rawlen'):
                return '5.2', str(provider.resolve())
        except (OSError, AttributeError):
            continue
    raise ValueError('Cannot detect the frontend librime Lua ABI or Lua host library')


def resolve_runtime(args):
    system = platform.system()
    if system == 'Darwin':
        if args.frontend not in (None, 'fcitx5'):
            raise ValueError('The Zenz model installer currently supports Fcitx5 on macOS')
        hosts = (args.lua_host, Path.home() / 'Library/fcitx5/lib/fcitx5/librime.so',
                 Path('/Library/Input Methods/Fcitx5.app/Contents/lib/fcitx5/librime.so'))
        host = next((Path(item).expanduser() for item in hosts if item and Path(item).expanduser().is_file()), None)
        if host is None:
            raise ValueError('Cannot find Fcitx5 librime; pass --lua-host to its runtime library')
        version = args.lua_version or '5.4'
        if version not in LUA:
            raise ValueError(f'Unsupported Lua ABI: {version}')
        return system, 'fcitx5', host.resolve(), version
    if system == 'Linux':
        frontend = args.frontend or 'fcitx5'
        if frontend not in ('fcitx5', 'ibus'):
            raise ValueError('Linux frontends supported for Zenz: fcitx5 and ibus')
        detected, host = linux_lua()
        version = args.lua_version or detected
        if version != detected:
            raise ValueError(f'--lua-version {version} does not match the frontend runtime Lua {detected}')
        if args.lua_host:
            host = str(args.lua_host.expanduser().resolve())
            if not Path(host).is_file():
                raise ValueError(f'Lua host does not exist: {host}')
        return system, frontend, Path(host), version
    raise ValueError('Zenz model installation currently supports macOS and Linux; use --skip-model to install Japanese dictionaries only')


def install(args):
    for tool in ('cmake', 'git'):
        if not shutil.which(tool):
            raise ValueError(f'Install {tool} and add it to PATH')
    system, frontend, host, version = resolve_runtime(args)
    if not (args.rime_dir / 'jaroomaji.schema.yaml').is_file():
        raise ValueError(f'No jaroomaji schema in {args.rime_dir}; stage it before installing the model')

    cache, source = args.cache_dir.expanduser().resolve(), args.cache_dir.expanduser().resolve() / 'src'
    llama = checkout(source / 'llama.cpp', 'ggml-org/llama.cpp', LLAMA_REV)
    lua = checkout(source / f'lua-{version}', 'lua/lua', LUA[version])
    patch_llama_vocab(llama)

    model = ZENZ_MODELS[args.model]
    model_url = f"https://huggingface.co/{model['repo']}/resolve/{model['rev']}/{MODEL_FILE}"
    gguf = cache / 'zenz' / f"zenz-v3.2-{args.model}-Q5_K_M.gguf"
    download_file(model_url, gguf, model['sha256'])

    build = cache / f'build-{system.lower()}-{platform.machine().lower()}-lua{version}'
    cmake = ['cmake', '-S', ROOT / 'experiments/japanese-gpt2', '-B', build]
    if shutil.which('ninja'):
        cmake += ['-G', 'Ninja']
    cmake += ['-DCMAKE_BUILD_TYPE=Release', f'-DLLAMA_SOURCE={llama}', f'-DLUA_HEADERS={lua}',
              '-DCMAKE_POLICY_VERSION_MINIMUM=3.5', '-DGGML_METAL=OFF']
    print(f'Building Zenz for {system}/{platform.machine()}, Lua {version} ({frontend})', flush=True)
    run(*cmake)
    run('cmake', '--build', build, '--target', 'sbzr_japanese_native', '--parallel', str(min(8, os.cpu_count() or 1)))

    runtime = args.rime_dir / 'sbzr-japanese-local'
    runtime.mkdir(parents=True, exist_ok=True)
    module = build / 'sbzr_japanese_native.so'
    suffix = '.dylib' if system == 'Darwin' else '.so'
    module_name = f'sbzr_japanese_native-{sha256(module)[:16]}{suffix}'
    if not (runtime / module_name).is_file():
        with tempfile.TemporaryDirectory(dir=runtime, prefix='.zenz-module-') as temp:
            staged = Path(temp) / module_name
            shutil.copy2(module, staged)
            staged.replace(runtime / module_name)
    if not (runtime / 'model.gguf').is_file() or sha256(runtime / 'model.gguf') != model['sha256']:
        with tempfile.TemporaryDirectory(dir=runtime, prefix='.zenz-model-') as temp:
            staged = Path(temp) / 'model.gguf'
            shutil.copy2(gguf, staged)
            if sha256(staged) != model['sha256']:
                raise ValueError('Staged Zenz model checksum mismatch')
            staged.replace(runtime / 'model.gguf')
    with tempfile.TemporaryDirectory(dir=runtime, prefix='.zenz-runtime-') as temp:
        staged = Path(temp) / 'runtime.txt'
        staged.write_text(f'{module_name}\n{host}\n', encoding='utf-8')
        staged.replace(runtime / 'runtime.txt')
    print(f'Installed {model["desc"]} into {runtime}', flush=True)
    if args.no_reload:
        return
    if system == 'Darwin':
        subprocess.run(['killall', 'Fcitx5'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        command = Path('/Library/Input Methods/Fcitx5.app/Contents/MacOS/Fcitx5')
        if not command.is_file():
            raise ValueError('Model installed; Fcitx5 executable not found. Redeploy Rime manually.')
        subprocess.Popen([str(command)], cwd=Path.home(), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        print('Restarted Fcitx5. Switch to jaroomaji and toggle Zenz on.')
    else:
        print(f'Model installed for {frontend}. Redeploy Rime from its input-method menu to activate it.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rime-dir', type=Path, default=Path.home() / 'Library/Rime')
    parser.add_argument('--cache-dir', type=Path, default=Path.home() / '.local/share/japanese-gpt2')
    parser.add_argument('--model', choices=sorted(ZENZ_MODELS), default='small', help='Zenz v3.2 model variant (default: small)')
    parser.add_argument('--frontend', choices=('fcitx5', 'ibus'))
    parser.add_argument('--lua-version', choices=sorted(LUA))
    parser.add_argument('--lua-host', type=Path, help='Path to the target frontend Lua host library')
    parser.add_argument('--no-reload', action='store_true', help='Install without restarting or redeploying the frontend')
    args = parser.parse_args()
    args.rime_dir = args.rime_dir.expanduser().resolve()
    try:
        install(args)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Zenz install failed: {error}\n')


if __name__ == '__main__':
    main()
