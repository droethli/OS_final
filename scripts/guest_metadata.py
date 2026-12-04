"""Sanitized guest fingerprint and baseline; private data stays out of inventories."""
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import subprocess
from scripts.common import ROOT, git_state, source_hashes


def dependency_versions():
    expected, actual = {}, {}
    for line in (ROOT / 'requirements.txt').read_text().splitlines():
        if not line.strip() or line.startswith('#') or 'sys_platform' in line:
            continue
        match=re.fullmatch(r'([A-Za-z0-9_.-]+)==([^;\s]+)',line)
        if not match:
            raise ValueError('unsupported runtime lock entry: '+line)
        name,version=match.groups()
        expected[name]=version
        try:
            actual[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            actual[name]=None
    return expected,actual


def compatibility_errors(info, expected):
    errors=[]
    release=info['distribution']
    if release.get('ID') != 'ubuntu' or release.get('VERSION_ID') != '26.04' or not re.match(r'^(?:Ubuntu )?26\.04\.1(?:\s|$)',release.get('VERSION') or release.get('PRETTY_NAME','')):
        errors.append(f"observed {release.get('PRETTY_NAME')}; required Ubuntu 26.04.1 LTS (owner-authorized revision)")
    if info['python_implementation'] != 'CPython' or info['python'] != '3.14.4':
        errors.append(f"observed {info['python_implementation']} {info['python']}; required CPython 3.14.4")
    if info['root_filesystem'] != 'ext4':
        errors.append(f"observed root filesystem {info['root_filesystem']}; required ext4")
    for name,version in expected.items():
        if info['dependencies'].get(name) != version:
            errors.append(f"{name}: observed {info['dependencies'].get(name)!r}; runtime lock requires {version}")
    return errors


def disk_names(tree):
    """Inverse lsblk tree: include each whole disk once, never mapper + partition."""
    found=set()
    for item in tree:
        if item.get('type') == 'disk':
            found.add(Path(item['name']).name)
        found.update(disk_names(item.get('children',[])))
    return sorted(found)


def metadata():
    release=platform.freedesktop_os_release()
    expected,dependencies=dependency_versions()
    disks,inventory_error=[],None
    try:
        source=subprocess.check_output(['findmnt','-n','-o','SOURCE','/'],text=True).strip()
        tree=json.loads(subprocess.check_output(['lsblk','--json','--inverse','--paths','--output','NAME,TYPE',source],text=True,stderr=subprocess.PIPE))
        disks=disk_names(tree['blockdevices'])
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:
        inventory_error=f'{type(exc).__name__}: unable to identify root backing disk'
    services = subprocess.run(['systemctl', 'list-units', '--type=service', '--state=running',
                               '--no-legend', '--plain', '--no-pager'], capture_output=True, text=True)
    processes = list(Path('/proc').glob('[0-9]*'))
    threads = 0
    for process in processes:
        try:
            threads += len(list((process / 'task').iterdir()))
        except OSError:
            pass
    info=dict(**git_state(), source_hashes=source_hashes(), python=platform.python_version(),
                python_implementation=platform.python_implementation(),
                python_build=platform.python_build(), python_compiler=platform.python_compiler(),
                dependencies=dependencies,
                kernel=platform.release(), logical_cpus=os.cpu_count(),
                mem_total_kib=int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemTotal:'))),
                root_filesystem=subprocess.check_output(['findmnt','-n','-o','FSTYPE','/'],text=True).strip(),
                distribution={key:release.get(key) for key in ('ID','VERSION_ID','VERSION','PRETTY_NAME')},
                process_count=len(processes), thread_count=threads,
                running_service_units=len(services.stdout.splitlines()) if services.returncode == 0 else None,
                services_error=services.stderr.strip() if services.returncode else None,
                uptime_s=float(Path('/proc/uptime').read_text().split()[0]),
                reboot_required=Path('/var/run/reboot-required').exists())
    info.update(network_interfaces=sorted(p.name for p in Path('/sys/class/net').iterdir()),
                root_disks=disks,monitor_inventory_error=inventory_error)
    info['compatibility_errors']=compatibility_errors(info,expected)
    return info


if __name__ == '__main__':
    print(json.dumps(metadata()))
