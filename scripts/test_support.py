"""Shared, stdlib-only execution and evidence for fixture-only test suites."""
from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'scripts' / 'test-platforms.json'
OUTPUT_LIMIT = 64 * 1024
REPORT_LIMIT = 256 * 1024
# Exact first token of a one-line probe record, never matched as a substring
# of an arbitrary skip reason. Emitted by engine/tests/link_support.py only
# after a real WinError 1314 on file-symlink creation.
LINK_PROBE_SKIP_MARKER = 'LUDO_LINK_PROBE_WINERROR_1314'
_LINK_PROBE_SKIP_LINE = re.compile(
    rf'^{re.escape(LINK_PROBE_SKIP_MARKER)} ([A-Za-z_][A-Za-z0-9_.]*)$')


def select_tests(suite, patterns=(), native=False, *, root=ROOT, manifest=MANIFEST):
    """Account for every test file, including new and accidentally deleted files."""
    folder = root / suite / 'tests'
    actual = {p.relative_to(folder).as_posix() for p in folder.rglob('test_*.py')}
    spec = json.loads(manifest.read_text(encoding='utf-8'))[suite]
    portable = spec['portable']
    excluded = spec['windows_exclusions']
    macos_excluded = spec.get('macos_exclusions', {})
    classified = set(portable) | set(excluded)
    if len(portable) != len(set(portable)) or set(portable) & set(excluded):
        raise ValueError(f'{suite}: duplicate test classification')
    if actual != classified:
        raise ValueError(f'{suite}: unclassified={sorted(actual - classified)}; '
                         f'missing={sorted(classified - actual)}')
    if set(macos_excluded) - classified:
        raise ValueError(f'{suite}: unclassified macOS exclusions')
    for name, why in [*excluded.items(), *macos_excluded.items()]:
        if not why.get('reason') or not re.fullmatch(
                r'https://github.com/bayramog/ludo/issues/[1-9][0-9]*', why.get('issue', '')):
            raise ValueError(f'{name}: exclusion needs a reason and a fork issue')
    matching = sorted(n for n in actual if not patterns or any(p in n for p in patterns))
    if not matching:
        raise ValueError(f'No test files matched: {list(patterns)}')
    platform_excluded = (excluded if sys.platform == 'win32' else
                         macos_excluded if sys.platform == 'darwin' else {})
    omitted = {n: platform_excluded[n] for n in matching
               if native and n in platform_excluded}
    selected = [folder / n for n in matching if n not in omitted]
    for name, why in omitted.items():
        print(f'EXCLUDED {suite}/{name}: {why["reason"]} ({why["issue"]})', flush=True)
    if not selected:
        raise ValueError('Selection contains no runnable test files')
    return selected, omitted


def fixture_environment(profile: Path, *, root=ROOT):
    # Do not pass account tokens, application overrides, proxy credentials or a
    # different checkout's PYTHONPATH into tests. Keep OS/interpreter essentials.
    allowed = {'PATH', 'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATHEXT',
               'SYSTEMDRIVE', 'PROCESSOR_ARCHITECTURE', 'NUMBER_OF_PROCESSORS',
               'LD_LIBRARY_PATH', 'DYLD_LIBRARY_PATH', 'LANG', 'LC_ALL',
               'USER', 'LOGNAME', 'USERNAME'}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    for directory in ('home', 'local', 'roaming', 'tmp'):
        (profile / directory).mkdir(parents=True, exist_ok=True)
    env.update(HOME=str(profile / 'home'), USERPROFILE=str(profile / 'home'),
               LOCALAPPDATA=str(profile / 'local'), APPDATA=str(profile / 'roaming'),
               TMPDIR=str(profile / 'tmp'), TMP=str(profile / 'tmp'), TEMP=str(profile / 'tmp'),
               XDG_CONFIG_HOME=str(profile / 'home' / '.config'),
               XDG_CACHE_HOME=str(profile / 'home' / '.cache'),
               XDG_DATA_HOME=str(profile / 'home' / '.local' / 'share'),
               PYTHONPATH=os.pathsep.join(str(root / p) for p in ('engine', 'app', 'scripts')),
               PYTHONUTF8='1', PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1',
               PYTHONDONTWRITEBYTECODE='1', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    return env


def engine_evidence(output):
    """Existing harnesses report checks, unittest cases, or a completion marker.

    These are separate counters, not an invented sum of assertions. A silent
    no-op (including a pytest-only module run as a script) must fail the gate.
    """
    output = output.replace('\r\n', '\n').replace('\r', '\n')
    cases = re.findall(r'^Ran (\d+) tests? in ', output, re.M)
    return {
        'unittest_cases': sum(map(int, cases)),
        'ok_lines': len(re.findall(r'^ok(?:\s|$)', output, re.M)),
        'completion_markers': len(re.findall(
            r'^all independent Switch key sync checks passed$', output, re.M)),
        'skipped': (sum(map(int, re.findall(r'(?:OK|FAILED) \([^\n]*skipped=(\d+)', output)))
                    + len(re.findall(r'^(?:skip|SKIP)(?:\s|$)', output, re.M))),
    }


def scan_engine_output(stream):
    """Count the whole stream without retaining huge fixture byte dumps."""
    counts = dict.fromkeys(engine_evidence('').keys(), 0)
    explicit_failure = False
    allowed_skips = []
    stream.seek(0)
    start_of_line = True
    while chunk := stream.readline(OUTPUT_LIMIT):
        if start_of_line:
            text = chunk.decode('utf-8', errors='replace')
            for key, value in engine_evidence(text).items():
                counts[key] += value
            explicit_failure |= bool(re.match(r'^(?:FAIL|FAILED)(?:\s|\(|$)', text))
            line = text.splitlines()[0] if text else ''
            if match := _LINK_PROBE_SKIP_LINE.fullmatch(line):
                allowed_skips.append(match.group(1))
        start_of_line = chunk.endswith(b'\n')
    return counts, explicit_failure, allowed_skips


def configure_output():
    # Hosted Windows pipes can default to a legacy code page even though the
    # child ran in UTF-8. Diagnostics must not abort the remainder of the suite.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')


class WindowsJob:
    """Owned test tree; wait for termination before deleting locked fixtures."""

    def __init__(self, name=None):
        import ctypes
        from ctypes import wintypes as W

        class BasicLimits(ctypes.Structure):
            _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64),
                        ('flags', W.DWORD), ('min_working_set', ctypes.c_size_t),
                        ('max_working_set', ctypes.c_size_t), ('active_processes', W.DWORD),
                        ('affinity', ctypes.c_size_t), ('priority', W.DWORD),
                        ('scheduling', W.DWORD)]

        class IOCounters(ctypes.Structure):
            _fields_ = [(field, ctypes.c_uint64) for field in
                        ('read_ops', 'write_ops', 'other_ops', 'read_bytes', 'write_bytes', 'other_bytes')]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [('basic', BasicLimits), ('io', IOCounters),
                        ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                        ('peak_process_memory', ctypes.c_size_t), ('peak_job_memory', ctypes.c_size_t)]

        class Accounting(ctypes.Structure):
            _fields_ = [(field, ctypes.c_int64) for field in
                        ('user_time', 'kernel_time', 'period_user_time', 'period_kernel_time')] + [
                            (field, W.DWORD) for field in
                            ('page_faults', 'total_processes', 'active_processes', 'terminated_processes')]

        self.ctypes, self.accounting = ctypes, Accounting
        self.dword = W.DWORD
        self.kernel = kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, W.LPCWSTR]
        kernel.CreateJobObjectW.restype = W.HANDLE
        kernel.OpenJobObjectW.argtypes = [W.DWORD, W.BOOL, W.LPCWSTR]
        kernel.OpenJobObjectW.restype = W.HANDLE
        kernel.SetInformationJobObject.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]
        kernel.SetInformationJobObject.restype = W.BOOL
        kernel.GetCurrentProcess.argtypes = []
        kernel.GetCurrentProcess.restype = W.HANDLE
        kernel.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
        kernel.AssignProcessToJobObject.restype = W.BOOL
        kernel.TerminateJobObject.argtypes = [W.HANDLE, W.UINT]
        kernel.TerminateJobObject.restype = W.BOOL
        kernel.QueryInformationJobObject.argtypes = [
            W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD, ctypes.c_void_p]
        kernel.QueryInformationJobObject.restype = W.BOOL
        kernel.CloseHandle.argtypes = [W.HANDLE]
        kernel.CloseHandle.restype = W.BOOL
        kernel.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
        kernel.OpenProcess.restype = W.HANDLE
        kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
        kernel.WaitForSingleObject.restype = W.DWORD
        self.name = name or f'Local\\ludo-tests-{uuid.uuid4().hex}'
        self.handle = (kernel.OpenJobObjectW(1, False, name) if name else
                       kernel.CreateJobObjectW(None, self.name))
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        if name is None:
            limits = ExtendedLimits()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not kernel.SetInformationJobObject(
                    self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
                error = ctypes.WinError(ctypes.get_last_error())
                self.close()
                raise error

    def join(self):
        if not self.kernel.AssignProcessToJobObject(self.handle, self.kernel.GetCurrentProcess()):
            raise self.ctypes.WinError(self.ctypes.get_last_error())

    def terminate(self):
        handles = self.process_handles()
        try:
            if not self.kernel.TerminateJobObject(self.handle, 1):
                raise self.ctypes.WinError(self.ctypes.get_last_error())
            deadline = time.monotonic() + 10
            # Job accounting can reach zero before asynchronous termination has
            # released process resources. Wait on the processes themselves too.
            for handle in handles:
                remaining = max(0, int((deadline - time.monotonic()) * 1000))
                status = self.kernel.WaitForSingleObject(handle, remaining)
                if status == 258:
                    raise TimeoutError('Owned Windows test processes did not terminate')
                if status != 0:
                    raise self.ctypes.WinError(self.ctypes.get_last_error())
            while True:
                accounting = self.accounting()
                if not self.kernel.QueryInformationJobObject(
                        self.handle, 1, self.ctypes.byref(accounting),
                        self.ctypes.sizeof(accounting), None):
                    raise self.ctypes.WinError(self.ctypes.get_last_error())
                if accounting.active_processes == 0:
                    return
                if time.monotonic() >= deadline:
                    raise TimeoutError('Owned Windows test processes did not terminate')
                time.sleep(0.01)
        finally:
            for handle in handles:
                if not self.kernel.CloseHandle(handle):
                    raise self.ctypes.WinError(self.ctypes.get_last_error())

    def process_handles(self):
        ctypes = self.ctypes
        capacity = 64
        while True:
            class ProcessList(ctypes.Structure):
                _fields_ = [('assigned', self.dword), ('count', self.dword),
                            ('pids', ctypes.c_size_t * capacity)]

            processes = ProcessList()
            if self.kernel.QueryInformationJobObject(
                    self.handle, 3, ctypes.byref(processes), ctypes.sizeof(processes), None):
                break
            error = ctypes.get_last_error()
            if error != 234:  # ERROR_MORE_DATA
                raise ctypes.WinError(error)
            capacity = max(capacity * 2, processes.assigned)
        handles = []
        try:
            for pid in processes.pids[:processes.count]:
                handle = self.kernel.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE
                if not handle:
                    error = ctypes.get_last_error()
                    if error == 87:  # Process already exited (ERROR_INVALID_PARAMETER).
                        continue
                    raise ctypes.WinError(error)
                handles.append(handle)
        except BaseException:
            for handle in handles:
                self.kernel.CloseHandle(handle)
            raise
        return handles

    def close(self):
        if self.handle:
            if not self.kernel.CloseHandle(self.handle):
                raise self.ctypes.WinError(self.ctypes.get_last_error())
            self.handle = None


def windows_child(job_name, command, started):
    job = WindowsJob(job_name)
    # Join before spawning; if the runner has died, OpenJobObject fails instead
    # of recreating an orphaned job. The runner retains its handle through cleanup.
    job.join()
    job.close()
    child = subprocess.Popen(command)
    started.touch()
    raise SystemExit(child.wait())


def run_child(command, cwd, profile, *, kind='engine', timeout=300, junit=None,
              file_report=None, expected_files=()):
    configure_output()
    start = time.monotonic()
    result = {'status': 'failed', 'exit_code': None, 'failure': None}
    file_failure = None
    with tempfile.TemporaryFile() as stream:
        env = fixture_environment(profile)
        started = profile / 'process-started'
        started.unlink(missing_ok=True)
        child = job = None
        try:
            if os.name == 'nt':
                job = WindowsJob()
                # A venv redirector creates its own silent-breakaway job. Start
                # the wrapper directly, preserving CPython's venv identity.
                interpreter = sys.executable
                if sys.prefix != sys.base_prefix:
                    interpreter = sys._base_executable
                    env['__PYVENV_LAUNCHER__'] = sys.executable
                invocation = [interpreter, str(Path(__file__).resolve()),
                              job.name, str(started), *command]
            else:
                invocation = command
            child = subprocess.Popen(invocation, cwd=cwd, env=env, stdout=stream,
                                     stderr=subprocess.STDOUT, start_new_session=os.name != 'nt')
            result['exit_code'] = child.wait(timeout=timeout)
            if os.name == 'nt' and not started.exists():
                result['failure'] = 'spawn_error'
        except subprocess.TimeoutExpired:
            result['failure'] = 'timeout'
        except OSError:
            result['failure'] = 'spawn_error'
        finally:
            try:
                if job is not None:
                    job.terminate()
            finally:
                try:
                    if child is not None:
                        if os.name == 'nt':
                            if child.poll() is None:
                                child.kill()
                        else:
                            try:
                                os.killpg(child.pid, signal.SIGKILL)
                            except ProcessLookupError:
                                pass
                        child.wait()
                finally:
                    if job is not None:
                        job.close()
            started.unlink(missing_ok=True)
        if kind == 'engine':
            evidence, explicit_failure, allowed_skips = scan_engine_output(stream)
            result['allowed_skips'] = allowed_skips
        stream.seek(0, 2)
        result['output_bytes'] = size = stream.tell()
        stream.seek(max(0, size - OUTPUT_LIMIT))
        output = stream.read(OUTPUT_LIMIT).decode('utf-8', errors='replace')
    result['seconds'] = round(time.monotonic() - start, 3)
    if kind == 'engine':
        meaningful = any(evidence[k] for k in ('unittest_cases', 'ok_lines', 'completion_markers'))
        skipped = evidence['skipped']
        unexpected_skip = skipped != len(result['allowed_skips'])
    else:
        evidence = {'tests': 0, 'failures': 0, 'errors': 0, 'skipped': 0}
        result['failed_tests'] = []
        try:
            tree = ET.parse(junit).getroot()
            suites = [tree] if tree.tag == 'testsuite' else list(tree.iter('testsuite'))
            for suite in suites:
                for key in evidence:
                    evidence[key] += int(suite.get(key, '0'))
            for case in tree.iter('testcase'):
                outcome = next((tag for tag in ('failure', 'error', 'skipped')
                                if case.find(tag) is not None), None)
                if outcome and len(result['failed_tests']) < 30:
                    # Parameter IDs and failure bodies may contain fixture
                    # credentials. Keep only Python identifiers, never values.
                    name = case.get('name', '').split('[', 1)[0]
                    module = case.get('classname', '')
                    identifier = r'[A-Za-z_][A-Za-z_0-9.]*'
                    result['failed_tests'].append({
                        'test': name if re.fullmatch(identifier, name) else 'unknown',
                        'module': module if re.fullmatch(identifier, module) else 'unknown',
                        'outcome': outcome})
        except (OSError, ET.ParseError, ValueError, TypeError):
            result['failure'] = result['failure'] or 'missing_test_report'
        meaningful = evidence['tests'] > 0
        skipped = evidence['skipped']
        unexpected_skip = skipped != 0
        explicit_failure = evidence['failures'] + evidence['errors'] > 0
        if expected_files:
            result['file_evidence'] = {}
            try:
                raw = json.loads(Path(file_report).read_text(encoding='utf-8'))
                by_path = {os.path.normcase(str(Path(p).resolve())): counts
                           for p, counts in raw.items()}
                for file in expected_files:
                    name = file.relative_to(cwd / 'tests').as_posix()
                    counts = by_path.get(os.path.normcase(str(file.resolve())),
                                         {'collected': 0, 'executed': 0})
                    if set(counts) != {'collected', 'executed'} or any(
                            type(v) is not int or v < 0 for v in counts.values()):
                        raise ValueError('Invalid per-file evidence')
                    result['file_evidence'][name] = counts
                if any(c['collected'] == 0 or c['executed'] == 0
                       for c in result['file_evidence'].values()):
                    file_failure = 'zero_test_files'
            except (OSError, ValueError, TypeError, AttributeError):
                file_failure = 'missing_file_report'
    result['evidence'] = evidence
    if not result['failure']:
        if result['exit_code'] != 0 or explicit_failure:
            result['failure'] = 'test_failure'
        elif not meaningful:
            result['failure'] = 'zero_tests'
        elif unexpected_skip:
            result['failure'] = 'unexpected_skip'
        elif file_failure:
            result['failure'] = file_failure
        else:
            result['status'] = 'passed'
    # Traceback filenames can themselves contain fixture/account values.
    # Selected repository files and sanitized pytest identities suffice.
    if result['status'] != 'passed':
        print(output, end='' if output.endswith('\n') else '\n', flush=True)
    return result


def new_report(suite):
    try:
        sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                                      text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        sha = 'unknown'
    return {'schema': 1, 'suite': suite, 'commit': sha, 'os': platform.system(),
            'os_release': platform.release(), 'os_version': platform.version(),
            'machine': platform.machine(), 'python': platform.python_version(),
            'selected_files': 0, 'excluded': {}, 'allowed_skips': [], 'results': []}


def save_report(report, destination):
    if destination is None:
        return
    destination = Path(destination)
    # Fresh directory per invocation; never mix a previous failure with a pass
    # or accidentally upload existing user files.
    destination.mkdir(parents=True, exist_ok=False)
    payload = json.dumps(report, indent=2, ensure_ascii=True) + '\n'
    if len(payload.encode()) > REPORT_LIMIT:
        raise ValueError('Structured test evidence exceeds 256 KiB')
    (destination / 'summary.json').write_text(payload, encoding='utf-8')


def run_suite(suite, patterns=(), native=False, report_dir=None, timeout=300):
    configure_output()
    if report_dir is not None and Path(report_dir).exists():
        print('Configuration error: report directory already exists; choose a new directory',
              file=sys.stderr)
        return 2
    report = new_report(suite)
    report['selection_mode'] = 'native' if native else 'all'
    print(f'{suite}: {report["os"]} {report["os_version"]}; Python {report["python"]}; '
          f'interpreter={sys.executable}; commit={report["commit"]}', flush=True)
    try:
        files, report['excluded'] = select_tests(suite, patterns, native)
        report['selected_files'] = len(files)
        print(f'Selected {len(files)} {suite} files; excluded {len(report["excluded"])}', flush=True)
        # Separate process/profile for every engine script; backend retains its
        # normal single pytest collection so suite-level regressions are covered.
        groups = [[file] for file in files] if suite == 'engine' else [files]
        for group in groups:
            with tempfile.TemporaryDirectory(prefix='ludo-tests-') as temporary:
                profile = Path(temporary)
                junit = profile / 'junit.xml'
                file_report = profile / 'files.json'
                if suite == 'engine':
                    command = [sys.executable, str(group[0])]
                else:
                    command = [sys.executable, '-m', 'pytest', '-p', 'pytest_asyncio.plugin',
                               '-p', 'pytest_file_evidence', '-q', f'--junitxml={junit}',
                               f'--ludo-file-evidence={file_report}', *map(str, group)]
                result = run_child(command, ROOT / suite, profile, kind=suite,
                                   timeout=timeout, junit=junit, file_report=file_report,
                                   expected_files=group if suite == 'app' else ())
                result['files'] = [file.relative_to(ROOT / suite / 'tests').as_posix() for file in group]
                report['results'].append(result)
                print(f'{result["status"].upper()} {", ".join(result["files"])} '
                      f'{result["evidence"]} ({result["seconds"]}s)', flush=True)
                for name, counts in result.get('file_evidence', {}).items():
                    print(f'  {name}: {counts["collected"]} collected, '
                          f'{counts["executed"]} executed', flush=True)
        failures = sum(r['status'] != 'passed' for r in report['results'])
        report['allowed_skips'] = [
            {'file': result['files'][0], 'test': test_id,
             'reason': LINK_PROBE_SKIP_MARKER}
            for result in report['results']
            for test_id in result.get('allowed_skips', ())
        ]
        for item in report['allowed_skips']:
            print(f'ALLOWED_SKIP {suite}/{item["file"]}::{item["test"]}: '
                  f'{item["reason"]}', flush=True)
        extra = (f', {len(report["allowed_skips"])} allowed link-probe skips'
                 if report['allowed_skips'] else '')
        print(f'{suite}: {len(files)} files, {failures} failed groups, '
              f'{len(report["excluded"])} documented exclusions{extra}', flush=True)
        report['status'] = 'failed' if failures else 'passed'
        return 1 if failures else 0
    except (ValueError, OSError, KeyError) as error:
        print(f'Configuration error: {error}', file=sys.stderr)
        report['status'] = 'configuration_error'
        return 2
    finally:
        save_report(report, report_dir)


if __name__ == '__main__':
    windows_child(sys.argv[1], sys.argv[3:], Path(sys.argv[2]))
