"""Own-process lifecycle using process start ticks and a dedicated process group."""
import argparse
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from scripts.common import ROOT, sha, target, write_json

_OWNED_HANDLES = {}


def reap(pid):
    handle = _OWNED_HANDLES.get(pid)
    if handle and handle.poll() is not None:
        handle.wait()
        del _OWNED_HANDLES[pid]


def identity(pid):
    try:
        fields=Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        return None if fields[0] == 'Z' else fields[19]
    except OSError:
        return None


def start(ip, allowed, subnet, directory):
    if os.getuid() == 0:
        raise ValueError('unprivileged application user required')
    target(ip, allowed, subnet)
    directory = Path(directory)
    if (directory / 'app-state.json').exists():
        raise ValueError('state already exists; use a new run directory')
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((ip, 8000))  # fail rather than kill a conflicting listener
    with (directory / 'server-errors.log').open('x') as log:
        proc = subprocess.Popen([sys.executable, '-m', 'gunicorn', '-c', 'application/gunicorn.conf.py',
                                 '--bind', f'{ip}:8000', '--error-logfile', '-', 'application.app:app'],
                                cwd=ROOT, stdout=log, stderr=log, start_new_session=True)
    write_json(directory / 'app-state.json', dict(pid=proc.pid, start_ticks=identity(proc.pid)))
    _OWNED_HANDLES[proc.pid] = proc
    deadline=time.monotonic()+15
    try:
        while time.monotonic()<deadline:
            if proc.poll() is not None:
                raise RuntimeError('Gunicorn failed; see server-errors.log')
            connection=HTTPConnection(ip,8000,timeout=1)
            try:
                connection.request('GET','/health')
                response=connection.getresponse()
                if response.status==200 and json.loads(response.read()).get('status')=='ok':
                    return proc.pid
            except (OSError,ValueError):
                pass
            finally:
                connection.close()
            time.sleep(.25)
        raise RuntimeError('Gunicorn health not ready within 15 s; see server-errors.log')
    except BaseException:
        stop(directory)
        reap(proc.pid)
        raise


def stop(directory):
    state = json.loads((Path(directory) / 'app-state.json').read_text())
    pid = state['pid']
    if identity(pid) is None:
        reap(pid)
        return
    if identity(pid) != state['start_ticks'] or os.getpgid(pid) != pid:
        raise ValueError('PID identity changed; refusing to signal')
    os.killpg(pid, signal.SIGTERM)
    for _ in range(350):
        if identity(pid) is None:
            reap(pid)
            return
        time.sleep(.1)
    # Stop only this process group, after Gunicorn's configured graceful timeout.
    if identity(pid) == state['start_ticks']:
        os.killpg(pid, signal.SIGKILL)
        handle = _OWNED_HANDLES.get(pid)
        if handle:
            handle.wait(timeout=5)
            reap(pid)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['start', 'stop', 'verify-fixture'])
    p.add_argument('--directory', type=Path)
    p.add_argument('--ip')
    p.add_argument('--allowed', default='')
    p.add_argument('--subnet')
    p.add_argument('--fixture-sha')
    a = p.parse_args()
    if a.action == 'start':
        print(start(a.ip, a.allowed.split(','), a.subnet, a.directory))
    elif a.action == 'stop':
        stop(a.directory)
    elif a.fixture_sha != sha(ROOT / 'application/fixtures/catalog.json'):
        p.error('fixture hash mismatch')


if __name__ == '__main__':
    main()
