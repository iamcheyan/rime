#!/usr/bin/env python3
"""Install Nova v1 into an existing SBZR Rime user directory."""
import argparse
import ctypes
import ctypes.util
import hashlib
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
MODEL_URL = 'https://github.com/nova-ime/nova-model/releases/download/v1/gpt2.gguf'
MODEL_SHA = 'b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3'
NOVA = ('nova-ime/nova-macos', '821e6858eb069732f00b9feeb13645af56d3f300')
GGML = ('ggml-org/ggml', 'ac6f7b44f60fde0091f0b3d99afde48f8c99b13a')
LUA = {'5.2': '7ea44b56a883857dc7ba28bd99406491034e254c',
       '5.3': '75ea9ccbea7c4886f30da147fb67b693b2624c26',
       '5.4': '6e22fedb74cf0c9b6656e9fce8b7331db847c605'}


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


def run(*cmd, capture=False, env=None):
    return subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE if capture else None, env=env).stdout


def checkout(path, repo, rev):
    env = clean_git_env()
    if not (path / '.git').is_dir():
        path.mkdir(parents=True, exist_ok=True)
        run('git', 'init', '-q', path, env=env)
    head = subprocess.run(['git', '-C', path, 'rev-parse', '--verify', 'HEAD'], capture_output=True, text=True, env=env)
    if head.stdout.strip() != rev:
        run('git', '-C', path, 'fetch', '-q', '--depth=1', f'https://github.com/{repo}.git', rev, env=env)
        run('git', '-C', path, 'checkout', '-q', '--detach', rev, env=env)
    if run('git', '-C', path, 'status', '--porcelain', capture=True, env=env).strip():
        raise ValueError(f'Dependency checkout has local changes: {path}')
    return path


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def download_model(dest):
    if dest.is_file() and digest(dest) == MODEL_SHA:
        return
    print('Downloading Nova v1 GPT-2 (116 MB)…', flush=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as staging:
        tmp = Path(staging) / dest.name
        with urllib.request.urlopen(MODEL_URL, timeout=60) as response, tmp.open('wb') as f:
            shutil.copyfileobj(response, f, 1024 * 1024)
        if digest(tmp) != MODEL_SHA:
            raise ValueError('Nova model SHA-256 mismatch; existing model left untouched')
        tmp.replace(dest)


def weasel_registry(name):
    import winreg
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (0, winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
            try:
                with winreg.OpenKey(hive, r'Software\Rime\Weasel', 0, winreg.KEY_READ | view) as key:
                    return Path(os.path.expandvars(winreg.QueryValueEx(key, name)[0]))
            except OSError:
                pass
    return None


def frontend_paths(system, args):
    home = Path.home()
    if system == 'Windows':
        frontend = 'weasel'
        data = weasel_registry('RimeUserDir') or Path(os.environ['APPDATA']) / 'Rime'
        install = args.frontend_dir or weasel_registry('WeaselRoot')
        if not install:
            raise ValueError('Cannot locate Weasel. Pass --frontend-dir <directory containing rime.dll>')
        return frontend, data, install / 'rime.dll', [install / 'WeaselDeployer.exe', '/deploy']
    if system == 'Darwin':
        frontend = args.frontend
        squirrel = next((p for p in (home / 'Library/Input Methods/Squirrel.app', Path('/Library/Input Methods/Squirrel.app')) if p.is_dir()), None)
        if frontend is None:
            frontend = 'fcitx5' if (home / 'Library/fcitx5/lib/fcitx5/librime.so').is_file() or not squirrel else 'squirrel'
        if frontend == 'squirrel':
            app = args.frontend_dir or squirrel
            if not app:
                raise ValueError('Cannot locate Squirrel.app; pass --frontend-dir')
            return frontend, home / 'Library/Rime', app / 'Contents/MacOS/Squirrel', [app / 'Contents/MacOS/Squirrel', '--reload']
        app = args.frontend_dir or Path('/Library/Input Methods/Fcitx5.app')
        return frontend, home / '.local/share/fcitx5/rime', home / 'Library/fcitx5/lib/fcitx5/librime.so', [app / 'Contents/MacOS/Fcitx5']
    data = Path(os.getenv('XDG_DATA_HOME') or home / '.local/share') / ('ibus/rime' if args.frontend == 'ibus' else 'fcitx5/rime')
    return args.frontend or 'fcitx5', data, None, None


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
            lib = ctypes.CDLL(str(provider), mode=ctypes.RTLD_GLOBAL)
            if hasattr(lib, 'lua_newuserdatauv'):
                return '5.4', str(provider.resolve())
            if hasattr(lib, 'lua_rotate'):
                return '5.3', str(provider.resolve())
            if hasattr(lib, 'lua_rawlen'):
                return '5.2', str(provider.resolve())
        except (OSError, AttributeError):
            continue
    raise ValueError('Cannot detect the frontend librime Lua ABI or Lua host library')


def windows_machine(dll):
    with dll.open('rb') as f:
        if f.read(2) != b'MZ':
            raise ValueError(f'Not a Windows DLL: {dll}')
        f.seek(0x3c)
        f.seek(struct.unpack('<I', f.read(4))[0])
        if f.read(4) != b'PE\0\0':
            raise ValueError(f'Invalid PE header: {dll}')
        machine, = struct.unpack('<H', f.read(2))
    if machine not in (0x14c, 0x8664, 0xaa64):
        raise ValueError(f'Unsupported Weasel architecture: {machine:#x}')
    return {0x14c: ('Win32', 'X86'), 0x8664: ('x64', 'X64'), 0xaa64: ('ARM64', 'ARM64')}[machine]


def install(args):
    system = platform.system()
    if system not in ('Darwin', 'Linux', 'Windows'):
        raise ValueError(f'Unsupported OS: {system}')
    choices = {'Darwin': ('fcitx5', 'squirrel'), 'Linux': ('fcitx5', 'ibus'), 'Windows': ('weasel',)}
    if args.frontend and args.frontend not in choices[system]:
        raise ValueError(f'{system} frontends: {", ".join(choices[system])}')
    for tool in ('git', 'cmake'):
        if not shutil.which(tool):
            raise ValueError(f'Install {tool} and add it to PATH')
    frontend, default_data, binary, deploy = frontend_paths(system, args)
    data = (args.rime_dir or default_data).expanduser().resolve()
    if not all((data / p).is_file() for p in ('sbzr.schema.yaml', 'lua/sbzr_nova_rank.lua')):
        raise ValueError(f'Install this Rime branch in the frontend user directory first: {data} (override: --rime-dir)')
    host = str(args.lua_host.expanduser().resolve()) if args.lua_host else ''
    source = Path(host) if host else binary
    if source:
        if not source.is_file():
            raise ValueError(f'Cannot locate Lua ABI provider: {source}')
        version = args.lua_version or next((v for v in LUA if f'Lua {v}\0'.encode() in source.read_bytes()), None)
        if not version:
            raise ValueError(f'Cannot detect Lua version in {source}; pass --lua-version')
        if system == 'Darwin' and frontend == 'fcitx5' and not host:
            host = str(binary)
    else:
        detected, host = linux_lua()
        version = args.lua_version or detected
    if system == 'Windows' and version != '5.4':
        raise ValueError('This Windows build requires Weasel with Lua 5.4')

    cache = (args.cache_dir or (Path(os.getenv('LOCALAPPDATA', Path.home())) if system == 'Windows' else Path(os.getenv('XDG_CACHE_HOME') or Path.home() / '.cache')) / 'sbzr-nova').expanduser().resolve()
    src = cache / 'src'
    nova = checkout(src / 'nova', *NOVA)
    ggml = checkout(src / 'ggml', *GGML)
    lua = checkout(src / f'lua-{version}', 'lua/lua', LUA[version])
    native = ROOT / 'experiments/nova-lm'
    tag = platform.machine()
    flags = []
    if system == 'Windows':
        tag, machine = windows_machine(binary)
        flags += ['-A', tag, f'-DNOVA_WINDOWS_MACHINE={machine}', '-DGGML_NATIVE=OFF']
        if tag == 'Win32':
            flags += ['-DGGML_AVX=OFF', '-DGGML_AVX2=OFF', '-DGGML_FMA=OFF', '-DGGML_F16C=OFF']
        if tag == 'ARM64':
            flags += ['-T', 'ClangCL']
    elif system == 'Darwin':
        flags += [f'-DCMAKE_OSX_ARCHITECTURES={tag}']
    elif shutil.which('ninja'):
        flags += ['-G', 'Ninja']
    build = cache / f'build-{system}-{tag}-lua{version}'
    print(f'Building Nova for {system}/{tag}, Lua {version} ({frontend})', flush=True)
    run('cmake', '-S', native, '-B', build, '-DCMAKE_BUILD_TYPE=Release', f'-DGGML_SOURCE={ggml}',
        f'-DNOVA_SOURCE={nova}', f'-DLUA_HEADERS={lua}', *flags)
    run('cmake', '--build', build, '--config', 'Release', '--parallel', str(min(8, os.cpu_count() or 1)))

    runtime = data / 'sbzr-nova-local'
    runtime.mkdir(exist_ok=True)
    download_model(runtime / 'gpt2.gguf')
    with tempfile.TemporaryDirectory(dir=runtime) as staging:
        stage = Path(staging)
        run('cmake', '--install', build, '--config', 'Release', '--prefix', stage)
        module = stage / 'lib' / ('sbzr_nova_native.dll' if system == 'Windows' else 'sbzr_nova_native.so')
        name = f'{module.stem}-{digest(module)[:16]}{module.suffix}'
        if not (runtime / name).is_file():
            module.replace(runtime / name)
        manifest = stage / 'runtime.txt'
        manifest.write_text(f'{name}\n{host}\n', encoding='utf-8')
        manifest.replace(runtime / manifest.name)
    print(f'Installed Nova v1: {runtime}', flush=True)
    if args.no_reload:
        return
    if system == 'Darwin' and frontend == 'fcitx5':
        if not deploy[0].is_file():
            raise ValueError('Fcitx5 executable not found; use --frontend-dir or redeploy from the input menu')
        subprocess.run(['killall', 'Fcitx5'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with (runtime / 'fcitx5.log').open('ab') as log:
            subprocess.Popen(deploy, cwd=Path.home(), stdin=subprocess.DEVNULL, stdout=log,
                             stderr=log, start_new_session=True)
        print('Restarted Fcitx5; wait for Rime to finish deploying.')
    elif deploy:
        run(*deploy)
        print(f'Requested redeploy: {frontend}')
    else:
        if frontend == 'fcitx5' and data == default_data.resolve() and not args.shared_data_dir and shutil.which('gdbus'):
            result = subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.fcitx.Fcitx5',
                                     '--object-path', '/controller', '--method', 'org.fcitx.Fcitx.Controller1.SetConfig',
                                     'fcitx://config/addon/rime/deploy', '<@a{sv} {}>'], capture_output=True)
            if result.returncode == 0:
                print('Requested redeploy: Fcitx5')
                return
        deployer = shutil.which('rime_deployer')
        if not deployer:
            raise ValueError('Model installed. Install rime_deployer or redeploy from the Rime menu')
        shared = args.shared_data_dir or next((p for p in (Path('/run/current-system/sw/share/rime-data'),
                                                          Path('/usr/share/rime-data')) if p.is_dir()), None)
        if shared:
            run(deployer, '--build', data, shared.expanduser().resolve(), data / 'build')
        else:
            run(deployer, '--build', data)
        if frontend == 'ibus' and shutil.which('ibus') and os.getenv('DBUS_SESSION_BUS_ADDRESS'):
            run('ibus', 'restart')
        else:
            print('Rime built. If already running, use the Rime menu’s Deploy action to recreate the input session.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frontend', choices=('fcitx5', 'squirrel', 'weasel', 'ibus'))
    parser.add_argument('--frontend-dir', type=Path, help='Where the frontend app or Weasel executables are installed')
    parser.add_argument('--rime-dir', type=Path, help='Override the frontend user directory')
    parser.add_argument('--shared-data-dir', type=Path, help='Override Linux librime shared data')
    parser.add_argument('--cache-dir', type=Path, help='Directory for dependencies and build cache')
    parser.add_argument('--lua-version', choices=LUA, help='Override Lua ABI detection')
    parser.add_argument('--lua-host', type=Path, help='Override the library providing the frontend Lua symbols')
    parser.add_argument('--no-reload', action='store_true', help='Install model and library without redeploying')
    try:
        install(parser.parse_args())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Nova install failed: {error}\n')


if __name__ == '__main__':
    main()
