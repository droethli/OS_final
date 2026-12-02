"""Remote lifecycle, called once per phase transition, never once per sample."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from scripts.common import ROOT, identifier, sha, write_json
from scripts.guest_metadata import metadata
from scripts.server_control import start, stop


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['prepare','collect','finish','stop-collector'])
    p.add_argument('--phase', required=True, choices=['smoke','pilot','formal','demo'])
    p.add_argument('--experiment', required=True, type=identifier)
    p.add_argument('--pair', required=True, type=identifier)
    p.add_argument('--run', required=True, type=identifier)
    p.add_argument('--os', required=True, choices=['desktop','server'])
    p.add_argument('--invocation', required=True, type=identifier)
    p.add_argument('--ip')
    p.add_argument('--allowed')
    p.add_argument('--subnet')
    p.add_argument('--interface')
    p.add_argument('--device')
    a = p.parse_args()
    directory = ROOT / 'data/raw' / a.phase / a.experiment / a.pair / f'{a.os}-{a.run}'
    if a.action != 'prepare':
        ownership=json.loads((directory / 'guest-lifecycle.json').read_text())
        if ownership.get('invocation_id') != a.invocation:
            raise ValueError('guest directory belongs to another invocation; refusing mutation/cleanup')
    if a.action == 'prepare':
        directory.mkdir(parents=True, exist_ok=False)
        write_json(directory / 'guest-lifecycle.json', dict(start_epoch_s=time.time(),
                   start_utc=datetime.now(timezone.utc).isoformat(), phase=a.phase, run_id=a.run,
                   invocation_id=a.invocation))
        write_json(directory / 'baseline.json', metadata())
        with (directory / 'system-info.txt').open('x') as stream:
            subprocess.run(['bash','monitoring/system_info.sh'], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
        start(a.ip, a.allowed.split(','), a.subnet, directory)
    elif a.action == 'collect':
        # Capture process/service baseline after app start and warm-up.
        write_json(directory / 'baseline.json', metadata(), exclusive=False)
        state = json.loads((directory / 'app-state.json').read_text())
        with (directory / 'monitor-errors.log').open('x') as log:
            command = [sys.executable,'-m','monitoring.collect_metrics','--out',str(directory/'guest.jsonl'),
                       '--stop-file',str(directory/'collector.stop'),'--interface',a.interface,
                       '--duration','500','--master',str(state['pid'])]
            if a.device:
                command += ['--device',a.device]
            try:
                subprocess.run(command, cwd=ROOT, stdout=log, stderr=log, check=True)
            finally:
                stop(directory)
    elif a.action == 'stop-collector':
        (directory / 'collector.stop').touch(exist_ok=True)
    else:
        if (directory / 'app-state.json').exists():
            stop(directory)
        lifecycle = directory / 'guest-lifecycle.json'
        if lifecycle.exists():
            started=json.loads(lifecycle.read_text())['start_epoch_s']
            # Only bounded kernel OOM evidence, no sudo or broad journal export.
            with (directory / 'kernel-events.log').open('x') as log:
                result=subprocess.run(['journalctl','-k','--since',f'@{int(started)}',
                                       '--grep','Out of memory|Killed process|oom-kill',
                                       '--no-pager','--output=short-iso'],stdout=log,stderr=log)
                log.write(f'\nUnprivileged kernel-event query exit code: {result.returncode}\n')
        files = {file.name: sha(file) for file in directory.iterdir() if file.is_file() and file.name != 'guest-receipt.json'}
        write_json(directory / 'guest-receipt.json', files)
        print(json.dumps(files))


if __name__ == '__main__':
    main()
