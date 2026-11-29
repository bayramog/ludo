"""Execution contracts, using actual child processes and synthetic fixture repos."""
import json
import ctypes
import io
import os
from pathlib import Path
import subprocess
import shlex
import shutil
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_support import (ROOT, OUTPUT_LIMIT, REPORT_LIMIT, LINK_PROBE_SKIP_MARKER,
                          engine_evidence, fixture_environment, run_child, save_report,
                          select_tests, WindowsJob)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def child(self, source, **kwargs):
        script = self.root / 'fixture.py'
        script.write_text(source, encoding='utf-8')
        return run_child([sys.executable, str(script)], self.root,
                         self.root / 'profile', **kwargs)

    def inventory(self, portable=('test_one.py',), excluded=None):
        folder = self.root / 'engine' / 'tests'
        folder.mkdir(parents=True)
        for name in (*portable, *(excluded or {})):
            (folder / name).touch()
        manifest = self.root / 'platforms.json'
        manifest.write_text(json.dumps({'engine': {'portable': list(portable),
                                                  'windows_exclusions': excluded or {}}}))
        return manifest

    def test_interpreter_cwd_roots_and_credentials_are_isolated(self):
        with patch.dict(os.environ, {'ROMM_TOKEN': 'must-not-reach-child',
                                    'PYTHONPATH': '/wrong/checkout'}):
            result = self.child(f'''import os, sys
from pathlib import Path
assert Path.cwd() == Path({str(self.root)!r})
assert sys.executable == {sys.executable!r}
assert 'ROMM_TOKEN' not in os.environ
for key in ('HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'TMPDIR', 'TEMP', 'TMP'):
    assert Path(os.environ[key]).is_relative_to(Path({str(self.root / 'profile')!r}))
assert '/wrong/checkout' not in os.environ['PYTHONPATH']
print('ok isolated')
''')
        self.assertEqual(result['status'], 'passed')

    def test_empty_filter_fails_real_entrypoint(self):
        p = subprocess.run([sys.executable, str(ROOT / 'engine/tests/run.py'),
                            'does-not-exist-in-this-suite'], cwd=self.root,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('No test files matched', p.stderr)

    def test_silent_script_is_not_a_test(self):
        self.assertEqual(self.child('pass')['failure'], 'zero_tests')

    def test_large_success_output_does_not_hide_earlier_checks(self):
        result = self.child("print('ok assertion')\nprint('x' * 200000)")
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['evidence']['ok_lines'], 1)

    def test_failure_diagnostics_survive_legacy_windows_console_encoding(self):
        buffer = io.BytesIO()
        console = io.TextIOWrapper(buffer, encoding='cp1252')
        with patch('sys.stdout', console):
            result = self.child("print('game \U0001f3ae')\nraise SystemExit(1)")
        console.flush()
        self.assertIn('game \U0001f3ae', buffer.getvalue().decode('utf-8'))
        self.assertEqual(result['failure'], 'test_failure')
        console.detach()

    def test_windows_crlf_completion_marker(self):
        result = self.child("import sys\nsys.stdout.buffer.write(b'all independent Switch key sync checks passed\\r\\n')")
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['evidence']['completion_markers'], 1)

    def test_failed_unittest_summary_retains_skip_count(self):
        evidence = engine_evidence('Ran 2 tests in 0.1s\r\nFAILED (failures=1, skipped=1)\r\n')
        self.assertEqual(evidence['unittest_cases'], 2)
        self.assertEqual(evidence['skipped'], 1)

    def test_windows_job_waits_for_process_resources_and_closes_handles(self):
        class Accounting(ctypes.Structure):
            _fields_ = [('active_processes', ctypes.c_uint32)]

        for wait_status in (0, 258):
            with self.subTest(wait_status=wait_status):
                job = WindowsJob.__new__(WindowsJob)
                job.ctypes, job.accounting, job.handle = ctypes, Accounting, 42
                job.kernel = Mock()
                job.kernel.WaitForSingleObject.return_value = wait_status
                job.process_handles = Mock(return_value=[101, 102])
                if wait_status == 0:
                    job.terminate()
                    self.assertEqual(job.kernel.WaitForSingleObject.call_count, 2)
                    job.kernel.QueryInformationJobObject.assert_called_once()
                else:
                    with self.assertRaises(TimeoutError):
                        job.terminate()
                    job.kernel.QueryInformationJobObject.assert_not_called()
                self.assertEqual([call.args[0] for call in job.kernel.CloseHandle.call_args_list],
                                 [101, 102])

    def test_windows_wrapper_bypasses_redirector_but_preserves_venv_identity(self):
        def spawn(command, **kwargs):
            kwargs['stdout'].write(b'ok wrapper\n')
            (self.root / 'profile/process-started').touch()
            child = Mock()
            child.wait.return_value = 0
            child.poll.return_value = 0
            return child

        windows_os = types.SimpleNamespace(name='nt', environ=os.environ, pathsep=os.pathsep)
        with patch('test_support.os', windows_os), \
                patch('test_support.WindowsJob') as job, \
                patch('test_support.subprocess.Popen', side_effect=spawn) as popen, \
                patch('sys.prefix', '/selected-venv'), \
                patch('sys.base_prefix', '/selected-base'), \
                patch('sys._base_executable', '/selected-base/python.exe'):
            result = self.child("print('ok fixture')")
        self.assertEqual(result['status'], 'passed')
        invocation = popen.call_args.args[0]
        self.assertEqual(invocation[0], '/selected-base/python.exe')
        self.assertEqual(popen.call_args.kwargs['env']['__PYVENV_LAUNCHER__'], sys.executable)
        self.assertEqual(invocation[-2:], [sys.executable, str(self.root / 'fixture.py')])
        job.return_value.terminate.assert_called_once()
        job.return_value.close.assert_called_once()

    def test_windows_job_process_snapshot_grows_and_handles_exit_races(self):
        for error in (87, 5):
            with self.subTest(error=error):
                job = WindowsJob.__new__(WindowsJob)
                job.ctypes = types.SimpleNamespace(
                    Structure=ctypes.Structure, c_size_t=ctypes.c_size_t,
                    byref=ctypes.byref, sizeof=ctypes.sizeof,
                    get_last_error=Mock(side_effect=[234, error]),
                    WinError=lambda code: OSError(code, 'simulated Windows API error'))
                job.dword, job.handle = ctypes.c_uint32, 42
                job.kernel = Mock()

                def query(handle, kind, pointer, size, returned):
                    data = pointer._obj
                    if len(data.pids) == 64:
                        data.assigned = 65
                        return False
                    data.count = 2
                    data.pids[0], data.pids[1] = 1001, 1002
                    return True

                job.kernel.QueryInformationJobObject.side_effect = query
                job.kernel.OpenProcess.side_effect = [101, None]
                if error == 87:
                    self.assertEqual(job.process_handles(), [101])
                    job.kernel.CloseHandle.assert_not_called()
                else:
                    with self.assertRaises(OSError):
                        job.process_handles()
                    job.kernel.CloseHandle.assert_called_once_with(101)
                self.assertEqual([call.args for call in job.kernel.OpenProcess.call_args_list],
                                 [(0x100000, False, 1001), (0x100000, False, 1002)])

    def test_zero_unittest_suite_is_rejected(self):
        result = self.child('import unittest\nunittest.main()')
        self.assertEqual(result['status'], 'failed')
        self.assertIn(result['failure'], ('zero_tests', 'test_failure'))
        self.assertEqual(result['evidence']['unittest_cases'], 0)

    def test_child_failure_overrides_success_output(self):
        result = self.child("print('ok before failure')\nraise SystemExit(7)")
        self.assertEqual(result['exit_code'], 7)
        self.assertEqual(result['failure'], 'test_failure')

    def test_printed_failure_cannot_be_green(self):
        self.assertEqual(self.child("print('ok one')\nprint('FAIL two')")['failure'], 'test_failure')

    def test_swallowed_unittest_failure_cannot_be_green(self):
        result = self.child('''import unittest
class Tests(unittest.TestCase):
    def test_failure(self): self.fail('fixture')
unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
print('ok other check')
''')
        self.assertEqual(result['failure'], 'test_failure')

    def test_spawn_failure_is_reported(self):
        result = run_child([str(self.root / 'missing-python')], self.root, self.root / 'profile')
        self.assertEqual(result['failure'], 'spawn_error')

    def test_timeout_is_failure(self):
        result = self.child('import time\ntime.sleep(10)', timeout=0.1)
        self.assertEqual(result['failure'], 'timeout')

    def test_descendants_cannot_outlive_timeout_or_success(self):
        for timeout in (False, True):
            with self.subTest(timeout=timeout):
                ready = self.root / f'ready-{timeout}'
                survived = self.root / f'survived-{timeout}'
                locked = self.root / 'profile' / f'locked-{timeout}.bin'
                descendant = (f"from pathlib import Path; import time; "
                              f"held = open({str(locked)!r}, 'wb'); "
                              f"Path({str(ready)!r}).touch(); time.sleep(3); "
                              f"Path({str(survived)!r}).touch()")
                result = self.child(f'''import subprocess, sys, time
from pathlib import Path
subprocess.Popen([sys.executable, '-c', {descendant!r}])
deadline = time.monotonic() + 3
while not Path({str(ready)!r}).exists():
    assert time.monotonic() < deadline
    time.sleep(0.01)
print('ok descendant started')
{'time.sleep(10)' if timeout else ''}
''', timeout=2 if timeout else 5)
                self.assertTrue(ready.exists(), 'descendant never started')
                self.assertEqual(result['failure'], 'timeout' if timeout else None)
                locked.unlink()  # Windows refuses deletion while the child holds it.
                time.sleep(3.1)
                self.assertFalse(survived.exists(), 'descendant escaped runner cleanup')

    def test_unicode_space_and_shell_metacharacter_paths_execute_without_a_shell(self):
        script = self.root / 'caf\u00e9 & quoted test.py'
        script.write_text("print('ok native path')", encoding='utf-8')
        result = run_child([sys.executable, str(script)], self.root,
                           self.root / 'profile with spaces')
        self.assertEqual(result['status'], 'passed')

    def test_nonfinite_timeouts_are_configuration_errors(self):
        for entrypoint in ('engine/tests/run.py', 'scripts/test_backend.py'):
            for value in ('nan', 'inf', '-inf'):
                with self.subTest(entrypoint=entrypoint, value=value):
                    child = subprocess.run([sys.executable, str(ROOT / entrypoint),
                                            f'--timeout={value}'], capture_output=True, text=True)
                    self.assertEqual(child.returncode, 2)
                    self.assertIn('--timeout must be positive', child.stderr)

    def test_script_skip_cannot_be_hidden_by_passing_checks(self):
        result = self.child("print('ok first check')\nprint('skip  .7z case: no binary')")
        self.assertEqual(result['failure'], 'unexpected_skip')
        self.assertEqual(result['evidence']['skipped'], 1)

    def test_existing_report_directory_is_rejected_before_running_tests(self):
        report = self.root / 'report'
        report.mkdir()
        (report / 'sentinel').write_text('keep')
        p = subprocess.run([sys.executable, str(ROOT / 'engine/tests/run.py'),
                            'activity_actions', '--report-dir', str(report)],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertNotIn('Selected', p.stdout)
        self.assertEqual(list(report.iterdir()), [report / 'sentinel'])

    def test_unittest_skip_cannot_be_green(self):
        result = self.child('''import unittest
class Tests(unittest.TestCase):
    @unittest.skip('fixture')
    def test_skip(self): pass
unittest.main()
''')
        self.assertEqual(result['failure'], 'unexpected_skip')

    def test_unrelated_skip_still_fails_the_runner(self):
        # A skip whose message talks about WinError 1314, but is not the
        # exact one-line probe record, must still fail the suite.
        result = self.child(f'''import unittest
class Tests(unittest.TestCase):
    def test_ok(self):
        pass
    def test_other(self):
        self.skipTest('no file symlink: WinError 1314 / {LINK_PROBE_SKIP_MARKER}')
unittest.main()
''')
        self.assertEqual(result['failure'], 'unexpected_skip')
        self.assertEqual(result['evidence']['skipped'], 1)
        self.assertEqual(result['allowed_skips'], [])

    def test_link_probe_skip_is_allowed_when_the_exact_record_is_emitted(self):
        result = self.child(f'''import unittest
print('{LINK_PROBE_SKIP_MARKER} __main__.Tests.test_link')
class Tests(unittest.TestCase):
    def test_ok(self):
        pass
    def test_link(self):
        self.skipTest('{LINK_PROBE_SKIP_MARKER}')
unittest.main()
''')
        self.assertEqual(result['status'], 'passed')
        self.assertIsNone(result['failure'])
        self.assertEqual(result['evidence']['skipped'], 1)
        self.assertEqual(result['allowed_skips'], ['__main__.Tests.test_link'])

    def test_link_probe_record_is_recognized_after_unterminated_progress_dots(self):
        # unittest writes progress dots without a newline; the probe starts a new line.
        result = self.child(f'''import sys, unittest
sys.stdout.write('....')
sys.stdout.flush()
print('\\n{LINK_PROBE_SKIP_MARKER} __main__.Tests.test_link')
class Tests(unittest.TestCase):
    def test_ok(self):
        pass
    def test_link(self):
        self.skipTest('{LINK_PROBE_SKIP_MARKER}')
unittest.main()
''')
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['allowed_skips'], ['__main__.Tests.test_link'])

    def test_link_probe_marker_as_a_substring_is_not_allowed(self):
        result = self.child(f'''import unittest
print('note {LINK_PROBE_SKIP_MARKER} __main__.Tests.test_link')
print('{LINK_PROBE_SKIP_MARKER} __main__.Tests.test_link extra')
class Tests(unittest.TestCase):
    def test_link(self):
        self.skipTest('{LINK_PROBE_SKIP_MARKER}')
unittest.main()
''')
        self.assertEqual(result['failure'], 'unexpected_skip')
        self.assertEqual(result['allowed_skips'], [])

    def test_unrelated_skip_still_fails_alongside_an_allowed_probe_skip(self):
        result = self.child(f'''import unittest
print('{LINK_PROBE_SKIP_MARKER} __main__.Tests.test_link')
class Tests(unittest.TestCase):
    def test_link(self):
        self.skipTest('{LINK_PROBE_SKIP_MARKER}')
    def test_other(self):
        self.skipTest('fixture')
unittest.main()
''')
        self.assertEqual(result['failure'], 'unexpected_skip')
        self.assertEqual(result['evidence']['skipped'], 2)
        self.assertEqual(result['allowed_skips'], ['__main__.Tests.test_link'])

    def test_link_probe_emits_the_exact_marker_only_after_winerror_1314(self):
        stdout = io.StringIO()
        sys.path.insert(0, str(ROOT / 'engine' / 'tests'))
        from link_support import make_link

        class Probe(unittest.TestCase):
            def runTest(self):
                pass

        probe = Probe()
        link, target = self.root / 'link', self.root / 'target'
        denied = OSError(1314, 'privilege not held')
        denied.winerror = 1314
        with patch('link_support.windows_host', return_value=True), \
                patch.object(Path, 'symlink_to', side_effect=denied), \
                patch('sys.stdout', stdout):
            with self.assertRaises(unittest.SkipTest) as caught:
                make_link(probe, link, target)
        self.assertEqual(str(caught.exception), LINK_PROBE_SKIP_MARKER)
        self.assertEqual(stdout.getvalue(), f'\n{LINK_PROBE_SKIP_MARKER} {probe.id()}\n')

        other = OSError(5, 'access denied')
        other.winerror = 5
        stdout = io.StringIO()
        with patch('link_support.os.name', 'nt'), \
                patch.object(Path, 'symlink_to', side_effect=other), \
                patch('sys.stdout', stdout):
            with self.assertRaises(OSError):
                make_link(probe, link, target)
        self.assertEqual(stdout.getvalue(), '')

    def test_unclassified_and_missing_files_fail(self):
        manifest = self.inventory()
        nested = self.root / 'engine/tests/nested'
        nested.mkdir()
        extra = nested / 'test_new.py'
        extra.touch()
        with self.assertRaisesRegex(ValueError, 'unclassified=.*test_new'):
            select_tests('engine', root=self.root, manifest=manifest)
        extra.unlink()
        (self.root / 'engine/tests/test_one.py').unlink()
        with self.assertRaisesRegex(ValueError, 'missing=.*test_one'):
            select_tests('engine', root=self.root, manifest=manifest)

    def test_filters_are_or_substrings_and_deduplicated(self):
        manifest = self.inventory(('test_one.py', 'test_two.py'))
        selected, excluded = select_tests('engine', ['one', 'test_one'], root=self.root, manifest=manifest)
        self.assertEqual([p.name for p in selected], ['test_one.py'])
        self.assertFalse(excluded)

    def test_exclusion_needs_reason_and_tracking_and_cannot_empty_selection(self):
        why = {'reason': 'fixture only', 'issue': 'https://github.com/bayramog/ludo/issues/11'}
        manifest = self.inventory(excluded={'test_windows.py': why})
        with patch('sys.platform', 'win32'):
            files, excluded = select_tests('engine', native=True, root=self.root, manifest=manifest)
            self.assertEqual(len(files), 1)
            self.assertEqual(excluded['test_windows.py'], why)
            with self.assertRaisesRegex(ValueError, 'no runnable'):
                select_tests('engine', ['windows'], native=True, root=self.root, manifest=manifest)
        why['issue'] = ''
        data = json.loads(manifest.read_text())
        data['engine']['windows_exclusions']['test_windows.py'] = why
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'reason and a fork issue'):
            select_tests('engine', root=self.root, manifest=manifest)

    def test_macos_exclusions_are_explicit_and_do_not_reduce_linux_coverage(self):
        why = {'reason': 'bundled ELF is not a macOS library',
               'issue': 'https://github.com/bayramog/ludo/issues/8'}
        manifest = self.inventory(('test_one.py', 'test_native.py'))
        data = json.loads(manifest.read_text())
        data['engine']['macos_exclusions'] = {'test_native.py': why}
        manifest.write_text(json.dumps(data))
        with patch('sys.platform', 'darwin'):
            selected, excluded = select_tests('engine', native=True, root=self.root, manifest=manifest)
            self.assertEqual([p.name for p in selected], ['test_one.py'])
            self.assertEqual(excluded, {'test_native.py': why})
            all_files, excluded = select_tests('engine', root=self.root, manifest=manifest)
            self.assertEqual(len(all_files), 2)
            self.assertFalse(excluded)
        with patch('sys.platform', 'linux'):
            selected, excluded = select_tests('engine', native=True, root=self.root, manifest=manifest)
            self.assertEqual(len(selected), 2)
            self.assertFalse(excluded)

    def test_backend_empty_skipped_and_missing_reports_fail(self):
        for xml, expected in [(None, 'missing_test_report'),
                              ('<testsuites><testsuite tests="0"/></testsuites>', 'zero_tests'),
                              ('<testsuite tests="1" skipped="1"/>', 'unexpected_skip')]:
            with self.subTest(expected=expected):
                junit = self.root / 'junit.xml'
                junit.unlink(missing_ok=True)
                if xml:
                    junit.write_text(xml)
                self.assertEqual(self.child('pass', kind='app', junit=junit)['failure'], expected)

    def backend_checkout(self, sources):
        scripts = self.root / 'scripts'
        scripts.mkdir()
        for name in ('test_backend.py', 'test_support.py', 'pytest_file_evidence.py'):
            source = ROOT / 'scripts' / name
            if source.exists():
                shutil.copyfile(source, scripts / name)
        tests = self.root / 'app/tests'
        tests.mkdir(parents=True)
        for name, source in sources.items():
            path = tests / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source)
        (scripts / 'test-platforms.json').write_text(json.dumps({
            'app': {'portable': list(sources), 'windows_exclusions': {}}}))
        destination = self.root / 'evidence'
        child = subprocess.run([sys.executable, str(scripts / 'test_backend.py'),
                                '--report-dir', str(destination)],
                               capture_output=True, text=True)
        return child, json.loads((destination / 'summary.json').read_text())

    def test_backend_empty_file_cannot_borrow_another_files_tests(self):
        child, report = self.backend_checkout({
            'test_empty.py': '# no tests here\n',
            'test_empty_extra.py': 'def test_kept(): assert True\n'})
        self.assertEqual(child.returncode, 1, child.stdout + child.stderr)
        self.assertEqual(report['results'][0]['failure'], 'zero_test_files')
        self.assertEqual(report['results'][0]['file_evidence']['test_empty.py'],
                         {'collected': 0, 'executed': 0})

    def test_backend_file_evidence_uses_paths_for_parametric_class_and_unittest(self):
        child, report = self.backend_checkout({
            'test_params.py': "import pytest\n@pytest.mark.parametrize('value', [1, 2])\n"
                              'def test_value(value): assert value > 0\n',
            'nested/test_class.py': 'class TestGroup:\n    def test_value(self): assert True\n',
            'test_unit.py': 'import unittest\nclass Tests(unittest.TestCase):\n'
                            '    def test_value(self): self.assertTrue(True)\n'})
        self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
        self.assertEqual(report['results'][0]['file_evidence'], {
            'test_params.py': {'collected': 2, 'executed': 2},
            'nested/test_class.py': {'collected': 1, 'executed': 1},
            'test_unit.py': {'collected': 1, 'executed': 1}})

    def test_backend_setup_error_takes_precedence_over_unexecuted_file(self):
        child, report = self.backend_checkout({
            'test_setup.py': 'def setup_module(): raise RuntimeError("fixture")\n'
                             'def test_unreached(): pass\n',
            'test_kept.py': 'def test_kept(): pass\n'})
        result = report['results'][0]
        self.assertEqual(child.returncode, 1)
        self.assertEqual(result['evidence']['errors'], 1)
        self.assertEqual(result['failure'], 'test_failure')
        self.assertEqual(result['file_evidence']['test_setup.py']['executed'], 0)

    def test_backend_skip_takes_precedence_over_unexecuted_file(self):
        child, report = self.backend_checkout({
            'test_skip.py': "import pytest\n@pytest.mark.skip(reason='fixture')\n"
                            'def test_unreached(): pass\n',
            'test_kept.py': 'def test_kept(): pass\n'})
        result = report['results'][0]
        self.assertEqual(child.returncode, 1)
        self.assertEqual(result['evidence']['skipped'], 1)
        self.assertEqual(result['failure'], 'unexpected_skip')
        self.assertEqual(result['file_evidence']['test_skip.py']['executed'], 0)

    def test_backend_failure_artifact_keeps_identity_but_omits_parameters_and_messages(self):
        junit = self.root / 'failure.xml'
        junit.write_text('<testsuite tests="1" failures="1"><testcase classname="tests.test_fixture" '
                         'name="test_auth[secret-fixture-value]"><failure>secret-fixture-value</failure>'
                         '</testcase></testsuite>')
        result = self.child('pass', kind='app', junit=junit)
        self.assertEqual(result['failure'], 'test_failure')
        self.assertEqual(result['failed_tests'], [{'test': 'test_auth',
                         'module': 'tests.test_fixture', 'outcome': 'failure'}])
        destination = self.root / 'evidence'
        save_report(result, destination)
        self.assertNotIn('secret-fixture-value', (destination / 'summary.json').read_text())

    def test_failure_artifact_is_bounded_and_does_not_contain_output_or_secrets(self):
        marker = 'sensitive-fixture-value-DO-NOT-UPLOAD'
        # Mock only printing to keep this negative test's console concise; the
        # child, bounded capture and actual JSON artifact are real.
        with patch('builtins.print'):
            result = self.child(f"print({marker!r} * 10000)\n"
                                f"exec(compile('raise RuntimeError()', {marker + '.py'!r}, 'exec'))")
        report = {'results': [result]}
        destination = self.root / 'evidence'
        save_report(report, destination)
        data = (destination / 'summary.json').read_text()
        self.assertGreater(result['output_bytes'], OUTPUT_LIMIT)
        self.assertLess(len(data.encode()), REPORT_LIMIT)
        self.assertNotIn(marker, data)
        self.assertNotIn('RuntimeError', data)
        self.assertNotIn('traceback_locations', result)
        self.assertEqual(list(destination.iterdir()), [destination / 'summary.json'])
        with self.assertRaises(FileExistsError):
            save_report(report, destination)

    @unittest.skipIf(os.name == 'nt', 'POSIX Bash bootstrap only; Windows installs deps explicitly (#11)')
    def test_bash_reuses_existing_venv_offline_when_path_python_lacks_deps(self):
        engine = self.root / 'engine'
        tests = engine / 'tests'
        tests.mkdir(parents=True)
        shutil.copyfile(ROOT / 'engine/tests/run.sh', tests / 'run.sh')
        (tests / 'run.py').write_text("import sys\nprint('offline fixture', sys.argv[1:])")
        fake_path = self.root / 'bin'
        fake_path.mkdir()
        for name in ('python', 'python3'):
            stub = fake_path / name
            stub.write_text('#!/bin/sh\nexit 1\n')
            stub.chmod(0o755)
        venv = engine / '.venv-tests' / 'bin'
        venv.mkdir(parents=True)
        python = venv / 'python'
        python.write_text('#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' "$@"\n')
        python.chmod(0o755)
        env = dict(os.environ, PATH=str(fake_path) + os.pathsep + os.environ['PATH'])
        env.pop('LUDO_TEST_PYTHON', None)
        p = subprocess.run(['bash', str(tests / 'run.sh'), 'keys', 'eden'], env=env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("offline fixture ['--native', 'keys', 'eden']", p.stdout)
        self.assertNotIn('building', p.stderr)

    @unittest.skipIf(os.name == 'nt', 'POSIX Bash bootstrap only; Windows invokes its selected Python (#11)')
    def test_bash_invalid_explicit_interpreter_does_not_install_or_fall_back(self):
        env = dict(os.environ, LUDO_TEST_PYTHON=str(self.root / 'missing-python'))
        p = subprocess.run(['bash', str(ROOT / 'engine/tests/run.sh'), 'keys'], env=env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('missing the engine', p.stderr)
        self.assertNotIn('building', p.stderr)

    @unittest.skipIf(os.name == 'nt', 'POSIX Bash adapter only; Windows uses run.py (F1-06/#11)')
    def test_bash_explicit_python_and_filter_work_without_dependency_install(self):
        env = dict(os.environ, LUDO_TEST_PYTHON=sys.executable)
        p = subprocess.run(['bash', str(ROOT / 'engine/tests/run.sh'), 'activity_actions'],
                           env=env, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('unittest_cases', p.stdout)
        self.assertIn('1 files, 0 failed', p.stdout)
        self.assertNotIn('building', p.stderr)


if __name__ == '__main__':
    unittest.main()
