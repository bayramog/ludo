#!/usr/bin/env python3
"""Portable export fixtures, run directly by tests/run.sh and Windows CI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from romm_sync_engine import frontend_metadata as M


class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='ludo-metadata-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.path = self.root / 'gamelist.xml'
        self.exporter = M.MetadataExporter(self.path, case_sensitive=False)
        self.games = [{'rom_id': 42, 'path': r'.\ROMs\Game & one.zip',
                       'fields': {'name': 'Title & <escaped>', 'desc': 'RomM description'}}]

    def apply(self, games=None, source='server', exporter=None):
        exporter = exporter or self.exporter
        games = self.games if games is None else games
        report = exporter.preview(source, games)
        return exporter.apply(source, games, report['token'], frontend_closed=True)

    def tree(self):
        return ET.parse(self.path)

    def edit(self, field, text, remove=False):
        tree = self.tree()
        game = tree.getroot().find('game')
        element = game.find(field)
        if remove:
            game.remove(element)
        else:
            if element is None:
                element = ET.SubElement(game, field)
            element.text = text
        tree.write(self.path, encoding='utf-8')

    def test_preview_idempotence_xml_and_windows_paths(self):
        self.games[0]['fields']['name'] += ' \u6771\u4eac'
        preview = self.exporter.preview('server', self.games)
        self.assertTrue(preview['changed'])
        self.assertFalse(self.path.exists())
        self.assertFalse(self.exporter.ledger.exists())
        self.assertFalse((self.root / '.ludo-metadata-backups').exists())
        first = self.apply()
        before = [self.path.read_bytes(), self.exporter.ledger.read_bytes()]
        second = self.apply()
        self.assertFalse(second['changed'])
        self.assertIsNone(second['backup'])
        self.assertEqual(before, [self.path.read_bytes(), self.exporter.ledger.read_bytes()])
        game = self.tree().getroot().find('game')
        self.assertEqual(game.findtext('name'), self.games[0]['fields']['name'])
        self.assertEqual(game.findtext('path'), './ROMs/Game & one.zip')
        self.assertIn(b'&amp;', self.path.read_bytes())
        self.assertEqual(game.findtext('ludoId'), 'server:42')
        self.assertTrue(Path(first['backup']).is_dir())

    def test_user_fields_survive_update_and_removal(self):
        self.apply()
        self.edit('name', 'User title')
        self.edit('favorite', 'true')
        self.edit('desc', '', remove=True)
        self.games[0]['fields'].update(name='New RomM', desc='New description')
        report = self.apply()
        game = self.tree().getroot().find('game')
        self.assertEqual(game.findtext('name'), 'User title')
        self.assertEqual(game.findtext('favorite'), 'true')
        self.assertIsNone(game.find('desc'))
        self.assertEqual({c['field'] for c in report['conflicts']}, {'name', 'desc'})
        before = self.path.read_bytes()
        self.assertTrue(self.apply([])['conflicts'])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.apply()['changed'])

    def test_unchanged_field_removal_and_game_deletion(self):
        self.apply()
        del self.games[0]['fields']['desc']
        self.apply()
        self.assertIsNone(self.tree().getroot().find('game/desc'))
        report = self.apply([])
        self.assertTrue(report['changed'])
        self.assertEqual(self.tree().getroot().findall('game'), [])
        self.assertEqual(json.loads(self.exporter.ledger.read_bytes())['entries'], {})
        self.assertFalse(self.apply([])['changed'])

    def test_rename_uses_romm_identity_and_preserves_user_rename(self):
        self.apply()
        self.games[0]['path'] = './new.zip'
        self.apply()
        self.assertEqual(self.tree().findtext('game/path'), './new.zip')
        self.edit('path', './user.zip')
        self.games[0]['path'] = './next.zip'
        report = self.apply()
        self.assertEqual(self.tree().findtext('game/path'), './user.zip')
        self.assertIn('path', [c['field'] for c in report['conflicts']])
        self.assertEqual(len(self.tree().getroot().findall('game')), 1)

    def test_frontend_discarded_marker_can_match_ledger_path(self):
        self.apply()
        self.edit('ludoId', '', remove=True)
        self.games[0]['fields']['desc'] = 'Updated'
        self.apply()
        self.assertEqual(self.tree().findtext('game/desc'), 'Updated')
        self.assertIsNone(self.tree().find('game/ludoId'))

    def test_user_removed_game_is_not_recreated(self):
        self.apply()
        self.path.write_text('<gameList/>', encoding='utf-8')
        report = self.apply()
        self.assertEqual(report['conflicts'][0]['reason'], 'user-removed-or-renamed')
        self.assertEqual(len(self.tree().getroot()), 0)

    def test_unowned_collision_and_case_insensitive_rename_collision(self):
        self.path.write_text('<gameList><game><path>./roms/GAME &amp; one.zip</path>'
                             '<name>User</name><favorite>true</favorite></game></gameList>',
                             encoding='utf-8')
        before = self.path.read_bytes()
        self.assertEqual(self.apply()['conflicts'][0]['reason'], 'path-collision')
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.exporter.ledger.exists())
        self.path.unlink()
        self.apply()
        tree = self.tree()
        other = ET.SubElement(tree.getroot(), 'game')
        ET.SubElement(other, 'path').text = './OTHER.zip'
        tree.write(self.path, encoding='utf-8')
        before = self.path.read_bytes()
        self.games[0]['path'] = './other.zip'
        self.assertTrue(self.apply()['conflicts'])
        self.assertEqual(self.path.read_bytes(), before)

    def test_two_sources_and_two_installations_do_not_leak(self):
        self.apply()
        second = [{'rom_id': 42, 'path': './other.zip', 'fields': {'name': 'Other instance'}}]
        self.apply(second, source='other')
        self.apply([])
        self.assertEqual(self.tree().findtext('game/name'), 'Other instance')
        folder = self.root / 'installation2'
        folder.mkdir()
        target = M.MetadataExporter(folder / 'gamelist.xml')
        self.apply(exporter=target)
        self.assertEqual(ET.parse(target.path).findtext('game/name'), 'Title & <escaped>')
        self.assertEqual(self.tree().findtext('game/name'), 'Other instance')

    def test_completed_media_stale_media_and_partial_replacement(self):
        image = self.root / 'media & art.png'
        image.write_bytes(b'completed-media')
        self.games[0]['fields']['image'] = './media & art.png'
        self.apply()
        partial = self.root / 'new.png.part'
        partial.write_bytes(b'partial')
        self.games[0]['fields']['image'] = './new.png.part'
        report = self.apply()
        self.assertEqual(report['warnings'][0]['reason'], 'missing-or-incomplete-media')
        self.assertEqual(self.tree().findtext('game/image'), './media & art.png')
        self.assertFalse(report['changed'])
        partial.rename(self.root / 'new.png')
        self.games[0]['fields']['image'] = './new.png'
        self.assertEqual(self.apply()['stale_media'], ['./media & art.png'])
        self.assertTrue(image.exists())
        self.assertEqual(self.apply([])['stale_media'], ['./new.png'])
        self.assertTrue((self.root / 'new.png').exists())

    def test_missing_or_empty_media_is_not_exported(self):
        (self.root / 'empty.png').touch()
        for filename in ('missing.png', 'empty.png'):
            with self.subTest(filename=filename):
                self.games[0]['fields']['image'] = filename
                report = self.apply()
                self.assertTrue(report['warnings'])
                self.assertIsNone(self.tree().find('game/image'))

    def test_preview_token_detects_frontend_ledger_and_media_changes(self):
        image = self.root / 'cover.png'
        image.write_bytes(b'first')
        self.games[0]['fields']['image'] = './cover.png'
        self.apply()
        for target in (self.path, self.exporter.ledger, image):
            with self.subTest(target=target.name):
                preview = self.exporter.preview('server', self.games)
                before = target.read_bytes()
                target.write_bytes(before + (b' ' if target != image else b'changed'))
                with self.assertRaises(M.ExportConflict):
                    self.exporter.apply('server', self.games, preview['token'], frontend_closed=True)
                self.assertEqual(target.read_bytes(), before + (b' ' if target != image else b'changed'))
                target.write_bytes(before)

    def test_requires_closed_frontend_and_os_lock(self):
        preview = self.exporter.preview('server', self.games)
        with self.assertRaises(M.ExportConflict):
            self.exporter.apply('server', self.games, preview['token'])
        with self.assertRaises(M.ExportConflict):
            self.exporter.recover()
        lock = M.ProcessLock(self.root / '.ludo-metadata.lock')
        self.assertTrue(lock.acquire())
        try:
            with self.assertRaises(M.ExportConflict):
                self.exporter.preview('server', self.games)
        finally:
            lock.release()

    def test_failed_ledger_write_rolls_back_and_backup_is_exact(self):
        self.path.write_bytes(b'<gameList><!--user comment--></gameList>')
        before = self.path.read_bytes()
        atomic = M._atomic
        def fail_ledger(path, data):
            if path == self.exporter.ledger:
                raise PermissionError('frontend destination busy')
            return atomic(path, data)
        with patch.object(M, '_atomic', fail_ledger):
            with self.assertRaises(PermissionError):
                self.apply()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.exporter.ledger.exists())
        self.assertFalse(self.exporter.journal.exists())
        backup = next((self.root / '.ludo-metadata-backups').iterdir())
        self.assertEqual((backup / 'gamelist.xml').read_bytes(), before)
        self.assertFalse(list(self.root.glob('.ludo-export-*.tmp')))
        self.apply()
        self.assertIn(b'<!--user comment-->', self.path.read_bytes())

    def test_failed_xml_replace_keeps_old_files(self):
        self.apply()
        before = [self.path.read_bytes(), self.exporter.ledger.read_bytes()]
        self.games[0]['fields']['name'] = 'Updated'
        replace = os.replace
        def fail_xml(src, dst):
            if Path(dst) == self.path:
                raise PermissionError('sharing violation')
            return replace(src, dst)
        with patch.object(M.os, 'replace', fail_xml):
            with self.assertRaises(PermissionError):
                self.apply()
        self.assertEqual(before, [self.path.read_bytes(), self.exporter.ledger.read_bytes()])
        self.assertFalse(list(self.root.glob('.ludo-export-*.tmp')))
        self.assertFalse(self.exporter.journal.exists())

    def test_crashed_process_recovers_both_files(self):
        self.apply()
        before = [self.path.read_bytes(), self.exporter.ledger.read_bytes()]
        script = """
import os, sys
from pathlib import Path
from romm_sync_engine import frontend_metadata as M
exporter = M.MetadataExporter(Path(sys.argv[1]))
games = [{'rom_id': 42, 'path': './renamed.zip', 'fields': {'name': 'New'}}]
atomic = M._atomic
def crash(path, data):
    atomic(path, data)
    if path == exporter.path:
        os._exit(17)
M._atomic = crash
exporter.apply('server', games, exporter.preview('server', games)['token'], frontend_closed=True)
"""
        child = subprocess.run([sys.executable, '-c', script, str(self.path)],
                               env={**os.environ, 'PYTHONPATH': str(Path(M.__file__).parents[1])},
                               capture_output=True, timeout=20)
        self.assertEqual(child.returncode, 17, child.stderr.decode())
        with self.assertRaises(M.ExportConflict):
            self.exporter.preview('server', self.games)
        self.assertTrue(self.exporter.recover(frontend_closed=True)['recovered'])
        self.assertEqual(before, [self.path.read_bytes(), self.exporter.ledger.read_bytes()])
        self.assertFalse(self.exporter.recover(frontend_closed=True)['recovered'])

    def test_concurrent_write_before_commit_is_not_overwritten(self):
        self.apply()
        self.games[0]['fields']['name'] = 'Updated'
        external = b'<gameList><game><path>./user.zip</path><name>User</name></game></gameList>'
        atomic = M._atomic
        def concurrent(path, data):
            atomic(path, data)
            if path == self.exporter.journal:
                self.path.write_bytes(external)
        with patch.object(M, '_atomic', concurrent):
            with self.assertRaises(M.ExportConflict):
                self.apply()
        self.assertEqual(self.path.read_bytes(), external)
        self.assertTrue(self.exporter.journal.exists())
        with self.assertRaises(M.ExportConflict):
            self.exporter.recover(frontend_closed=True)
        self.assertEqual(self.path.read_bytes(), external)

    def test_concurrent_edit_during_failed_commit_is_retained(self):
        self.apply()
        self.games[0]['fields']['name'] = 'Updated'
        atomic = M._atomic
        external = b'<gameList><!--frontend wrote here--></gameList>'
        def concurrent(path, data):
            if path == self.exporter.ledger:
                self.path.write_bytes(external)
                raise PermissionError('write failure')
            atomic(path, data)
        with patch.object(M, '_atomic', concurrent):
            with self.assertRaises(M.ExportConflict):
                self.apply()
        self.assertEqual(self.path.read_bytes(), external)
        self.assertTrue(self.exporter.journal.exists())

    def test_malformed_xml_and_unknown_schema_are_not_modified(self):
        self.path.write_bytes(b'<gameList><broken>')
        with self.assertRaises(ET.ParseError):
            self.apply()
        self.assertEqual(self.path.read_bytes(), b'<gameList><broken>')
        self.path.write_bytes(b'<gameList/>')
        self.exporter.ledger.write_text('{"schema": 999, "entries": {}}', encoding='utf-8')
        before = self.exporter.ledger.read_bytes()
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(before, self.exporter.ledger.read_bytes())

    def test_invalid_inputs_and_path_traversal_fail_before_writes(self):
        for path in ('../escape.zip', r'C:\roms\game.zip', r'\\server\share\game.zip',
                     '/absolute.zip', 'C:game.zip', './', 'bad\x00.zip'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.games[0]['path'] = path
                self.apply()
        self.games[0]['path'] = './game.zip'
        for fields in ({'name': 'bad\x01'}, {'favorite': 'true'}, {'name': 4}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.games[0]['fields'] = fields
                self.apply()
        self.assertFalse(self.path.exists())
        self.assertFalse(self.exporter.ledger.exists())

    def test_duplicate_games_and_duplicate_frontend_fields_fail(self):
        with self.assertRaises(ValueError):
            self.apply(self.games * 2)
        self.path.write_text('<gameList><game><path>./a.zip</path><name>A</name>'
                             '<name>B</name></game></gameList>', encoding='utf-8')
        with self.assertRaises(M.ExportConflict):
            self.apply()

    def test_user_attributes_nested_fields_and_mixed_text_survive_removal(self):
        self.apply()
        tree = self.tree()
        game = tree.getroot().find('game')
        game.text = 'User text'
        game.find('name').set('custom', 'user')
        ET.SubElement(game.find('desc'), 'extension').text = 'User child'
        tree.write(self.path, encoding='utf-8')
        self.games[0]['fields'].update(name='New name', desc='New description')
        self.assertEqual({c['field'] for c in self.apply()['conflicts']}, {'name', 'desc'})
        before = self.path.read_bytes()
        self.assertTrue(self.apply([])['conflicts'])
        self.assertEqual(self.path.read_bytes(), before)

    def test_empty_files_and_invalid_recovery_journal_fail_explicitly(self):
        self.path.write_bytes(b'')
        with self.assertRaises(ET.ParseError):
            self.apply()
        self.path.write_bytes(b'<gameList/>')
        self.exporter.ledger.write_bytes(b'')
        with self.assertRaises(ValueError):
            self.apply()
        self.exporter.ledger.unlink()
        for journal in ('[]', '{"schema": 1, "files": [null]}'):
            with self.subTest(journal=journal):
                self.exporter.journal.write_text(journal, encoding='utf-8')
                with self.assertRaises(ValueError):
                    self.exporter.recover(frontend_closed=True)
                self.assertEqual(self.exporter.journal.read_text(encoding='utf-8'), journal)

    def test_journal_failure_never_changes_live_files(self):
        self.apply()
        before = [self.path.read_bytes(), self.exporter.ledger.read_bytes()]
        self.games[0]['fields']['name'] = 'Updated'
        atomic = M._atomic
        def fail_journal(path, data):
            if path == self.exporter.journal:
                raise PermissionError('journal blocked')
            atomic(path, data)
        with patch.object(M, '_atomic', fail_journal):
            with self.assertRaises(PermissionError):
                self.apply()
        self.assertEqual(before, [self.path.read_bytes(), self.exporter.ledger.read_bytes()])
        self.assertFalse(self.exporter.journal.exists())

    @unittest.skipIf(os.name == 'nt', 'Creating Windows symlinks requires optional privilege')
    def test_symlink_media_escape_and_symlink_target_are_rejected(self):
        with tempfile.TemporaryDirectory(prefix='outside-metadata-') as outside:
            image = Path(outside) / 'cover.png'
            image.write_bytes(b'not ours')
            (self.root / 'cover.png').symlink_to(image)
            self.games[0]['fields']['image'] = './cover.png'
            with self.assertRaises(ValueError):
                self.apply()
            self.path.symlink_to(Path(outside) / 'gamelist.xml')
            with self.assertRaises(ValueError):
                self.apply()


if __name__ == '__main__':
    unittest.main()
