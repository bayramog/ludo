"""Validated, staged archive extraction shared by both shells."""

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path, PurePosixPath


class ArchiveCancelled(Exception):
    pass


class ArchiveRecoveryError(Exception):
    pass


@contextmanager
def _staging(parent):
    folder = Path(tempfile.mkdtemp(prefix='.ludo-extract-', dir=parent))
    preserve = False
    try:
        yield folder
    except ArchiveRecoveryError:
        preserve = True
        raise
    finally:
        if not preserve:
            shutil.rmtree(folder)


def _is_link(path):
    """Include Windows junctions, even on Python 3.11 without is_junction()."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return (stat.S_ISLNK(info.st_mode) or
            bool(getattr(info, 'st_file_attributes', 0) & 0x400))


def _member_path(name):
    # Treat Windows separators/drive names as dangerous even on Linux.
    parts = PurePosixPath(name.replace('\\', '/')).parts
    if (not parts or name.startswith(('/', '\\')) or
            any(p in ('.', '..') or ':' in p or p.endswith((' ', '.')) or
                any(ord(c) < 32 for c in p) or
                re.match(r'(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)', p)
                for p in parts)):
        raise ValueError(f'Unsafe archive member: {name!r}')
    return Path(*parts)


def _validate(entries):
    seen = set()
    for name, is_link in entries:
        path = _member_path(name)
        key = path.as_posix().casefold()
        if is_link or key in seen:
            raise ValueError(f'Link or duplicate archive member: {name!r}')
        seen.add(key)


def extract(archive, destination, progress=None, cancelled=None, sevenzip=None):
    """Commit only complete output; roll back overwritten files on failure.

    7z runs in a child (CLI on Linux, packaged py7zr on Windows), so cancellation
    stops decompression rather than abandoning a thread still writing files.
    """
    archive = Path(archive).resolve()
    destination = Path(destination).absolute()
    if _is_link(destination):
        raise ValueError(f'Extraction destination is a symlink: {destination}')
    # Canonicalize the user's chosen parent (e.g. macOS /var -> /private/var).
    # Links *inside* that extraction root must still be rejected below.
    destination = destination.parent.resolve() / destination.name
    destination.parent.mkdir(parents=True, exist_ok=True)

    def emit(percent):
        if cancelled and cancelled():
            raise ArchiveCancelled('Archive extraction cancelled')
        if progress and progress(percent) is False:
            raise ArchiveCancelled('Archive extraction cancelled')

    emit(0)
    with _staging(destination.parent) as tmp:
        stage = Path(tmp) / 'output'
        backup = Path(tmp) / 'backup'
        stage.mkdir()
        if archive.suffix.lower() == '.zip':
            with zipfile.ZipFile(archive) as z:
                members = z.infolist()
                _validate((m.filename, stat.S_ISLNK(m.external_attr >> 16)) for m in members)
                total = sum(m.file_size for m in members) or 1
                done = 0
                for member in members:
                    target = stage / _member_path(member.filename)
                    if member.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(member) as src, target.open('xb') as dst:
                        while chunk := src.read(1 << 20):
                            dst.write(chunk)
                            done += len(chunk)
                            emit(min(99, done * 100 // total))
        elif archive.suffix.lower() == '.7z':
            import py7zr
            with py7zr.SevenZipFile(archive) as z:
                members = z.list()
                # FileInfo gained link fields recently; ArchiveFile retains
                # them on older Linux/Decky wheels too.
                _validate((m.filename, m.is_symlink or m.is_junction or m.is_socket)
                          for m in z.files)
                total = sum(m.uncompressed for m in members) or 1
            command = ([sevenzip, 'x', '-y', '-bso0', f'-o{stage}', str(archive)]
                       if sevenzip else
                       [sys.executable, '-m', 'romm_sync_engine.archives',
                        str(archive), str(stage)])
            with tempfile.TemporaryFile() as errors:
                proc = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=errors)
                try:
                    while True:
                        done = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file())
                        emit(min(98, done * 100 // total))
                        try:
                            code = proc.wait(timeout=0.1)
                            break
                        except subprocess.TimeoutExpired:
                            continue
                finally:
                    if proc.poll() is None:
                        proc.terminate()
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                            proc.wait()
                if code:
                    errors.seek(0)
                    raise ValueError(f'7z extraction failed ({code}): '
                                     f'{errors.read(4096).decode("utf-8", "replace")}')
        else:
            raise ValueError(f'Unsupported archive format: {archive.suffix}')

        files = []
        directories = [destination]
        for path in stage.rglob('*'):
            if _is_link(path) or not (path.is_file() or path.is_dir()):
                raise ValueError(f'Unsafe extracted file: {path.name}')
            target = destination / path.relative_to(stage)
            # Check every existing ancestor before committing (including the root).
            for ancestor in (target, *target.parents):
                if _is_link(ancestor):
                    raise ValueError(f'Extraction destination is a symlink: {ancestor}')
                if ancestor == destination:
                    break
            if path.is_file():
                files.append((path, target))
                directories.extend(p for p in target.parents
                                   if p == destination or destination in p.parents)
            else:
                directories.append(target)
        emit(99)
        made = []
        moved = []
        try:
            for directory in sorted(set(directories), key=lambda p: len(p.parts)):
                if not directory.exists():
                    directory.mkdir()
                    made.append(directory)
            for source, target in files:
                emit(99)
                saved = None
                if target.exists():
                    if not target.is_file():
                        raise ValueError(f'Archive file conflicts with directory: {target}')
                    saved = backup / target.relative_to(destination)
                    saved.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(target, saved)
                moved.append((target, saved))
                os.replace(source, target)
            emit(100)
        except BaseException:
            try:
                for target, saved in reversed(moved):
                    target.unlink(missing_ok=True)
                    if saved:
                        os.replace(saved, target)
                for directory in reversed(made):
                    directory.rmdir()
            except OSError as exc:
                raise ArchiveRecoveryError(
                    f'Extraction rollback failed: {exc}. Original-file backups '
                    f'are retained at {backup}; restore them before retrying.') from exc
            raise
    return True


if __name__ == '__main__':
    import py7zr
    with py7zr.SevenZipFile(sys.argv[1]) as archive:
        archive.extractall(path=sys.argv[2])
