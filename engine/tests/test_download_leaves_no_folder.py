"""A download that did not finish leaves no empty game folder behind."""
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine.sync_core import RomMClient  # noqa: E402

FOLDER = {'id': 7, 'fs_name': 'Minecraft', 'fs_extension': '', 'platform_slug': 'ps4',
          'files': [{'id': 1, 'file_name': 'eboot.bin'}, {'id': 2, 'file_name': 'data.bin'}]}
ONE_FILE = {**FOLDER, 'files': FOLDER['files'][:1]}


def _zip():
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr('eboot.bin', b'e' * 2000)
        z.writestr('data.bin', b'd' * 2000)
    return out.getvalue()


class Response:
    def __init__(self, details=None, body=b'', status=200):
        self.details, self.content, self.status_code = details, body, status
        self.headers = {'content-length': str(len(body))}

    def json(self):
        return self.details

    def iter_content(self, chunk_size=0):
        yield self.content

    def close(self):
        pass


class Session:
    def __init__(self, *responses):
        self.responses = list(responses)

    def get(self, *_a, **_k):
        return self.responses.pop(0)


class LeavesNoFolder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.platform = Path(tmp.name) / 'ps4'
        self.game = self.platform / 'Minecraft'

    def download(self, details, response, cancel=False, **kw):
        client = RomMClient.__new__(RomMClient)
        client.base_url = 'https://romm.example'
        client.ensure_authenticated = lambda: True
        client.session = Session(Response(details), response)
        return client.download_rom(7, 'Minecraft', self.game,
                                   cancellation_checker=lambda: cancel, **kw)

    def test_cancelled(self):
        for details in (FOLDER, ONE_FILE):
            with self.subTest(files=len(details['files'])):
                ok, why = self.download(details, Response(body=_zip()), cancel=True)
                self.assertEqual((ok, why), (False, 'cancelled'))
                self.assertFalse(self.game.exists())
                self.assertTrue(self.platform.is_dir())

    def test_refused_by_the_server(self):
        ok, _why = self.download(FOLDER, Response(status=404))
        self.assertFalse(ok)
        self.assertFalse(self.game.exists())

    def test_a_folder_that_was_there_stays(self):
        self.game.mkdir(parents=True)
        self.download(FOLDER, Response(body=_zip()), cancel=True)
        self.assertTrue(self.game.is_dir())

    def test_files_that_were_there_stay(self):
        self.game.mkdir(parents=True)
        (self.game / 'eboot.bin').write_bytes(b'mine')
        self.download(FOLDER, Response(body=_zip()), cancel=True, file_ids='2')
        self.assertEqual([p.name for p in self.game.iterdir()], ['eboot.bin'])

    def test_finished_is_kept(self):
        ok, why = self.download(FOLDER, Response(body=_zip()))
        self.assertTrue(ok, why)
        self.assertEqual(sorted(p.name for p in self.game.iterdir()),
                         ['data.bin', 'eboot.bin'])


if __name__ == '__main__':
    unittest.main()
