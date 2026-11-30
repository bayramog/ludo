"""Build the Windows x64 native payload; run in an x64 MSVC developer prompt.

python scripts/build_windows_native.py
Output is generated package data, including hashes and redistribution notices.
Wheel inputs are installed separately with the committed hash-locked requirements.
"""

import hashlib
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from native_pe import inspect_pe

SIGIL = '4d944241a5b446aad628a64b9b1232ae05d63188'
REPO = 'https://github.com/rommapp/argosy-sigil'
ROOT = Path(__file__).resolve().parents[1]


def run(*args, **kwargs):
    try:
        return subprocess.check_output(args, text=True, **kwargs).strip()
    except subprocess.CalledProcessError as exc:
        print(exc.output, file=sys.stderr)
        raise


def main():
    cross = len(sys.argv) == 3 and sys.argv[1] == '--zig'
    if not cross and (platform.system() != 'Windows' or
                      platform.machine().lower() not in ('amd64', 'x86_64')):
        raise SystemExit('Build requires Windows x64 with the MSVC x64 toolchain')
    scratch = ROOT / 'sigil-build/windows'
    source = scratch / 'argosy-sigil'
    source.parent.mkdir(parents=True, exist_ok=True)
    if not source.exists():
        run('git', 'clone', REPO, str(source))
    run('git', 'fetch', 'origin', SIGIL, cwd=source)
    run('git', 'checkout', '--detach', SIGIL, cwd=source)
    run('git', 'submodule', 'update', '--init', '--recursive', cwd=source)
    build = scratch / ('build-zig' if cross else 'build-msvc')
    options = ['-A', 'x64', '-DCMAKE_POLICY_DEFAULT_CMP0091=NEW',
               '-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded']
    if cross:
        zig = Path(sys.argv[2]).resolve()
        for tool, args in (('cc', 'cc -target x86_64-windows-gnu'),
                           ('ar', 'ar'), ('ranlib', 'ranlib')):
            wrapper = scratch / f'zig-{tool}.sh'
            wrapper.write_text(f'#!/bin/sh\nexec "{zig}" {args} "$@"\n', encoding='utf-8')
            wrapper.chmod(0o755)
        options = ['-G', 'Unix Makefiles', '-DCMAKE_SYSTEM_NAME=Windows',
                   f'-DCMAKE_C_COMPILER={scratch / "zig-cc.sh"}',
                   f'-DCMAKE_AR={scratch / "zig-ar.sh"}',
                   f'-DCMAKE_RANLIB={scratch / "zig-ranlib.sh"}',
                   '-DCMAKE_BUILD_TYPE=Release']
    run('cmake', '-S', str(source), '-B', str(build), *options,
        '-DSIGIL_BUILD_SHARED=ON', '-DSIGIL_BUILD_CLI=OFF',
        f'-DSIGIL_BUILD_TESTS={"OFF" if cross else "ON"}')
    run('cmake', '--build', str(build), '--config', 'Release', '--parallel')
    if not cross:
        print(run('ctest', '--test-dir', str(build), '-C', 'Release',
                  '--output-on-failure', '--no-tests=error'))
    bundle = ROOT / 'engine/romm_sync_engine/bin/windows-x86_64'
    notices = bundle / 'licenses'
    notices.mkdir(parents=True, exist_ok=True)
    dll = bundle / 'sigil.dll'
    built = build / 'libsigil.dll' if cross else build / 'Release/sigil.dll'
    shutil.copy2(built, dll)
    dll.chmod(0o644)
    pe = inspect_pe(dll)
    imports = pe['transitive_dlls']
    # Static CRT and vendored codecs: only Windows system DLLs are permitted.
    if not imports or any(not (name.lower() in ('kernel32.dll', 'advapi32.dll', 'bcrypt.dll',
                                               'msvcrt.dll') or
                               name.lower().startswith(('api-ms-win-', 'ext-ms-win-')))
                          for name in imports):
        raise SystemExit(f'Unexpected transitive dependencies: {imports}')
    licenses = [source / 'LICENSE', *source.glob('licenses/*')]
    for dependency in ('libchdr', 'tiny-AES-c'):
        licenses.extend(p for p in (source / 'third_party' / dependency).rglob('*')
                        if p.is_file() and p.name.lower().startswith(('license', 'copying', 'unlicense')))
    for license in licenses:
        shutil.copy2(license, notices / '__'.join(license.relative_to(source).parts))
    for license in (ROOT / 'docs/windows/native-licenses').rglob('*'):
        if license.is_file():
            shutil.copy2(license, notices / ('wheel__' + '__'.join(
                license.relative_to(ROOT / 'docs/windows/native-licenses').parts)))
    manifest = {
        'source': REPO, 'commit': SIGIL, 'architecture': 'PE AMD64',
        'compiler': f'Zig {run(str(zig), "version")}' if cross else
                    subprocess.run(['cl'], capture_output=True, text=True).stderr.strip().splitlines()[0],
        'compiler_sha256': hashlib.sha256(zig.read_bytes()).hexdigest() if cross else None,
        'runtime': 'Windows UCRT/system DLLs; static codecs' if cross else 'MSVC static CRT (/MT)',
        'native_tests': 'not run (cross build)' if cross else 'ctest passed',
        'transitive_dlls': imports,
        'submodules': run('git', 'submodule', 'status', '--recursive', cwd=source).splitlines(),
        'sha256': hashlib.sha256(dll.read_bytes()).hexdigest(),
        'licenses': sorted(p.relative_to(notices).as_posix()
                           for p in notices.rglob('*') if p.is_file()),
    }
    (bundle / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
