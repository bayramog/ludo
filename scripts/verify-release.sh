#!/usr/bin/env bash
# Read-only, anonymous check of the complete release and shipping selector.
# RELEASE_REPOSITORY must name the repository the build actually targets.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
export VERSION="${1:-$(node -p "require('./desktop/package.json').version")}"
"${LUDO_TEST_PYTHON:-python3}" - <<'PY'
import os
import re
import sys

sys.path[:0] = ['app', 'engine']
import requests
from ludo_app import backend
from scripts.release_contract import SUFFIXES, verify_downloads

repository = os.environ.get('RELEASE_REPOSITORY') or backend.GITHUB_API.removeprefix(
    'https://api.github.com/repos/')
if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
    raise SystemExit('invalid RELEASE_REPOSITORY; expected owner/repo')
version = os.environ['VERSION'].removeprefix('v')
# Tool-only override, not a substitute for F5-02's shipping HostProfile source.
backend.GITHUB_API = f'https://api.github.com/repos/{repository}'
backend.release_token = lambda: ''
response = requests.get(f'{backend.GITHUB_API}/releases/tags/v{version}', timeout=30)
response.raise_for_status()
release = response.json()
asset = next(a for a in release['assets'] if a['name'] == 'release-manifest.json')
response = requests.get(asset['browser_download_url'], timeout=30)
response.raise_for_status()
manifest = response.json()
if manifest['version'] != version:
    raise SystemExit('published manifest version disagrees with requested version')
expected = {f'Ludo-v{version}{suffix}' for suffix in SUFFIXES}
if {a['name'] for a in manifest['assets']} != expected:
    raise SystemExit('published manifest omits a required platform')
verify_downloads(release, manifest)
channel = 'beta' if '-' in version else 'stable'
for suffix in SUFFIXES:
    selected = backend.select_release(channel, suffix)
    if not selected or selected['tag_name'] != f'v{version}':
        raise SystemExit(f'{suffix}: updater cannot resolve v{version} anonymously')
    print(f'OK {repository} v{version} {suffix}')
print('All five anonymous downloads match their checksums; device update/rollback is a separate gate.')
PY
