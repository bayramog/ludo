"""Private process/lock fixture for windows-tray.native.mjs; no user profile I/O."""
import json
from pathlib import Path
import subprocess
import sys
import time

import psutil
from romm_sync_engine.process_lock import ProcessLock


def process_tree(pid):
    try:
        root = psutil.Process(pid)
        processes = [root, *root.children(recursive=True)]
    except psutil.NoSuchProcess:
        return []
    identities = []
    for p in processes:
        try:
            identities.append({'pid': p.pid, 'ppid': p.ppid(), 'created': p.create_time(),
                               'backend': any(arg.endswith('server.py') for arg in p.cmdline())})
        except psutil.NoSuchProcess:
            pass  # A Chromium utility process may exit during enumeration.
    backend_pids = {item['pid'] for item in identities if item['backend']}
    for item in identities:
        # Venv redirectors and their interpreters have identical server argv.
        item['backendRoot'] = item['backend'] and item['ppid'] not in backend_pids
    return identities


def main():
    command, value = sys.argv[1:3]
    if command == 'tree':
        print(json.dumps(process_tree(int(value))))
    elif command == 'gone':
        identities = json.loads(value)
        remaining = []
        for item in identities:
            try:
                p = psutil.Process(item['pid'])
                if p.create_time() == item['created'] and p.is_running():
                    remaining.append(item['pid'])
            except psutil.NoSuchProcess:
                pass
        print(json.dumps(remaining))
    elif command == 'locks':
        locks = [ProcessLock(Path(value) / name) for name in ('autosync.lock', 'install.lock')]
        try:
            print(json.dumps([lock.acquire() for lock in locks]))
        finally:
            for lock in locks:
                lock.release()
    elif command in ('middle', 'leaf'):
        root = Path(value)
        lock = ProcessLock(root / ('autosync.lock' if command == 'middle' else 'install.lock'))
        assert lock.acquire(), 'fixture lock already owned'
        if command == 'middle':
            subprocess.Popen([sys.executable, __file__, 'leaf', value],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            deadline = time.monotonic() + 10
            while not (root / 'leaf-ready').exists():
                assert time.monotonic() < deadline, 'leaf startup timeout'
                time.sleep(.02)
        (root / (command + '-ready')).write_text('ready', encoding='ascii')
        time.sleep(120)
    else:
        raise ValueError(command)


if __name__ == '__main__':
    main()
