"""Core downloads refresh stale index CRCs, take a build newer than the index,
and never trust ZIP headers.

Run with `python3 engine/tests/test_core_download_crc.py`; all HTTP is stubbed.
"""
import io
import json
import sys
import tempfile
import time
import zipfile
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import previous, sync_core  # noqa: E402
from romm_sync_engine.sync_core import RetroArchInterface  # noqa: E402
from romm_sync_engine.updates import Interrupted  # noqa: E402

FAILURES = []
BASE = 'https://bot/x'
CORE = 'pcsx2_libretro.so'
PAYLOAD = b'new core payload'
CRC = f'{zlib.crc32(PAYLOAD):08x}'
OLD_CRC = 'bbebb20f'


def check(label, got, want):
    if got != want:
        FAILURES.append(label)
    print(('ok  ' if got == want else 'FAIL'), label, '' if got == want else f'{got!r} != {want!r}')


def run_case(label, initial_crc, refreshed_crc, success, corrupt=False, game=False,
             built=(2025, 12, 31), arrives=99,
             why='damaged', existing=b'existing core', member=CORE):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(zipfile.ZipInfo(member, (*built, 8, 0, 0)), PAYLOAD)
    data = good = buf.getvalue()
    if corrupt:
        # Leave both ZIP CRC headers intact, but change the stored payload.
        offset = data.index(PAYLOAD)
        data = data[:offset] + bytes([data[offset] ^ 1]) + data[offset + 1:]

    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        dest = root / 'cores'
        dest.mkdir()
        final = dest / CORE
        if existing:
            final.write_bytes(existing)
            final.chmod(0o700)
        cache_file = root / 'libretro_core_index.json'
        cache_file.write_text(json.dumps({
            'base': BASE, 'fetched': time.time(),
            'cores': {'pcsx2': {'file': CORE + '.zip', 'crc': initial_crc,
                                'date': '2026-01-01'}},
        }))
        ra = RetroArchInterface.__new__(RetroArchInterface)
        ra._buildbot_index_cache = None
        ra._buildbot_index_failed_at = None
        ra.cores_dir = dest
        ra._buildbot_base = lambda: (BASE, '.so')
        ra.core_download_support = lambda: {'available': True}
        ra.find_writable_cores_directory = lambda: dest
        ra._fetch_core_info = mock.Mock()

        fetched = []

        def get(url, **kwargs):
            if url == BASE + '/.index-extended':
                if isinstance(refreshed_crc, Exception):
                    raise refreshed_crc
                text = (f'2026-01-01 {refreshed_crc} {CORE}.zip\n'
                        if refreshed_crc else f'2026-01-01 {CRC} other_libretro.so.zip\n')
                return mock.Mock(text=text, raise_for_status=lambda: None, url=url, history=())
            assert url == BASE + '/' + CORE + '.zip', url
            response = mock.MagicMock(url=url, history=())
            response.__enter__.return_value = response
            response.headers = {'Content-Length': str(len(data))}
            fetched.append(url)
            response.iter_content.return_value = [good if len(fetched) >= arrives else data]
            return response

        with mock.patch.object(sync_core, 'machine_cache_dir', return_value=root), \
                mock.patch.object(previous, 'machine_cache_dir', return_value=root), \
                mock.patch.object(sync_core.requests, 'get', side_effect=get) as http, \
                mock.patch.object(ra, 'list_downloadable_cores',
                                  wraps=ra.list_downloadable_cores) as index:
            if game:
                try:
                    ra.download_core('pcsx2', mock.Mock(side_effect=Interrupted))
                    check(label, 'went on', 'Interrupted')
                except Interrupted:
                    check(label, [(p, p.read_bytes()) for p in dest.iterdir()],
                          [(final, b'existing core')])
                return
            swapped = []
            result = ra.download_core('pcsx2', before_swap=swapped.append)
            note = previous.notes('ahead:core:pcsx2')

        refresh = initial_crc != CRC
        check(label + ': success', result['success'], success)
        check(label + ': index calls', index.call_args_list,
              [mock.call()] + [mock.call(force_refresh=True)] * (2 if corrupt else 1) if refresh else [mock.call()])
        check(label + ': archive GETs',
              sum(call.args[0].endswith('.zip') for call in http.call_args_list),
              2 if corrupt else 1)
        check(label + ': refresh GETs',
              sum(call.args[0].endswith('/.index-extended') for call in http.call_args_list),
              (2 if corrupt else 1) if refresh else 0)
        check(label + ': installed bytes', final.read_bytes() if final.exists() else None,
              PAYLOAD if success else existing)
        check(label + ': temporary files cleaned', list(dest.iterdir()),
              [final] if success or existing else [])
        check(label + ': the one before kept, unless it is the same', swapped,
              [final] if success and existing not in (None, PAYLOAD) else [])
        check(label + ': info only on success', ra._fetch_core_info.call_count, int(success))
        # The next check compares with this list: what was just installed is no update.
        listed = ra.list_downloadable_cores()[CORE.split('_')[0]]['crc'] if success else ''
        check(label + ': remembered when ahead of the list', note,
              {'crc': CRC, 'built': '%d-%02d-%02d' % built, 'list_crc': listed} if success and listed != CRC else {})
        if success and refresh and refreshed_crc == CRC:
            check(label + ': memory cache refreshed', ra._buildbot_index_cache['pcsx2']['crc'], CRC)
            check(label + ': disk cache refreshed',
                  json.loads(cache_file.read_text())['cores']['pcsx2']['crc'], CRC)
        if final.exists():
            check(label + ': its rights', final.stat().st_mode & 0o777,
                  0o700 if existing else 0o755)
        if not success:
            check(label + ': why', result['why'], why)
            check(label + ': rejection reason', ('Bad CRC-32' if corrupt else
                  'could not be refreshed' if why == 'offline' else 'checksum mismatch')
                  in result['message'], True)


def main():
    run_case('stale index recovery', OLD_CRC, CRC, True)
    run_case('matching index', CRC, CRC, True)
    run_case('persistent mismatch', OLD_CRC, '12345678', False)
    run_case('refresh unavailable returns stale', OLD_CRC, OSError('unreachable'), False, why='offline')
    run_case('newer, but the list is out of reach', OLD_CRC, OSError('unreachable'), False,
             why='offline', built=(2026, 1, 2))
    run_case('refreshed entry absent', OLD_CRC, None, False)
    run_case('corrupt ZIP payload, matching header', CRC, CRC, False, corrupt=True)
    run_case('damaged once, fetched again', CRC, CRC, True, corrupt=True, arrives=2)
    # On 2026-12-27 the buildbot served new cores with the day before's CRCs.
    run_case('newer than the list', OLD_CRC, OLD_CRC, True, built=(2026, 1, 2))
    run_case('rebuilt on the day of the list', OLD_CRC, OLD_CRC, True, built=(2026, 1, 1))
    run_case('newer than the list, but damaged', OLD_CRC, OLD_CRC, False, corrupt=True,
             built=(2026, 1, 2))
    run_case('newer, but withdrawn from the list', OLD_CRC, None, False, built=(2026, 1, 2))
    run_case('first core, newer than the list', OLD_CRC, OLD_CRC, True, built=(2026, 1, 2),
             existing=None)
    run_case('first core, damaged', CRC, CRC, False, corrupt=True, existing=None)
    run_case('that build is there already', OLD_CRC, OLD_CRC, True, built=(2026, 1, 2),
             existing=PAYLOAD)
    run_case('newer, but another core', OLD_CRC, OLD_CRC, False, built=(2026, 1, 2),
             member='other_libretro.so')
    run_case('a game stops it', CRC, CRC, False, game=True)
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
