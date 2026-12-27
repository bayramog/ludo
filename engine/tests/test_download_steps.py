"""Every path of download_rom tells its callback what it is doing: a game that
dropped went back to 0% with no word why.

Run with `python3 engine/tests/test_download_steps.py`; all HTTP is stubbed.
"""
import io
import os
import sys
import tempfile
import types
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import requests  # noqa: E402

from romm_sync_engine import download_steps, sync_core  # noqa: E402
from romm_sync_engine.sync_core import CollectionSyncManager, RomMClient  # noqa: E402

FAILURES = []


def check(label, got, want):
    if got != want:
        FAILURES.append(label)
    print(('ok  ' if got == want else 'FAIL'), label, '' if got == want else f'{got!r} != {want!r}')


class Response:
    def __init__(self, body=b'', die=None, headers=None, status=200, details=None):
        self.body, self.die, self.details = body, die, details
        self.headers, self.status_code = headers or {}, status

    def json(self):
        return self.details

    def close(self):
        pass

    def iter_content(self, chunk_size=1):
        for i in range(0, len(self.body), 20000):
            if self.die is not None and i >= self.die:
                raise requests.exceptions.ConnectionError('drop')
            yield self.body[i:i + 20000]


def steps(details, *responses):
    """The steps told, once each, and the updates."""
    client = RomMClient.__new__(RomMClient)
    client.base_url, client.ensure_authenticated = 'http://x', lambda: True
    answers = [Response(details=details), *responses]
    client.session = types.SimpleNamespace(get=lambda *a, **k: answers.pop(0))
    updates = []
    with tempfile.TemporaryDirectory() as t, mock.patch.object(sync_core.time, 'sleep'):
        ok, why = client.download_rom(1, 'g', Path(t) / details['fs_name'], updates.append)
    said = [str(download_steps.step(u, plain='plain')[0]) for u in updates]
    return ok, [s for i, s in enumerate(said) if i == 0 or said[i - 1] != s], updates


def zipped(*names):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for name in names:
            z.writestr(name, os.urandom(60000))
    return out.getvalue()


def main():
    folder = {'fs_name': 'G', 'files': [{'id': 1, 'file_name': 'a.bin'}, {'id': 2, 'file_name': 'b.bin'}],
              'has_multiple_files': True, 'platform_slug': 'psx'}
    body = zipped('a.bin', 'b.bin')
    again = ['plain', 'Retrying (2/5)…', 'Attempt 2/5', 'Extracting…', 'Finishing…']
    for size in (120000, 0):
        check(f'a folder of size {size} that drops',
              steps({**folder, 'fs_size_bytes': size}, Response(body, die=40000), Response(body))[:2],
              (True, again))

    one = {'fs_name': 'g.bin', 'fs_extension': 'bin', 'platform_slug': 'psx',
           'files': [{'id': 1, 'file_name': 'g.bin'}]}
    body = os.urandom(80000)
    for headers in ({'content-length': '80000'}, {}):
        ok, said, updates = steps(one, Response(body, die=40000, headers={'accept-ranges': 'bytes', **headers}),
                                  Response(body[40000:], status=206))
        check(f'a file that resumes, {headers}', (ok, said),
              (True, ['plain', 'Retrying (2/5)…', 'Attempt 2/5', 'Finishing…']))
        counts = [u['downloaded'] for u in updates]
        check('and never counts back', counts, sorted(counts))
    check('a proxy not back yet uses an attempt, not all of them',
          steps(one, Response(body, die=40000, headers={'accept-ranges': 'bytes'}),
                Response(status=502), Response(body[40000:], status=206))[:2],
          (True, ['plain', 'Retrying (2/5)…', 'Retrying (3/5)…', 'Attempt 3/5', 'Finishing…']))

    check('nor is its waiting page taken for the game',
          steps(one, Response(body, die=40000, headers={'accept-ranges': 'bytes'}),
                Response(b'<html>', headers={'content-type': 'text/html'}),
                Response(body[40000:], status=206))[1],
          ['plain', 'Retrying (2/5)…', 'Retrying (3/5)…', 'Attempt 3/5', 'Finishing…'])
    ok, said, updates = steps(one, Response(body, die=40000, headers={'accept-ranges': 'bytes'}),
                              Response(body[40000:], status=206))
    bar = [u['progress'] for u in updates if 'progress' in u]
    check('the bar of an unknown size only goes up', bar, sorted(bar))

    body = zipped('game/run.exe')
    check('a zipped PC game is unpacked under its name',
          steps({'fs_name': 'g.zip', 'fs_extension': 'zip', 'platform_slug': 'win',
                 'files': [{'id': 1, 'file_name': 'g.zip'}]},
                Response(body, headers={'content-length': str(len(body))}))[1],
          ['plain', 'Extracting…', 'Finishing…'])

    # A collection syncing by itself: its bar must not fall back while a game
    # is unpacked, and its row says the step.
    m = CollectionSyncManager.__new__(CollectionSyncManager)
    seen = []
    with tempfile.TemporaryDirectory() as t:
        m.settings = types.SimpleNamespace(get=lambda section, key, default=None: (
            t if key == 'rom_directory' else default))
        m.log = m.push_notification = m._sync_steam_if_enabled = lambda *a, **k: None
        m.running, m.selected_collections, m.download_progress = True, {'Zelda'}, {}
        m.available_games = []

        def download_rom(rom_id, name, path, progress_callback, cancellation_checker):
            for update in ({'progress': 0.5}, {'progress': 0.5, 'attempt': 2, 'attempts': 5,
                                               'reconnecting': 'restart'}, {'extracting': 10}):
                progress_callback(update)
                now = m.download_progress['Zelda']
                seen.append((now['downloaded_pct'], *map(str, now['step'])))
            return True, 'ok'
        m.romm_client = types.SimpleNamespace(download_rom=download_rom)
        m.handle_added_games([{'id': 1, 'name': 'g', 'fs_name': 'g.zip', 'platform_slug': 'psx'}],
                             {1}, 'Zelda')
    check('a collection says its steps', seen, [
        (50.0, '', ''), (50.0, 'Retrying (2/5)…', 'connection lost, starting over'),
        (100.0, 'Extracting…', '')])
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
