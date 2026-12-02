"""Unprivileged Linux raw counters. Null plus errors means unavailable, never zero."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import time

CPU_FIELDS = ['user', 'nice', 'system', 'idle', 'iowait', 'irq', 'softirq', 'steal']


def parse_stat(text):
    lines = {line.split()[0]: line.split()[1:] for line in text.splitlines() if line.split()}
    return {"cpu": dict(zip(CPU_FIELDS, map(int, lines['cpu'][:8]))),
            **{key: int(lines[key][0]) for key in ('ctxt', 'procs_running', 'procs_blocked')}}


def parse_pressure(text):
    return {p[0]: {key: float(value) if key != 'total' else int(value)
                   for key, value in (item.split('=') for item in p[1:])}
            for line in text.splitlines() if (p := line.split())}


def parse_pairs(text):
    return {p[0].rstrip(':'): int(p[1]) for line in text.splitlines()
            if len(p := line.split()) >= 2}


def root_device():
    source = subprocess.check_output(['findmnt', '-n', '-o', 'SOURCE', '/'], text=True).strip()
    path = Path('/sys/class/block') / Path(os.path.realpath(source)).name
    path = path.resolve()
    if (path / 'partition').exists():
        path = path.parent
    if (path / 'slaves').is_dir() and list((path / 'slaves').iterdir()):
        raise ValueError('device-mapper/multiple-device root: select one whole virtual disk explicitly')
    if not (Path('/sys/class/block') / path.name).exists():
        raise ValueError('cannot identify root block device')
    return path.name


def process_tree(master):
    if master is None:
        return None
    parents = {}
    for path in Path('/proc').glob('[0-9]*/stat'):
        try:
            # comm may contain spaces and parentheses; fields after final ')' are stable.
            fields = path.read_text().rsplit(')', 1)[1].split()
            parents[int(path.parent.name)] = int(fields[1])
        except (OSError, ValueError, IndexError):
            continue
    selected = {master} if master in parents else set()
    while True:
        children = {pid for pid, parent in parents.items() if parent in selected}
        if children <= selected:
            return sorted(selected)
        selected |= children


def snapshot(interface, device, master=None, pss=False):
    errors = []
    def read(label, path, parser):
        try:
            return parser(Path(path).read_text())
        except (OSError, ValueError, KeyError, IndexError, StopIteration) as exc:
            errors.append(f'{label}: {type(exc).__name__}: {exc}')
            return None
    sample = dict(utc=datetime.now(timezone.utc).isoformat(), epoch_s=time.time(),
                  monotonic_s=time.monotonic(), ticks_per_s=os.sysconf('SC_CLK_TCK'),
                  page_size_bytes=os.sysconf('SC_PAGE_SIZE'), interface=interface, device=device,
                  stat=read('stat', '/proc/stat', parse_stat),
                  mem_kib=read('mem', '/proc/meminfo', parse_pairs),
                  vmstat=read('vmstat', '/proc/vmstat', parse_pairs), errors=errors)
    sample['pressure'] = {resource: read('psi_' + resource, '/proc/pressure/' + resource, parse_pressure)
                          for resource in ('cpu', 'memory', 'io')}
    def net(text):
        for line in text.splitlines():
            if ':' in line and line.split(':')[0].strip() == interface:
                v = list(map(int, line.split(':')[1].split()))
                return dict(rx_bytes=v[0], rx_packets=v[1], tx_bytes=v[8], tx_packets=v[9])
        raise ValueError('interface absent')
    def disk(text):
        for line in text.splitlines():
            v = line.split()
            if len(v) >= 14 and v[2] == device:
                return dict(zip(('reads', 'reads_merged', 'read_sectors', 'read_ms', 'writes',
                                 'writes_merged', 'write_sectors', 'write_ms', 'in_flight',
                                 'io_ms', 'weighted_io_ms'), map(int, v[3:14])))
        raise ValueError('whole virtual block device absent')
    sample['net'] = read('net', '/proc/net/dev', net)
    sample['disk'] = read('disk', '/proc/diskstats', disk)
    sample['app_pids'] = process_tree(master)
    sample['app_pss_kib'] = None
    if pss and sample['app_pids']:
        values = [read(f'pss_{pid}', f'/proc/{pid}/smaps_rollup',
                       lambda text: int(next(line.split()[1] for line in text.splitlines()
                                             if line.startswith('Pss:')))) for pid in sample['app_pids']]
        sample['app_pss_kib'] = sum(values) if all(v is not None for v in values) else None
    return sample


def derive(a, b):
    """Counter intervals; exclude duplicate guest/guest_nice CPU fields by construction."""
    dt = b['monotonic_s'] - a['monotonic_s']
    out = {'elapsed_s': dt, 'errors': []}
    if dt <= 0:
        out['errors'].append('nonpositive monotonic interval')
        return out
    def delta(group, key):
        try:
            v = b[group][key] - a[group][key]
            if v < 0:
                raise ValueError('counter reset')
            return v
        except (KeyError, TypeError, ValueError):
            out['errors'].append(f'missing/reset {group}.{key}')
            return None
    if a.get('stat') and b.get('stat'):
        d = {k: b['stat']['cpu'][k] - a['stat']['cpu'][k] for k in CPU_FIELDS}
        if min(d.values()) >= 0 and sum(d.values()) > 0:
            total = sum(d.values())
            out.update({'cpu_' + k + '_pct': 100 * v / total for k, v in d.items()})
            active = sum(d[k] for k in ('user', 'nice', 'system', 'irq', 'softirq'))
            out['cpu_active_pct'] = 100 * active / total
            out['cpu_active_seconds'] = active / b['ticks_per_s']
        else:
            out['errors'].append('CPU counter reset/no ticks')
        ctxt = b['stat']['ctxt'] - a['stat']['ctxt']
        out['context_switches_s'] = ctxt / dt if ctxt >= 0 else None
    for group, keys in [('vmstat', ['pswpin', 'pswpout', 'pgmajfault']),
                        ('net', ['rx_bytes', 'tx_bytes', 'rx_packets', 'tx_packets']),
                        ('disk', ['read_sectors', 'write_sectors', 'reads', 'writes', 'read_ms', 'write_ms'])]:
        for key in keys:
            v = delta(group, key)
            out[f'{group}_{key}_s'] = v / dt if v is not None else None
    for key in ('read', 'write'):
        v = out.get(f'disk_{key}_sectors_s')
        out[f'disk_{key}_bytes_s'] = v * 512 if v is not None else None
    for resource in ('cpu', 'memory', 'io'):
        for kind in ('some', 'full'):
            if resource == 'cpu' and kind == 'full':
                continue
            try:
                v = b['pressure'][resource][kind]['total'] - a['pressure'][resource][kind]['total']
                out[f'psi_{resource}_{kind}_pct'] = v / (dt * 10000) if v >= 0 else None
            except (KeyError, TypeError):
                out[f'psi_{resource}_{kind}_pct'] = None
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--interface', required=True)
    p.add_argument('--device')
    p.add_argument('--master', type=int)
    p.add_argument('--interval', type=float, default=1)
    p.add_argument('--duration', type=float, default=420)
    p.add_argument('--stop-file', type=Path)
    a = p.parse_args()
    if not .2 <= a.interval <= 5 or not 0 < a.duration <= 1800:
        p.error('finite monitoring duration/interval required')
    device = a.device or root_device()
    running = True
    def stop(*_):
        nonlocal running
        running = False
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    begin, previous, index = time.monotonic(), None, 0
    with a.out.open('x', encoding='utf-8', buffering=1) as stream:
        while running and time.monotonic() - begin < a.duration and not (a.stop_file and a.stop_file.exists()):
            sample = snapshot(a.interface, device, a.master, index % 5 == 0)
            sample['interval'] = derive(previous, sample) if previous else None
            stream.write(json.dumps(sample, allow_nan=False) + '\n')
            previous, index = sample, index + 1
            time.sleep(max(0, min(a.interval, begin + index * a.interval - time.monotonic())))


if __name__ == '__main__':
    main()
