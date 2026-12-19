#!/usr/bin/env python3
"""Build an installable ZIP from reviewed plugin sources and companion binaries."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = '0.1.1'


def package(binary_dir, output, architectures):
    output.parent.mkdir(parents=True, exist_ok=True)
    files = {}
    for path in (ROOT / 'plugin').glob('*'):
        if path.is_file() and path.suffix in ('.py', '.txt'):
            files[path.name] = path.read_bytes()
    manifest = {'version': VERSION, 'sha256': {}}
    for arch in architectures:
        name = 'calibre-tailnet-darwin-' + arch
        data = (binary_dir / name).read_bytes()
        manifest['sha256'][name] = hashlib.sha256(data).hexdigest()
        files['resources/' + name] = data
    files['resources/manifest.json'] = json.dumps(manifest, sort_keys=True, indent=2).encode()
    files['LICENSE'] = (ROOT / 'LICENSE').read_bytes()
    notices = binary_dir / 'THIRD_PARTY_NOTICES.txt'
    if notices.exists():
        files['THIRD_PARTY_NOTICES.txt'] = notices.read_bytes()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--binary-dir', type=Path, default=ROOT / 'build')
    parser.add_argument('--output', type=Path, default=ROOT / 'dist/Calibre-Tailnet-0.1.1.zip')
    parser.add_argument('--architectures', nargs='+', choices=('arm64', 'amd64'), default=['arm64', 'amd64'])
    args = parser.parse_args()
    print(package(args.binary_dir, args.output, args.architectures))
