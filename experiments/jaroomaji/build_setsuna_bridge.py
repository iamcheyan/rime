#!/usr/bin/env python3
"""Build a relocatable Linux experimental bridge in a new external directory.

No deployment, model download or changes to the supplied Setsuna checkout.
Lua must match the exact ABI used by librime-lua.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tomllib

REVISION = 'dc60ffb1b7ed2b2434b1a831b7e37b850eac0289'
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(*command, **kwargs):
    subprocess.run(list(map(str, command)), check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('setsuna', 'lua_include', 'lua_library', 'destination'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--native-cpu', action='store_true',
                        help='optimize for the build host only; not a portable binary')
    a = parser.parse_args()
    cargo_env = os.environ.copy()
    if a.native_cpu:
        if cargo_env.get('RUSTFLAGS') or cargo_env.get('CARGO_ENCODED_RUSTFLAGS'):
            parser.error('--native-cpu cannot be combined with external Rust flags')
        cargo_env.pop('CARGO_ENCODED_RUSTFLAGS', None)
        cargo_env['RUSTFLAGS'] = '-C target-cpu=native'
    if os.name != 'posix' or not __import__('sys').platform.startswith('linux'):
        parser.error('this experimental builder is Linux-only; Windows is not yet validated')
    dest = a.destination.resolve()
    if dest.exists() or dest.is_relative_to(ROOT) or dest.is_relative_to(a.setsuna.resolve()):
        parser.error('destination must be new and outside both source trees')
    for header in ('lua.h', 'lauxlib.h'):
        if not (a.lua_include / header).is_file():
            parser.error(f'missing Lua header: {header}')
    if not a.lua_library.is_file():
        parser.error('Lua shared library missing')
    revision = subprocess.check_output(['git', '-C', a.setsuna, 'rev-parse', REVISION + '^{commit}'], text=True).strip()
    if revision != REVISION:
        parser.error('expected the pinned Setsuna revision')
    dest.mkdir(parents=True)
    source = dest / 'source'
    source.mkdir()
    archive = dest / 'source.tar'
    run('git', '-C', a.setsuna.resolve(), 'archive', '--format=tar', '-o', archive, REVISION)
    with tarfile.open(archive) as stream:
        stream.extractall(source, filter='data')
    archive.unlink()
    crate = source / 'crates/rime-probe'
    (crate / 'src').mkdir(parents=True)
    shutil.copyfile(HERE / 'setsuna_bridge.rs', crate / 'src/lib.rs')
    (crate / 'Cargo.toml').write_text('''[package]
name = "rime-probe"
version = "0.1.0"
edition = "2021"
[lib]
crate-type = ["cdylib"]
[dependencies]
setsuna-engine = {path="../engine"}
setsuna-artifact = {path="../artifact"}
''')
    # The added crate needs a new lock entry; original dependency versions are
    # copied from the pinned lock, and offline resolution may not fetch updates.
    original_lock = tomllib.loads((source / 'Cargo.lock').read_text())
    run('cargo', 'test', '--offline', '--release', '--manifest-path', source / 'Cargo.toml', '-p', 'rime-probe', env=cargo_env)
    actual_lock = tomllib.loads((source / 'Cargo.lock').read_text())
    expected = {(p['name'], p['version'], p.get('source'), p.get('checksum')) for p in original_lock['package']}
    actual = {(p['name'], p['version'], p.get('source'), p.get('checksum')) for p in actual_lock['package']}
    if expected - actual or actual - expected != {('rime-probe', '0.1.0', None, None)}:
        raise RuntimeError('original locked dependencies changed')
    run('cargo', 'build', '--offline', '--locked', '--release', '--manifest-path',
        source / 'Cargo.toml', '-p', 'rime-probe', env=cargo_env)
    lib = dest / 'lib'
    lib.mkdir()
    shutil.copyfile(source / 'target/release/librime_probe.so', lib / 'librime_probe.so')
    run('cc', '-Wall', '-Wextra', '-O2', '-fPIC', '-shared', '-I' + str(a.lua_include.resolve()),
        HERE / 'setsuna_lua.c', a.lua_library.resolve(), '-L' + str(lib), '-lrime_probe',
        '-Wl,-rpath,$ORIGIN', '-o', lib / 'jaroomaji_setsuna.so')
    lua_files = ('setsuna_filter.lua', 'verb_anchor.lua')
    for name in lua_files:
        shutil.copyfile(HERE / name, dest / name)
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        shutil.copyfile(source / name, dest / name)
    paths = [lib / 'jaroomaji_setsuna.so', lib / 'librime_probe.so', *(dest / name for name in lua_files)]
    receipt = dict(upstream=REVISION, lua_library=str(a.lua_library.resolve()),
                   native_cpu=a.native_cpu,
                   rust_flags={key: cargo_env[key] for key in ('RUSTFLAGS', 'CARGO_ENCODED_RUSTFLAGS')
                               if key in cargo_env},
                   rustc=subprocess.check_output(['rustc', '-vV'], text=True).strip(),
                   lock_sha256=sha(source / 'Cargo.lock'),
                   sources={name: sha(HERE / name) for name in ('setsuna_bridge.rs', 'setsuna_lua.c', *lua_files)},
                   files={str(path.relative_to(dest)): sha(path) for path in paths})
    (dest / 'build-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
