"""The one owner-authorized hardware exception; all other VM fields stay equal."""
import json
from pathlib import Path

GRAPHICS_EXCEPTION = json.loads(Path(__file__).with_name('hardware_contract.json').read_text())


def validate_vm_pair(vms):
    if set(vms) != {'desktop', 'server'}:
        raise ValueError('both per-OS virtual hardware records required')
    for os, vm in vms.items():
        expected = GRAPHICS_EXCEPTION['graphicscontroller_by_os'][os]
        if vm.get('graphicscontroller') != expected:
            raise ValueError(f'{os} graphicscontroller must be {expected}')
        for key in ('vram', 'accelerate3d'):
            if vm.get(key) != GRAPHICS_EXCEPTION[key]:
                raise ValueError(f'{os} {key} must be {GRAPHICS_EXCEPTION[key]}')
    common = {os: {k: v for k, v in vm.items() if k != 'graphicscontroller'} for os, vm in vms.items()}
    if common['desktop'] != common['server']:
        differences = sorted(k for k in common['desktop'].keys() | common['server'].keys()
                             if common['desktop'].get(k) != common['server'].get(k))
        raise ValueError('virtual hardware differs outside authorized graphics exception: ' + ', '.join(differences))
    return common['desktop']


def validate_vm_record(record):
    """Require the observed pair, exact authorization and selected OS fingerprint."""
    if record.get('hardware_exception') != GRAPHICS_EXCEPTION:
        raise ValueError('missing or altered authorized hardware exception')
    vms = record['vm_by_os']
    common = validate_vm_pair(vms)
    if record['vm'] != vms[record['os']]:
        raise ValueError('selected VM differs from its per-OS hardware record')
    return common


def freeze_hardware(snapshots, manual_review):
    """Freeze both observed controllers without calling either shared hardware."""
    for os, record in snapshots.items():
        if record['os'] != os:
            raise ValueError('pilot OS/hardware mapping mismatch')
        validate_vm_record(record)
    d, s = snapshots['desktop'], snapshots['server']
    if d['vm_by_os'] != s['vm_by_os']:
        raise ValueError('pilot per-OS hardware mappings changed; repilot both')
    return dict(host=d['host'], vm=validate_vm_pair(d['vm_by_os']),
                vm_by_os=d['vm_by_os'], exception=GRAPHICS_EXCEPTION, manual_review=manual_review)


def validate_frozen_vm(record, hardware):
    if 'vm_by_os' in hardware:
        common = validate_vm_record(record)
        if (record['vm_by_os'] != hardware['vm_by_os'] or common != hardware['vm']
                or record['hardware_exception'] != hardware['exception']):
            raise ValueError('frozen per-OS VM hardware/exception mismatch')
    elif record['vm'] != hardware['vm']:
        # Historical flat profiles remain strict; no retroactive exception.
        raise ValueError('frozen VM hardware mismatch')
