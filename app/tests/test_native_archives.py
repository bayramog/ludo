"""Synthetic fixtures only: no copyrighted ROMs, user keys or global binaries."""

import importlib.util
import os
import stat
import subprocess
import sys
import types
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import py7zr
import pytest
import zstandard

from romm_sync_engine import archives, switch_nsz, title_ids


@pytest.mark.parametrize('extension', ['zip', '7z'])
@pytest.mark.parametrize('long_path', [False, True])
def test_unicode_archive_without_global_tools(tmp_path, extension, long_path):
    if long_path:
        for _ in range(5):
            tmp_path /= 'unicode-\u65e5\u672c-' + 'x' * 48
        if os.name == 'nt':
            tmp_path = Path('\\\\?\\' + str(tmp_path.absolute()))
        tmp_path.mkdir(parents=True)
    source = tmp_path / 'source'
    source.write_bytes(b'fixture')
    archive = tmp_path / f'Pok\u00e9mon.{extension}'
    name = 'Pok\u00e9mon/\u65e5\u672c.bin'
    (tmp_path / 'empty').mkdir()
    if extension == 'zip':
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr(name, source.read_bytes())
            z.writestr('empty/', b'')
    else:
        with py7zr.SevenZipFile(archive, 'w') as z:
            z.write(source, name)
            z.write(tmp_path / 'empty', 'empty')
    destination = tmp_path / 'output'
    seen = []
    assert archives.extract(archive, destination, seen.append)
    assert (destination / name).read_bytes() == b'fixture'
    assert (destination / 'empty').is_dir()
    assert archive.exists()
    assert seen[-1] == 100
    assert not list(tmp_path.glob('.ludo-extract-*'))


@pytest.mark.parametrize('name', ['../escape', '/escape', 'C:/escape', r'..\escape',
                                 r'\\server\share', 'file:stream', 'NUL.txt', 'dir/file.',
                                 'CONIN$.txt', 'CONOUT$', 'COM\u00b9.txt', 'LPT\u00b2',
                                 'NUL .txt', 'COM1 .bin',
                                 'dir/file?', 'dir/file*', 'dir/file|', 'dir/file<',
                                 'dir/file>', 'dir/file"', 'dir/file\r\n'])
@pytest.mark.parametrize('extension', ['zip', '7z'])
def test_traversal_is_rejected_before_writes(tmp_path, name, extension, monkeypatch):
    archive = tmp_path / f'bad.{extension}'
    if extension == 'zip':
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('safe', b'safe')
            z.writestr(name, b'bad')
    else:
        with py7zr.SevenZipFile(archive, 'w') as z:
            z.writestr(b'safe', 'safe')
            with monkeypatch.context() as patch:
                patch.setattr(py7zr.py7zr, 'check_archive_path', lambda name: True)
                z.writestr(b'bad', name)
    with pytest.raises(ValueError):
        archives.extract(archive, tmp_path / 'output')
    assert not (tmp_path / 'output').exists()
    assert not (tmp_path / 'escape').exists()
    assert archive.exists()


def test_links_duplicates_and_destination_symlinks(tmp_path):
    archive = tmp_path / 'link.zip'
    with zipfile.ZipFile(archive, 'w') as z:
        entry = zipfile.ZipInfo('link')
        entry.create_system = 3
        entry.external_attr = (stat.S_IFLNK | 0o777) << 16
        z.writestr(entry, '../outside')
    with pytest.raises(ValueError):
        archives.extract(archive, tmp_path / 'output')
    # Windows unprivileged accounts may not be allowed to create symlinks.
    if os.name != 'nt':
        outside = tmp_path / 'outside'
        outside.mkdir()
        dest = tmp_path / 'destination'
        dest.symlink_to(outside, target_is_directory=True)
        with pytest.raises(ValueError, match='symlink'):
            archives.extract(archive, dest)
        assert not list(outside.iterdir())


def test_zip_null_filename_is_not_silently_truncated(tmp_path):
    archive = tmp_path / 'nul.zip'
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr('safeXbad', b'fixture')
    archive.write_bytes(archive.read_bytes().replace(b'safeXbad', b'safe\0bad'))
    with pytest.raises(ValueError, match='Unsafe'):
        archives.extract(archive, tmp_path / 'output')
    assert not (tmp_path / 'output').exists()
    assert archive.exists()
    assert not list(tmp_path.glob('.ludo-extract-*'))


@pytest.mark.parametrize('extension', ['zip', '7z'])
@pytest.mark.parametrize('names', [('File', 'file'), ('Dir/one', 'dir/two'),
                                 ('file', 'file/child'),
                                 ('Pok\u00e9mon', 'Poke\u0301mon')])
def test_conflicting_archive_names_leave_destination_untouched(tmp_path, extension, names):
    archive = tmp_path / f'conflict.{extension}'
    if extension == 'zip':
        with zipfile.ZipFile(archive, 'w') as z:
            for name in names:
                z.writestr(name, b'fixture')
    else:
        with py7zr.SevenZipFile(archive, 'w') as z:
            for name in names:
                z.writestr(b'fixture', name)
    destination = tmp_path / 'output'
    destination.mkdir()
    (destination / 'old').write_bytes(b'original')
    with pytest.raises(ValueError):
        archives.extract(archive, destination)
    assert [p.name for p in destination.iterdir()] == ['old']
    assert (destination / 'old').read_bytes() == b'original'
    assert archive.exists()
    assert not list(tmp_path.glob('.ludo-extract-*'))


def test_cancel_and_failed_commit_restore_existing_files(tmp_path, monkeypatch):
    archive = tmp_path / 'fixture.zip'
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr('existing', b'new')
        z.writestr('nested/new', b'new')
    destination = tmp_path / 'output'
    destination.mkdir()
    (destination / 'existing').write_bytes(b'old')
    for mode in ('cancel', 'failed-write'):
        with monkeypatch.context() as patch:
            if mode == 'failed-write':
                replace = archives.os.replace
                def fail(source, target):
                    if Path(target).name == 'new':
                        raise OSError('simulated failed write')
                    return replace(source, target)
                patch.setattr(archives.os, 'replace', fail)
                with pytest.raises(OSError, match='failed write'):
                    archives.extract(archive, destination)
            else:
                with pytest.raises(archives.ArchiveCancelled):
                    archives.extract(archive, destination, lambda pct: pct != 100)
        assert (destination / 'existing').read_bytes() == b'old'
        assert sorted(p.name for p in destination.iterdir()) == ['existing']
        assert not list(tmp_path.glob('.ludo-extract-*'))


def test_zip_cancel_during_stream_preserves_archive(tmp_path):
    archive = tmp_path / 'large.zip'
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr('large', b'x' * (3 << 20))
    with pytest.raises(archives.ArchiveCancelled):
        archives.extract(archive, tmp_path / 'output', lambda pct: pct == 0)
    assert archive.exists()
    assert not (tmp_path / 'output').exists()
    assert not list(tmp_path.glob('.ludo-extract-*'))


def test_failed_rollback_retains_original_backup(tmp_path, monkeypatch):
    archive = tmp_path / 'fixture.zip'
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr('existing', b'new')
        z.writestr('new', b'new')
    destination = tmp_path / 'output'
    destination.mkdir()
    (destination / 'existing').write_bytes(b'original')
    replace = archives.os.replace
    def fail(source, target):
        if Path(target) == destination / 'existing':
            raise OSError('simulated locked destination')
        return replace(source, target)
    monkeypatch.setattr(archives.os, 'replace', fail)
    with pytest.raises(archives.ArchiveRecoveryError, match='backups are retained'):
        archives.extract(archive, destination)
    recovery = next(tmp_path.glob('.ludo-extract-*'))
    assert (recovery / 'backup/existing').read_bytes() == b'original'
    assert archive.exists()


def test_7z_cancellation_reaps_worker(tmp_path, monkeypatch):
    archive = tmp_path / 'large.7z'
    with py7zr.SevenZipFile(archive, 'w') as z:
        z.writestr(b'fixture', 'file')
    # Deterministically cancel a live child, not a race against a tiny fixture.
    original = subprocess.Popen
    workers = []
    def slow_worker(*args, **kwargs):
        proc = original([sys.executable, '-c', 'import time; time.sleep(30)'], **kwargs)
        workers.append(proc)
        return proc
    monkeypatch.setattr(archives.subprocess, 'Popen', slow_worker)
    with pytest.raises(archives.ArchiveCancelled):
        archives.extract(archive, tmp_path / 'output', cancelled=lambda: bool(workers))
    assert workers
    assert workers[0].poll() is not None
    assert not (tmp_path / 'output').exists()
    assert not list(tmp_path.glob('.ludo-extract-*'))


def test_missing_7z_reports_required_packaged_dependency(tmp_path, monkeypatch, caplog):
    from romm_sync_engine import sync_core
    archive = tmp_path / 'fixture.7z'
    archive.write_bytes(b'fixture')
    monkeypatch.setitem(sys.modules, 'py7zr', None)
    assert not sync_core._extract_archive(archive, tmp_path / 'output')
    assert 'reinstall Ludo with bundled py7zr' in caplog.text
    assert archive.exists()
    assert not (tmp_path / 'output').exists()


def test_windows_junction_destination_is_rejected(tmp_path, monkeypatch):
    destination = tmp_path / 'output'
    # Python 3.11 has no Path.is_junction(); Windows exposes the reparse bit.
    lstat = Path.lstat
    def junction(path):
        if path == destination:
            return types.SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x410)
        return lstat(path)
    monkeypatch.setattr(Path, 'lstat', junction)
    with pytest.raises(ValueError, match='symlink'):
        archives.extract(tmp_path / 'fixture.zip', destination)


def test_destination_junction_is_rechecked_after_decompression(tmp_path, monkeypatch):
    archive = tmp_path / 'fixture.zip'
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr('file', b'new')
    destination = tmp_path / 'output'
    destination.mkdir()
    changed = False
    original = Path.lstat
    def junction(path):
        if changed and path == destination:
            return types.SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x410)
        return original(path)
    def progress(percent):
        nonlocal changed
        if percent == 99:
            changed = True
    monkeypatch.setattr(Path, 'lstat', junction)
    with pytest.raises(ValueError, match='symlink'):
        archives.extract(archive, destination, progress)
    assert not list(destination.iterdir())
    assert archive.exists()
    assert not list(tmp_path.glob('.ludo-extract-*'))


def test_7z_links_are_checked_without_new_fileinfo_fields(tmp_path, monkeypatch):
    archive = tmp_path / 'link.7z'
    archive.write_bytes(b'fixture')
    reader = MagicMock()
    reader.__enter__.return_value = reader
    reader.list.return_value = [types.SimpleNamespace(filename='link', uncompressed=0)]
    reader.files = [types.SimpleNamespace(
        filename='link', is_symlink=True, is_junction=False, is_socket=False,
        is_directory=False)]
    monkeypatch.setattr(py7zr, 'SevenZipFile', lambda *args, **kwargs: reader)
    with pytest.raises(ValueError, match='Link'):
        archives.extract(archive, tmp_path / 'output')
    assert not (tmp_path / 'output').exists()


def test_windows_sigil_absolute_bundle_and_actionable_missing(monkeypatch, caplog):
    lib = MagicMock()
    lib.sigil_version.return_value = b'fixture'
    monkeypatch.setattr(title_ids, 'os', types.SimpleNamespace(name='nt', environ={}))
    monkeypatch.setattr(title_ids.platform, 'machine', lambda: 'AMD64')
    loads = []
    def load(name):
        loads.append(name)
        return lib
    monkeypatch.setattr(title_ids.ctypes, 'CDLL', load)
    assert title_ids._Sigil().available
    assert len(loads) == 1
    assert Path(loads[0]).is_absolute()
    assert loads[0].endswith(str(Path('windows-x86_64') / 'sigil.dll'))
    def missing(name):
        raise OSError('missing')
    monkeypatch.setattr(title_ids.ctypes, 'CDLL', missing)
    assert not title_ids._Sigil().available
    assert 'reinstall Ludo' in caplog.text


def test_windows_nsz_stream_blocks_xcz_and_corrupt_cleanup(tmp_path, monkeypatch):
    fixture = Path(__file__).resolve().parents[2] / 'engine/tests/test_switch_nsz.py'
    spec = importlib.util.spec_from_file_location('nsz_fixtures', fixture)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(switch_nsz, '_use_wheels', lambda: True)
    monkeypatch.setattr(module, 'zstd_compress', lambda data: zstandard.ZstdCompressor().compress(data))
    assert switch_nsz.available()
    for test in (module.test_nsz, module.test_xcz, module.test_corrupt):
        test(tmp_path)
    assert not module.FAILURES


def test_windows_aes_ctr_known_vector_and_nsz_cancellation(tmp_path, monkeypatch):
    monkeypatch.setattr(switch_nsz, '_use_wheels', lambda: True)
    # NIST SP 800-38A AES-128 CTR first block.
    assert switch_nsz._aes_ctr(
        bytes.fromhex('2b7e151628aed2a6abf7158809cf4f3c'),
        bytes.fromhex('f0f1f2f3f4f5f6f70000000000000000'),
        0xf8f9fafbfcfdfeff << 4,
        bytes.fromhex('6bc1bee22e409f96e93d7e117393172a')
    ).hex() == '874d6191b620e3261bef6864990db6ce'
    src = tmp_path / 'fixture.nsz'
    src.write_bytes(b'fixture')
    target = tmp_path / 'fixture.nsp'
    target.write_bytes(b'previous good output')
    def cancel(source, destination, progress):
        destination.write(b'partial')
        raise archives.ArchiveCancelled('cancel')
    monkeypatch.setattr(switch_nsz, '_nsz_to_nsp', cancel)
    with pytest.raises(archives.ArchiveCancelled):
        switch_nsz.decompress(src)
    assert src.read_bytes() == b'fixture'
    assert target.read_bytes() == b'previous good output'
    assert not (tmp_path / 'fixture.nsp.part').exists()
    assert not list(tmp_path.glob('.ludo-nsz-*'))


def test_nsz_concatenated_zstd_frames_are_not_silently_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(switch_nsz, '_use_wheels', lambda: True)
    compressor = zstandard.ZstdCompressor()
    first, second = compressor.compress(b'first'), compressor.compress(b'second')
    stream = switch_nsz._ZstdStream()
    try:
        assert stream.feed(first + second) == b'firstsecond'
        assert stream.frame_done
    finally:
        stream.close()
    stream = switch_nsz._ZstdStream()
    try:
        assert stream.feed(first) == b'first'
        assert stream.feed(second[:3]) == b''
        assert not stream.frame_done
        assert stream.feed(second[3:]) == b'second'
        assert stream.frame_done
    finally:
        stream.close()


def test_nsz_does_not_overwrite_another_partial_and_cancels_before_commit(tmp_path, monkeypatch):
    src = tmp_path / 'fixture.nsz'
    src.write_bytes(b'fixture')
    target = tmp_path / 'fixture.nsp'
    target.write_bytes(b'previous good output')
    other_partial = tmp_path / 'fixture.nsp.part'
    other_partial.write_bytes(b'another operation')
    def convert(source, destination, progress):
        destination.write(b'new output')
    monkeypatch.setattr(switch_nsz, '_nsz_to_nsp', convert)
    def cancel(percent):
        raise archives.ArchiveCancelled('cancel before commit')
    with pytest.raises(archives.ArchiveCancelled):
        switch_nsz.decompress(src, cancel)
    assert src.read_bytes() == b'fixture'
    assert target.read_bytes() == b'previous good output'
    assert other_partial.read_bytes() == b'another operation'
    assert not list(tmp_path.glob('.ludo-nsz-*'))


def test_7z_preserves_runtime_import_paths_without_relaunching_frozen_host(tmp_path, monkeypatch):
    source = tmp_path / 'source'
    source.write_bytes(b'fixture')
    archive = tmp_path / 'fixture.7z'
    with py7zr.SevenZipFile(archive, 'w') as z:
        z.write(source, 'nested/fixture.bin')
    # Frozen Decky is POSIX-only; Windows keeps the actual venv interpreter,
    # which lives in Scripts rather than directly under sys.prefix.
    if os.name != 'nt':
        monkeypatch.setattr(sys, 'executable', '/not-a-python-interpreter')
        monkeypatch.setattr(sys, 'frozen', True, raising=False)
    assert archives.extract(archive, tmp_path / 'output')
    assert (tmp_path / 'output/nested/fixture.bin').read_bytes() == b'fixture'
    assert not list(tmp_path.glob('.ludo-extract-*'))


def test_7z_worker_uses_parent_interpreter_and_text_arguments(tmp_path, monkeypatch):
    archive = tmp_path / 'Pok\u00e9mon fixture.7z'
    with py7zr.SevenZipFile(archive, 'w') as z:
        z.writestr(b'fixture', 'file')
    interpreter = sys.executable
    original = subprocess.Popen
    commands = []
    monkeypatch.setattr(sys, 'frozen', False, raising=False)

    def worker(command, **kwargs):
        commands.append(command)
        assert command[0] == interpreter
        assert all(isinstance(arg, str) for arg in command)
        assert kwargs['env']['PYTHONPATH'].split(os.pathsep) == [
            str(Path(archives.__file__).resolve().parent.parent), *sys.path]
        return original(command, **kwargs)

    monkeypatch.setattr(archives.subprocess, 'Popen', worker)
    assert archives.extract(archive, tmp_path / 'output')
    assert len(commands) == 1
    assert (tmp_path / 'output/file').read_bytes() == b'fixture'
    assert not list(tmp_path.glob('.ludo-extract-*'))


def test_7z_worker_uses_the_same_engine_package_as_its_parent(tmp_path, monkeypatch):
    shadow = tmp_path / 'shadow/romm_sync_engine'
    shadow.mkdir(parents=True)
    (shadow / '__init__.py').write_text('', encoding='utf-8')
    (shadow / 'archives.py').write_text(
        'raise RuntimeError("foreign engine package")', encoding='utf-8')
    monkeypatch.syspath_prepend(str(shadow.parent))
    archive = tmp_path / 'fixture.7z'
    with py7zr.SevenZipFile(archive, 'w') as z:
        z.writestr(b'fixture', 'file')
    assert archives.extract(archive, tmp_path / 'output')
    assert (tmp_path / 'output/file').read_bytes() == b'fixture'
    assert not list(tmp_path.glob('.ludo-extract-*'))


def test_7z_unreadable_metadata_is_accessible_and_cleaned_up(tmp_path):
    directory = tmp_path / 'empty'
    directory.mkdir()
    archive = tmp_path / 'fixture.7z'
    with py7zr.SevenZipFile(archive, 'w') as z:
        z.write(directory, 'nested')
        z.writestr(b'fixture', 'nested/file')
        for entry in z.header.files_info.files:
            is_dir = entry['filename'] == 'nested'
            entry['attributes'] = 0x8000 | ((stat.S_IFDIR if is_dir else stat.S_IFREG) << 16)
            if is_dir:
                entry['attributes'] |= 0x10
    assert archives.extract(archive, tmp_path / 'output')
    assert (tmp_path / 'output/nested/file').read_bytes() == b'fixture'
    assert not list(tmp_path.glob('.ludo-extract-*'))


def test_cleanup_preserves_permissions_of_original_hardlinked_files(tmp_path):
    destination = tmp_path / 'output'
    destination.mkdir()
    original = destination / 'existing'
    original.write_bytes(b'original')
    original.chmod(0o400 if os.name == 'posix' else 0o600)
    other_link = tmp_path / 'other-link'
    os.link(original, other_link)
    mode = other_link.stat().st_mode
    archive = tmp_path / 'fixture.zip'
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr('existing', b'replacement')
    assert archives.extract(archive, destination)
    assert (destination / 'existing').read_bytes() == b'replacement'
    assert other_link.read_bytes() == b'original'
    assert other_link.stat().st_mode == mode
    assert not list(tmp_path.glob('.ludo-extract-*'))
