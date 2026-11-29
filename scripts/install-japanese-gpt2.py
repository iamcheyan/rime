#!/usr/bin/env python3
"""Build and install the Zenzai (zenz) Japanese neural language-model scorer for macOS Rime."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
ZENZ_MODELS = {
    'small': {
        'repo': 'Miwa-Keita/zenz-v3.2-small-gguf',
        'file': 'ggml-model-Q5_K_M.gguf',
        'desc': 'Zenz v3.2 Small (~70MB, Q5_K_M, higher accuracy)',
    },
    'xsmall': {
        'repo': 'Miwa-Keita/zenz-v3.2-xsmall-gguf',
        'file': 'ggml-model-Q5_K_M.gguf',
        'desc': 'Zenz v3.2 XSmall (~20MB, Q5_K_M, ultra-fast)',
    },
}

LLAMA_REV = 'ec3dac26499ca2d5958d4560b4d76386d361b169'
LUA_REV = '6e22fedb74cf0c9b6656e9fce8b7331db847c605'


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


def checkout(path, url, rev):
    if not (path / '.git').exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        run('git', 'init', '-q', path)
    result = subprocess.run(['git', '-C', str(path), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    if result.stdout.strip() != rev:
        run('git', '-C', path, 'fetch', '-q', '--depth=1', url, rev)
        run('git', '-C', path, 'checkout', '-q', '--detach', rev)
    return path


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def patch_llama_vocab(llama_dir):
    vocab_file = llama_dir / 'src/llama-vocab.cpp'
    if not vocab_file.is_file():
        return
    text = vocab_file.read_text(encoding='utf-8')
    target = 'tokenizer_pre == "gpt2-small-japanese-char"'
    if target in text:
        return
    # Add gpt2-small-japanese-char pre-tokenizer mapping
    needle = 'pre_type = LLAMA_VOCAB_PRE_TYPE_ZONOS3;\n                clean_spaces = false;\n            } else {'
    replacement = 'pre_type = LLAMA_VOCAB_PRE_TYPE_ZONOS3;\n                clean_spaces = false;\n            } else if (tokenizer_pre == "gpt2-small-japanese-char") {\n                pre_type = LLAMA_VOCAB_PRE_TYPE_GPT2;\n            } else {'
    if needle in text:
        text = text.replace(needle, replacement)
        vocab_file.write_text(text, encoding='utf-8')
        print('Patched llama.cpp with gpt2-small-japanese-char support')


def download_file(url, dest_path):
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.is_file() and dest_path.stat().st_size > 1024 * 1024:
        return
    tmp_path = dest_path.with_suffix('.tmp')
    print(f'Downloading {url} ...')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req) as resp, tmp_path.open('wb') as out:
        total = int(resp.headers.get('Content-Length', 0))
        downloaded = 0
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            downloaded += len(chunk)
            if total > 0:
                percent = downloaded * 100 // total
                print(f'\rProgress: {percent}% ({downloaded // (1024*1024)}MB / {total // (1024*1024)}MB)', end='', flush=True)
    print()
    tmp_path.replace(dest_path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rime-dir', type=Path, default=Path.home() / 'Library/Rime')
    p.add_argument('--cache-dir', type=Path, default=Path.home() / '.local/share/japanese-gpt2')
    p.add_argument('--model', choices=['small', 'xsmall'], default='small',
                   help='Model variant: small (recommended, ~70MB) or xsmall (~20MB)')
    p.add_argument('--no-reload', action='store_true')
    args = p.parse_args()

    if platform.system() != 'Darwin':
        p.error('This installer currently supports macOS only.')
    if not shutil.which('cmake') or not shutil.which('git'):
        p.error('Install CMake and Git first.')

    rime = args.rime_dir.expanduser().resolve()
    if not (rime / 'jaroomaji.schema.yaml').is_file():
        p.error(f'No jaroomaji schema in {rime}; deploy this repository there first.')

    host = Path.home() / 'Library/fcitx5/lib/fcitx5/librime.so'
    if not host.is_file():
        p.error('Fcitx5 macOS librime was not found; this installer currently targets Fcitx5.')

    cache = args.cache_dir.expanduser().resolve()
    src = cache / 'src'
    llama = checkout(src / 'llama.cpp', 'https://github.com/ggml-org/llama.cpp', LLAMA_REV)
    lua = checkout(src / 'lua-5.4', 'https://github.com/lua/lua', LUA_REV)

    patch_llama_vocab(llama)

    m_info = ZENZ_MODELS[args.model]
    model_url = f"https://huggingface.co/{m_info['repo']}/resolve/main/{m_info['file']}"
    gguf_path = cache / 'zenz' / f"zenz-v3.2-{args.model}-Q5_K_M.gguf"
    download_file(model_url, gguf_path)

    build = cache / 'build'
    run('cmake', '-S', ROOT / 'experiments/japanese-gpt2', '-B', build, '-G', 'Ninja',
        '-DCMAKE_BUILD_TYPE=Release', f'-DLLAMA_SOURCE={llama}',
        f'-DLUA_HEADERS={lua}', '-DCMAKE_POLICY_VERSION_MINIMUM=3.5', '-DGGML_METAL=OFF')
    run('cmake', '--build', build, '--target', 'sbzr_japanese_native', '--parallel', min(8, os.cpu_count() or 1))

    runtime = rime / 'sbzr-japanese-local'
    runtime.mkdir(exist_ok=True)
    module = build / 'sbzr_japanese_native.so'
    module_name = f'sbzr_japanese_native-{sha256(module)[:16]}.dylib'
    staged = runtime / (module_name + '.tmp')
    shutil.copy2(module, staged)
    staged.replace(runtime / module_name)

    shutil.copy2(gguf_path, runtime / 'model.gguf.tmp')
    (runtime / 'model.gguf.tmp').replace(runtime / 'model.gguf')

    manifest = runtime / 'runtime.txt.tmp'
    manifest.write_text(f'{module_name}\n{host}\n', encoding='utf-8')
    manifest.replace(runtime / 'runtime.txt')
    print(f'Installed {m_info["desc"]} into {runtime}')

    if not args.no_reload:
        subprocess.run(['killall', 'Fcitx5'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.Popen(['/Library/Input Methods/Fcitx5.app/Contents/MacOS/Fcitx5'],
                         cwd=Path.home(), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        print('Restarted Fcitx5. Switch to jaroomaji and toggle GPT‑2/Zenz on.')


if __name__ == '__main__':
    main()
