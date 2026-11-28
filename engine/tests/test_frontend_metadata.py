#!/usr/bin/env python3
"""Portable export fixtures, run directly by tests/run.sh and Windows CI."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from emudeck_fixture import directory_link, remove_directory_link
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
        self.path.write_bytes(ET.tostring(tree.getroot(), encoding='utf-8'))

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

    def test_absolute_and_parent_relative_user_paths_survive_export(self):
        tree = ET.ElementTree(ET.Element('gameList'))
        for path in ('../user.zip', r'C:\User\Game.zip', r'\\server\share\Game.zip'):
            game = ET.SubElement(tree.getroot(), 'game')
            ET.SubElement(game, 'path').text = path
            ET.SubElement(game, 'name').text = 'User'
        tree.write(self.path, encoding='utf-8')
        self.apply()
        self.assertEqual([g.findtext('path') for g in self.tree().findall('game')][:3],
                         ['../user.zip', r'C:\User\Game.zip', r'\\server\share\Game.zip'])
        tree = self.tree()
        tree.find('game[4]/path').text = str(self.root / 'user-renamed.zip')
        tree.write(self.path, encoding='utf-8')
        self.games[0]['fields']['name'] = 'Independent update'
        self.assertEqual(self.apply()['conflicts'][0]['field'], 'path')
        self.assertEqual(self.tree().findtext('game[4]/path'), str(self.root / 'user-renamed.zip'))
        self.assertEqual(self.tree().findtext('game[4]/name'), 'Independent update')

    def test_absolute_unowned_path_collision_is_not_adopted(self):
        tree = ET.ElementTree(ET.Element('gameList'))
        game = ET.SubElement(tree.getroot(), 'game')
        ET.SubElement(game, 'path').text = str(self.root / 'ROMs' / 'Game & one.zip')
        ET.SubElement(game, 'name').text = 'User'
        tree.write(self.path, encoding='utf-8')
        before = self.path.read_bytes()
        self.assertEqual(self.apply()['conflicts'][0]['reason'], 'path-collision')
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.exporter.ledger.exists())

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
    if path == exporter.root / sys.argv[2]:
        os._exit(17)
M._atomic = crash
exporter.apply('server', games, exporter.preview('server', games)['token'], frontend_closed=True)
"""
        for destination in (self.path, self.exporter.ledger):
            with self.subTest(destination=destination.name):
                child = subprocess.run([sys.executable, '-c', script, str(self.path), destination.name],
                                       env={**os.environ, 'PYTHONPATH': str(Path(M.__file__).parents[1])},
                                       capture_output=True, timeout=20)
                self.assertEqual(child.returncode, 17, child.stderr.decode())
                with self.assertRaises(M.ExportConflict):
                    self.exporter.preview('server', self.games)
                if destination == self.exporter.ledger:
                    atomic = M._atomic
                    def busy_ledger(path, data):
                        if path == self.exporter.ledger:
                            raise PermissionError('sharing violation during rollback')
                        atomic(path, data)
                    with patch.object(M, '_atomic', busy_ledger):
                        with self.assertRaises(PermissionError):
                            self.exporter.recover(frontend_closed=True)
                    self.assertTrue(self.exporter.journal.exists())
                    self.assertEqual(self.path.read_bytes(), before[0])
                self.assertTrue(self.exporter.recover(frontend_closed=True)['recovered'])
                self.assertEqual(before, [self.path.read_bytes(), self.exporter.ledger.read_bytes()])
                self.assertFalse(self.exporter.recover(frontend_closed=True)['recovered'])

    def test_completed_export_backup_supports_paired_rollback_and_retry(self):
        first = self.apply()
        self.assertFalse((Path(first['backup']) / self.path.name).exists())
        self.assertFalse((Path(first['backup']) / self.exporter.ledger.name).exists())
        before = [self.path.read_bytes(), self.exporter.ledger.read_bytes()]
        self.games[0]['fields']['name'] = 'Updated'
        report = self.apply()
        backup = Path(report['backup'])
        for destination, old in zip((self.path, self.exporter.ledger), before):
            self.assertEqual((backup / destination.name).read_bytes(), old)
            destination.write_bytes((backup / destination.name).read_bytes())
        self.assertEqual(before, [self.path.read_bytes(), self.exporter.ledger.read_bytes()])
        self.assertTrue(self.apply()['changed'])
        self.assertEqual(self.tree().findtext('game/name'), 'Updated')
        self.assertFalse(self.apply()['changed'])

    def test_failed_initial_export_restores_absent_preimages(self):
        atomic = M._atomic
        def busy_ledger(path, data):
            if path == self.exporter.ledger:
                raise PermissionError('sharing violation')
            atomic(path, data)
        with patch.object(M, '_atomic', busy_ledger):
            with self.assertRaises(PermissionError):
                self.apply()
        self.assertFalse(self.path.exists())
        self.assertFalse(self.exporter.ledger.exists())
        self.assertFalse(self.exporter.journal.exists())
        self.assertTrue(self.apply()['changed'])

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

    def test_windows_extended_path_aliases_are_detected_as_duplicates(self):
        for paths in ((r'C:\ROMs\Game.zip', r'\\?\C:\ROMs\Game.zip'),
                      (r'\\server\share\Game.zip', r'\\?\UNC\SERVER\share\Game.zip')):
            with self.subTest(paths=paths):
                tree = ET.ElementTree(ET.Element('gameList'))
                for path in paths:
                    game = ET.SubElement(tree.getroot(), 'game')
                    ET.SubElement(game, 'path').text = path
                tree.write(self.path, encoding='utf-8')
                before = self.path.read_bytes()
                with self.assertRaises(M.ExportConflict):
                    self.apply()
                self.assertEqual(self.path.read_bytes(), before)

    def test_long_unicode_target_paths_support_export_backup_and_retry(self):
        folder = self.root
        for number in range(4):
            folder /= str(number) + '-' + 'directory' * 8
        folder /= '\u6771\u4eac'
        folder.mkdir(parents=True)
        exporter = M.MetadataExporter(folder / 'gamelist.xml', case_sensitive=False)
        image = folder / '\u8868\u7d19 & image.png'
        image.write_bytes(b'complete')
        games = [{'rom_id': 42, 'path': './\u6771\u4eac & game.zip',
                  'fields': {'name': '\u6771\u4eac', 'image': './' + image.name}}]
        first = self.apply(games, exporter=exporter)
        self.assertTrue(first['changed'])
        self.assertTrue((Path(first['backup']) / 'transaction.json').exists())
        self.assertEqual(ET.parse(exporter.path).findtext('game/name'), '\u6771\u4eac')
        self.assertEqual(ET.parse(exporter.path).findtext('game/image'), './' + image.name)
        self.assertFalse(self.apply(games, exporter=exporter)['changed'])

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

    def test_crlf_fields_round_trip_and_do_not_become_user_conflicts(self):
        self.games[0]['fields']['desc'] = 'First\r\nSecond\rThird\nFourth'
        self.apply()
        before = [self.path.read_bytes(), self.exporter.ledger.read_bytes()]
        self.assertEqual(self.tree().findtext('game/desc'), self.games[0]['fields']['desc'])
        self.assertFalse(self.apply()['changed'])
        self.assertEqual(before, [self.path.read_bytes(), self.exporter.ledger.read_bytes()])
        self.games[0]['fields']['desc'] = 'Updated\r\nDescription'
        self.assertFalse(self.apply()['conflicts'])
        self.assertEqual(self.tree().findtext('game/desc'), 'Updated\r\nDescription')
        self.edit('desc', 'User\r\nDescription')
        # ElementTree's test writer emits literal CR; use references for the user edit.
        self.path.write_bytes(self.path.read_bytes().replace(b'\r', b'&#13;'))
        self.games[0]['fields']['name'] = 'Changed independent field'
        self.assertEqual(self.apply()['conflicts'][0]['field'], 'desc')
        self.assertEqual(self.tree().findtext('game/desc'), 'User\r\nDescription')

    def test_document_comments_and_processing_instructions_survive_changes(self):
        self.path.write_bytes(
            b'<?xml version="1.0"?>\r\n<?frontend custom?>\r\n<!--before-->\r\n'
            b'<gameList><!--inside--></gameList>\r\n<!--after--><?last keep?>')
        self.apply()
        data = self.path.read_bytes()
        for content in (b'<?frontend custom?>', b'<!--before-->', b'<!--inside-->',
                        b'<!--after-->', b'<?last keep?>'):
            self.assertIn(content, data)
        self.assertLess(data.index(b'<!--before-->'), data.index(b'<gameList>'))
        self.assertGreater(data.index(b'<!--after-->'), data.index(b'</gameList>'))
        self.assertFalse(self.apply()['changed'])

    def test_user_field_tail_survives_update_and_field_removal(self):
        self.apply()
        tree = self.tree()
        tree.find('game/desc').tail = 'User mixed content'
        tree.write(self.path, encoding='utf-8')
        self.games[0]['fields']['desc'] = 'Updated description'
        self.games[0]['fields']['name'] = 'Independent update'
        self.assertEqual(self.apply()['conflicts'][0]['field'], 'desc')
        self.assertEqual(self.tree().find('game/desc').tail, 'User mixed content')
        del self.games[0]['fields']['desc']
        self.assertTrue(self.apply()['conflicts'])
        self.assertEqual(self.tree().findtext('game/desc'), 'RomM description')
        self.assertEqual(self.tree().find('game/desc').tail, 'User mixed content')

    def test_windows_reserved_names_and_invalid_characters_are_rejected(self):
        for path in ('CON.zip', 'dir/aux', 'NuL.txt', 'COM1.png', 'lpt9.zip',
                     'CON .zip', 'COM\u00b9.zip', 'CONIN$', 'bad?.zip', 'bad*.zip',
                     'bad|name.zip', 'bad<name>.zip', 'bad"name.zip',
                     'bad\nname.zip', 'trailing.zip.', 'trailing.zip '):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.games[0]['path'] = path
                self.apply()
        self.assertFalse(self.path.exists())
        self.assertFalse(self.exporter.ledger.exists())
        self.games[0]['path'] = './safe.zip'
        self.games[0]['fields']['image'] = './NUL.png'
        with self.assertRaises(ValueError):
            self.apply()
        case_sensitive = M.MetadataExporter(self.path, case_sensitive=True)
        self.games[0]['path'] = './CON.zip'
        self.games[0]['fields'] = {'name': 'Case-sensitive target'}
        if os.name == 'nt':
            with self.assertRaises(ValueError):
                self.apply(exporter=case_sensitive)
        else:
            self.apply(exporter=case_sensitive)
            self.assertEqual(self.tree().findtext('game/path'), './CON.zip')

    def test_native_windows_default_detects_case_collisions(self):
        self.path.write_bytes(b'<gameList><game><path>./ROMs/GAME &amp; one.zip</path>'
                              b'<name>User</name></game></gameList>')
        # Patch only construction: actual filesystem operations still run on this OS.
        with patch.object(M, 'os') as platform:
            platform.name = 'nt'
            exporter = M.MetadataExporter(str(self.path))
        before = self.path.read_bytes()
        self.assertEqual(self.apply(exporter=exporter)['conflicts'][0]['reason'], 'path-collision')
        self.assertEqual(self.path.read_bytes(), before)

    def test_stale_media_excludes_other_entries_with_equivalent_paths(self):
        (self.root / 'cover.png').write_bytes(b'completed')
        self.games[0]['fields']['image'] = './cover.png'
        self.apply()
        tree = self.tree()
        other = ET.SubElement(tree.getroot(), 'game')
        ET.SubElement(other, 'path').text = './other.zip'
        image = ET.SubElement(other, 'image')
        image.text = r'.\COVER.png'
        ET.SubElement(other, 'video').text = '../user-media/video.mp4'
        tree.write(self.path, encoding='utf-8')
        del self.games[0]['fields']['image']
        self.assertEqual(self.apply()['stale_media'], [])
        self.assertEqual(self.tree().findtext('game/image'), r'.\COVER.png')
        self.games[0]['fields']['image'] = './cover.png'
        self.apply()
        tree = self.tree()
        tree.find('game[2]/image').text = str(self.root / 'cover.png')
        tree.write(self.path, encoding='utf-8')
        del self.games[0]['fields']['image']
        self.assertEqual(self.apply()['stale_media'], [])
        self.assertEqual(self.tree().findtext('game/video'), '../user-media/video.mp4')
        self.assertEqual((self.root / 'cover.png').read_bytes(), b'completed')

    def test_edit_after_xml_replace_retains_journal_instead_of_reporting_success(self):
        self.apply()
        self.games[0]['fields']['name'] = 'Updated'
        external = b'<gameList><!--frontend edited the installed XML--></gameList>'
        atomic = M._atomic
        def concurrent(path, data):
            atomic(path, data)
            if path == self.exporter.ledger:
                self.path.write_bytes(external)
        with patch.object(M, '_atomic', concurrent):
            with self.assertRaises(M.ExportConflict):
                self.apply()
        self.assertEqual(self.path.read_bytes(), external)
        self.assertTrue(self.exporter.journal.exists())
        with self.assertRaises(M.ExportConflict):
            self.exporter.recover(frontend_closed=True)

    def test_edit_of_unchanged_file_during_rollback_retains_journal(self):
        self.apply()
        before = self.path.read_bytes()
        self.games[0]['fields']['name'] = 'Updated'
        external = b'{"frontend-owned-edit": true}'
        atomic = M._atomic
        def concurrent(path, data):
            if path == self.exporter.ledger:
                raise PermissionError('ledger sharing violation')
            atomic(path, data)
            if path == self.path and data == before:
                self.exporter.ledger.write_bytes(external)
        with patch.object(M, '_atomic', concurrent):
            with self.assertRaises(M.ExportConflict):
                self.apply()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.exporter.ledger.read_bytes(), external)
        self.assertTrue(self.exporter.journal.exists())

    def test_empty_files_and_invalid_recovery_journal_fail_explicitly(self):
        self.path.write_bytes(b'')
        with self.assertRaises(ET.ParseError):
            self.apply()
        self.path.write_bytes(b'<gameList/>')
        self.exporter.ledger.write_bytes(b'')
        with self.assertRaises(ValueError):
            self.apply()
        self.exporter.ledger.unlink()
        for journal in ('[]', '{"schema": 1, "files": [null]}',
                        '{"schema": 1, "files": [{"name": "gamelist.xml"},'
                        '{"name": ".ludo-metadata.json"}]}',
                        '{"schema": 1, "files": [{"name": "gamelist.xml",'
                        '"before": null, "after": "invalid", "data": []},'
                        '{"name": ".ludo-metadata.json"}]}'):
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

    def test_windows_junction_metadata_is_rejected_before_reading(self):
        info = Mock(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
        with patch.object(Path, 'lstat', return_value=info), \
                patch.object(Path, 'read_bytes') as read:
            with self.assertRaisesRegex(ValueError, 'junction'):
                M._read(self.path)
        read.assert_not_called()

    def test_symlink_media_escape_and_symlink_target_are_rejected(self):
        with tempfile.TemporaryDirectory(prefix='outside-metadata-') as outside:
            image = Path(outside) / 'cover.png'
            image.write_bytes(b'not ours')
            if os.name == 'nt':
                linked = self.root / 'linked-media'
                directory_link(linked, Path(outside))
                self.addCleanup(remove_directory_link, linked)
                media = './linked-media/cover.png'
            else:
                (self.root / 'cover.png').symlink_to(image)
                media = './cover.png'
            self.games[0]['fields']['image'] = media
            with self.assertRaises(ValueError):
                self.apply()
            if os.name == 'nt':
                directory_link(self.path, Path(outside))
                self.addCleanup(remove_directory_link, self.path)
            else:
                self.path.symlink_to(Path(outside) / 'gamelist.xml')
            with self.assertRaises(ValueError):
                self.apply()


if __name__ == '__main__':
    unittest.main()
