#!/usr/bin/env python3
"""Build reproducible WebExtension ZIPs without copying local Rime data."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'sbzr.chrome.extension'
ASSETS = '''background.js content.js popup.html popup.js popup.css style.css
notepad/index.html notepad/logo.png notepad/script.js notepad/styles.css
shared/dicts.js shared/sbzr-core.js shared/highlighter.js shared/vim-mode.js
fonts/SarasaMonoSC-Regular.ttf dicts/base.dict.yaml dicts/sbzr.single.dict.yaml
 dicts/sbzr.core-rank.dict.yaml dicts/sbzr.gap-highfreq.dict.yaml
 dicts/sbzr.common-frequency.dict.yaml dicts/sbzr.len1.dict.yaml
 dicts/sbzr.len1.full.dict.yaml dicts/sbzr.len2.dict.yaml
 dicts/sbzr.shortcut.dict.yaml dicts/zdy.dict.yaml'''.split()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'dist' / 'webime')
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    checksums = []
    for target in ('chrome-edge', 'firefox-unsigned', 'safari-converter'):
        manifest = json.loads((SOURCE / 'manifest.json').read_text())
        if target != 'chrome-edge':
            manifest['background'] = {'scripts': ['background.js']}
            manifest['permissions'].remove('nativeMessaging')
            if target == 'safari-converter':
                manifest['permissions'].remove('unlimitedStorage')
            else:
                manifest['browser_specific_settings'] = {'gecko': {
                    'id': 'triweave-webime@iamcheyan.com',
                    'strict_min_version': '140.0',
                    'data_collection_permissions': {'required': ['none']},
                }}
        assets = set(ASSETS)
        for script in manifest['content_scripts']:
            assets.update(script['js'])
            assets.update(script['css'])
        # Package only web-facing assets actually used by the content script.
        manifest['web_accessible_resources'][0]['resources'] = sorted(
            name for name in assets if name.startswith(('dicts/', 'fonts/'))
            or name in ('style.css', 'notepad/index.html'))
        package = output / f"triweave-webime-{manifest['version']}-{target}.zip"
        with ZipFile(package, 'w') as archive:
            for name in sorted(assets | {'manifest.json'}):
                data = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode() if name == 'manifest.json' else (SOURCE / name).read_bytes()
                if data.startswith(b'version https://git-lfs.github.com/spec/v1\n'):
                    raise RuntimeError(f'{name}: fetch the Git LFS asset before building')
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
        with ZipFile(package) as archive:
            if archive.testzip() is not None:
                raise RuntimeError(f'Invalid ZIP: {package}')
        checksums.append(f'{hashlib.sha256(package.read_bytes()).hexdigest()}  {package.name}\n')
    (output / 'SHA256SUMS').write_text(''.join(checksums))


if __name__ == '__main__':
    main()
