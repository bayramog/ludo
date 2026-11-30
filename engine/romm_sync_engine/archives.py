"""Validated, staged archive extraction shared by both shells."""

import multiprocessing
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback
import unicodedata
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
            _make_stage_readable(folder, cleanup=True)
            shutil.rmtree(folder)


def _is_link(path):
    """Include Windows junctions, even on Python 3.11 without is_junction()."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return (stat.S_ISLNK(info.st_mode) or
            bool(getattr(info, 'st_file_attributes', 0) & 0x400))


def _make_stage_readable(folder, cleanup=False):
    # 7z can store mode 000, including py7zr 1.1.0's in-memory fixtures.
    # Normalize owner access without following links or granting file execute access.
    pending = [folder]
    while pending:
        for path in pending.pop().iterdir():
            if _is_link(path):
                continue
            mode = path.stat().st_mode
            if stat.S_ISDIR(mode):
                path.chmod(stat.S_IMODE(mode) | stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
                pending.append(path)
            elif stat.S_ISREG(mode) and (not cleanup or os.name == 'nt'):
                # POSIX unlink needs no file permission change; backups may
                # share an inode with an original outside this transaction.
                path.chmod(stat.S_IMODE(mode) | stat.S_IRUSR |
                           (stat.S_IWUSR if cleanup else 0))


def _member_path(name):
    # Treat Windows separators/drive names as dangerous even on Linux.
    parts = PurePosixPath(name.replace('\\', '/')).parts
    if (not parts or name.startswith(('/', '\\')) or
            any(p in ('.', '..') or ':' in p or p.endswith((' ', '.')) or
                any(ord(c) < 32 or c in '<>"|?*' for c in p) or
                re.match(r'(?i)^(con|prn|aux|nul|conin\$|conout\$|'
                         r'com[1-9\u00b9\u00b2\u00b3]|lpt[1-9\u00b9\u00b2\u00b3]) *(?:\.|$)', p)
                for p in parts)):
        raise ValueError(f'Unsafe archive member: {name!r}')
    return Path(*parts)


def _validate(entries):
    seen = {}
    explicit = set()
    files = set()
    for name, is_link, is_dir in entries:
        path = _member_path(name)
        key = unicodedata.normalize('NFC', path.as_posix()).casefold()
        if is_link or key in explicit:
            raise ValueError(f'Link or duplicate archive member: {name!r}')
        explicit.add(key)
        for part in (*reversed(path.parents[:-1]), path):
            part_key = unicodedata.normalize('NFC', part.as_posix()).casefold()
            directory = part != path or is_dir
            value = (part.as_posix(), directory)
            if part_key in seen and seen[part_key] != value:
                raise ValueError(f'Conflicting archive member: {name!r}')
            seen[part_key] = value
        if not is_dir:
            files.add(path.as_posix())
    return files, {name for name, directory in seen.values() if directory}


def _python_7z(archive, stage, errors):
    try:
        import py7zr
        with py7zr.SevenZipFile(archive) as reader:
            _validate((m.filename, m.is_symlink or m.is_junction or m.is_socket,
                       m.is_directory) for m in reader.files)
            # py7zr applies directory modes before child timestamps. Keep
            # staged parents traversable even when the archive stores mode 000.
            for entry in reader.header.files_info.files:
                attributes = entry.get('attributes')
                if attributes is not None and attributes & 0x8000:  # Unix-extension flag.
                    mode = (attributes >> 16) | stat.S_IRUSR
                    if attributes & 0x10:
                        mode |= stat.S_IRWXU
                    entry['attributes'] = (attributes & 0xffff) | (mode << 16)
            reader.extractall(path=stage)
    except BaseException:
        with open(errors, 'w', encoding='utf-8') as output:
            traceback.print_exc(file=output)
        raise


def _run_7z(archive, stage, total, sevenzip, emit, errors):
    if sevenzip and os.name != 'posix':
        raise ValueError('Windows extraction requires packaged py7zr, not a 7z CLI')
    forked = not sevenzip and getattr(sys, 'frozen', False)
    error_path = stage.parent / 'worker-error.txt'
    if not forked:
        command = ([sevenzip, 'x', '-y', '-bso0', f'-o{stage}', '--', str(archive)]
                   if sevenzip else
                   [sys.executable, '-c',
                    'import sys; from romm_sync_engine.archives import _python_7z; '
                    '_python_7z(*sys.argv[1:])', str(archive), str(stage), str(error_path)])
        env = os.environ.copy()
        env['PYTHONPATH'] = os.pathsep.join(
            [str(Path(__file__).resolve().parent.parent), *sys.path])
        proc = subprocess.Popen(
            command, env=env, stdout=subprocess.DEVNULL, stderr=errors,
            start_new_session=os.name == 'posix')
        poll = proc.poll
    else:
        if os.name != 'posix':
            raise ValueError('Frozen Windows hosts need an explicit Python extraction runtime')
        # Decky's frozen loader is not a Python CLI. Fork keeps its vendored
        # modules; normal interpreters exec a fresh process to avoid fork locks.
        context = multiprocessing.get_context('fork')
        proc = context.Process(target=_python_7z, args=(archive, stage, error_path))
        proc.start()
        poll = lambda: proc.exitcode
    try:
        while poll() is None:
            done = 0
            for path in stage.rglob('*'):
                try:
                    if not _is_link(path) and path.is_file():
                        done += path.stat().st_size
                except FileNotFoundError:
                    continue  # Extractors may rename temporary files.
            emit(min(98, done * 100 // total))
            time.sleep(0.1)
        code = poll()
    finally:
        if not forked:
            if os.name == 'posix':
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            elif proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        else:
            if proc.is_alive():
                proc.terminate()
            proc.join(timeout=5)
            if proc.is_alive():
                proc.kill()
                proc.join()
            proc.close()
    if code:
        if not forked:
            errors.seek(0)
            detail = errors.read(4096).decode('utf-8', 'replace')
        else:
            detail = error_path.read_text(encoding='utf-8') if error_path.exists() else ''
        raise ValueError(f'7z extraction failed ({code}): {detail}')


def _check_destination(target, destination):
    for ancestor in (target, *target.parents):
        if _is_link(ancestor):
            raise ValueError(f'Extraction destination is a symlink: {ancestor}')
        if ancestor == destination:
            break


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
                expected = _validate((m.orig_filename, stat.S_ISLNK(m.external_attr >> 16),
                                      m.is_dir()) for m in members)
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
                expected = _validate((m.filename, m.is_symlink or m.is_junction or m.is_socket,
                                      m.is_directory) for m in z.files)
                total = sum(m.uncompressed for m in members) or 1
            with tempfile.TemporaryFile() as errors:
                _run_7z(archive, stage, total, sevenzip, emit, errors)
        else:
            raise ValueError(f'Unsupported archive format: {archive.suffix}')

        _make_stage_readable(stage)
        files = []
        directories = [destination]
        actual_files = set()
        actual_directories = set()
        for path in stage.rglob('*'):
            if _is_link(path) or not (path.is_file() or path.is_dir()):
                raise ValueError(f'Unsafe extracted file: {path.name}')
            target = destination / path.relative_to(stage)
            _check_destination(target, destination)
            if path.is_file():
                actual_files.add(path.relative_to(stage).as_posix())
                files.append((path, target))
                directories.extend(p for p in target.parents
                                   if p == destination or destination in p.parents)
            else:
                actual_directories.add(path.relative_to(stage).as_posix())
                directories.append(target)
        if (actual_files, actual_directories) != expected:
            raise ValueError('Extracted files do not match the validated archive members')
        emit(99)
        made = []
        moved = []
        try:
            for directory in sorted(set(directories), key=lambda p: len(p.parts)):
                _check_destination(directory, destination)
                if not directory.exists():
                    directory.mkdir()
                    made.append(directory)
            for source, target in files:
                emit(99)
                _check_destination(target, destination)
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
                    _check_destination(target, destination)
                    target.unlink(missing_ok=True)
                    if saved:
                        os.replace(saved, target)
                for directory in reversed(made):
                    directory.rmdir()
            except (OSError, ValueError) as exc:
                raise ArchiveRecoveryError(
                    f'Extraction rollback failed: {exc}. Original-file backups '
                    f'are retained at {backup}; restore them before retrying.') from exc
            raise
    return True
