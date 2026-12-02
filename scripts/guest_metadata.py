"""Sanitized guest fingerprint and baseline; private data stays out of inventories."""
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
from scripts.common import git_state, source_hashes


def metadata():
    release=platform.freedesktop_os_release()
    services = subprocess.run(['systemctl', 'list-units', '--type=service', '--state=running',
                               '--no-legend', '--plain', '--no-pager'], capture_output=True, text=True)
    processes = list(Path('/proc').glob('[0-9]*'))
    threads = 0
    for process in processes:
        try:
            threads += len(list((process / 'task').iterdir()))
        except OSError:
            pass
    return dict(**git_state(), source_hashes=source_hashes(), python=platform.python_version(),
                python_build=platform.python_build(), python_compiler=platform.python_compiler(),
                dependencies={name: importlib.metadata.version(name) for name in
                              ('Flask', 'Werkzeug', 'gunicorn', 'Jinja2', 'MarkupSafe', 'click',
                               'itsdangerous', 'blinker', 'packaging')},
                kernel=platform.release(), logical_cpus=os.cpu_count(),
                mem_total_kib=int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemTotal:'))),
                root_filesystem=subprocess.check_output(['findmnt','-n','-o','FSTYPE','/'],text=True).strip(),
                distribution={key:release.get(key) for key in ('ID','VERSION_ID','PRETTY_NAME')},
                process_count=len(processes), thread_count=threads,
                running_service_units=len(services.stdout.splitlines()) if services.returncode == 0 else None,
                services_error=services.stderr.strip() if services.returncode else None,
                uptime_s=float(Path('/proc/uptime').read_text().split()[0]),
                reboot_required=Path('/var/run/reboot-required').exists())


if __name__ == '__main__':
    print(json.dumps(metadata()))
