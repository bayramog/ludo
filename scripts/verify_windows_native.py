"""Verify the installed Windows payload, not an editable source checkout.

Run after installing the engine wheel into a clean Windows CPython 3.11 venv.
No global 7z, zstd or OpenSSL binary is used.
"""

import hashlib
import importlib.metadata
import json
import platform
import sys
from pathlib import Path

from native_pe import inspect_pe


def main():
    if sys.platform != 'win32' or platform.machine().lower() not in ('amd64', 'x86_64'):
        raise SystemExit('Native smoke requires Windows x64')
    if sys.implementation.name != 'cpython' or sys.version_info[:2] != (3, 11):
        raise SystemExit(
            'The committed native wheel inventory requires Windows x64 CPython 3.11; '
            f'running {sys.implementation.name} {sys.version.split()[0]}. '
            'Use a separate Python 3.11 venv and install '
            'scripts/windows-native-requirements.txt with --require-hashes. '
            'Python 3.13 runtime tests must not use the CPython 3.11 hash inventory.')
    from romm_sync_engine import title_ids, switch_nsz
    import cryptography
    import py7zr
    import zstandard
    from cryptography.hazmat.bindings.openssl.binding import Binding
    bundle = Path(title_ids.__file__).resolve().parent / 'bin/windows-x86_64'
    manifest = json.loads((bundle / 'manifest.json').read_text(encoding='utf-8'))
    dll = bundle / 'sigil.dll'
    assert hashlib.sha256(dll.read_bytes()).hexdigest() == manifest['sha256']
    assert inspect_pe(dll)['transitive_dlls'] == manifest['transitive_dlls']
    assert title_ids._Sigil.get().available, 'Bundled Sigil failed to load'
    assert switch_nsz.available(), 'Bundled NSZ dependencies failed to load'
    inventory = json.loads((Path(__file__).resolve().parents[1] /
                            'docs/windows/native-wheels.json').read_text(encoding='utf-8'))
    for wheel in inventory:
        distribution = importlib.metadata.distribution(wheel['name'])
        assert distribution.version == wheel['version']
        for native in wheel['native_files']:
            path = distribution.locate_file(native['file'])
            assert hashlib.sha256(path.read_bytes()).hexdigest() == native['sha256'], path
            assert inspect_pe(path)['transitive_dlls'] == native['transitive_dlls'], path
    binding = Binding()
    print(json.dumps({
        'os': platform.platform(), 'python': sys.version,
        'sigil': manifest,
        'zstandard': zstandard.__version__, 'zstd': zstandard.ZSTD_VERSION,
        'cryptography': cryptography.__version__,
        'openssl': binding.ffi.string(binding.lib.OpenSSL_version(0)).decode(),
        'py7zr': py7zr.__version__,
        'native_wheels': inventory,
    }, indent=2))


if __name__ == '__main__':
    main()
