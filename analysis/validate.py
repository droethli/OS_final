"""Validate preserved data; reports are external so sealed raw directories stay immutable."""
import argparse
import csv
import json
import math
from pathlib import Path
from scripts.common import (FORMAL_ORDER, check_seal, frozen_monitoring, git_state, identifier,
                            sha, source_hashes, target, validate_profile, write_json)
from analysis.metrics import aggregate, guest_metrics
from scripts.hardware import validate_frozen_vm, validate_vm_record

REQUIRED = {'manifest.json','profile.json','host.csv','k6.json.gz',
            'k6-summary.json','runner.log','validation.json'}


def validate_run(directory, fixtures=False, sealed=True):
    directory = Path(directory)
    errors, warnings, mechanism = [], [], []
    result = dict(path=str(directory), valid=False, errors=errors, warnings=warnings, mechanism_warnings=mechanism)
    try:
        m = json.loads((directory / 'manifest.json').read_text(encoding='utf-8-sig'))
        if not isinstance(m,dict):
            raise ValueError('manifest must be an object')
        for key in ('run_id','pair_id','experiment_id'):
            identifier(m[key])
        if m['schema_version'] != 1 or m['os'] not in ('desktop','server'):
            raise ValueError('manifest schema/OS')
        result.update(run_id=m['run_id'], pair_id=m['pair_id'], os=m['os'], phase=m['phase'], experiment_id=m['experiment_id'])
        if m.get('synthetic', False) and not fixtures:
            raise ValueError('synthetic fixtures require explicit --fixtures')
        # Explicit fixture mode may exercise formal logic outside every real formal directory.
        # Default validation and the path guard below still reject synthetic formal data.
        if 'formal' in directory.parts and (m['phase'] != 'formal' or m.get('synthetic')):
            raise ValueError('non-formal/synthetic data placed in a formal directory')
        p = validate_profile(json.loads((directory / 'profile.json').read_text(encoding='utf-8-sig')), m['phase'])
        if sha(directory / 'profile.json') != m['profile_sha256']:
            errors.append('profile hash mismatch')
        if sealed:
            errors.extend(check_seal(directory))
        absent = sorted(name for name in REQUIRED if (sealed or name != 'validation.json') and not (directory / name).is_file())
        if absent:
            errors.append('missing artifacts: ' + ', '.join(absent))
        collection_only = (m.get('status') == 'incomplete' and m.get('exit_codes', {}).get('k6') == 0
                           and m.get('timings', {}).get('k6_exit_utc'))
        if collection_only:
            mechanism.append('post-event cleanup/export incomplete; customer outcomes retained where verifiable')
        if (m.get('status') != 'completed' and not collection_only) or m.get('exit_codes', {}).get('k6') != 0:
            errors.append('incomplete/aborted execution (preserved, not discarded)')
        for key in ('commit','source_hashes','guest','host','clocks','timings','versions','deviations'):
            if key not in m:
                errors.append('missing manifest ' + key)
        if 'vm_by_os' in m or 'hardware_exception' in m:
            validate_vm_record(m)
            result['hardware_exception'] = m['hardware_exception']
            result['vm_by_os'] = m['vm_by_os']
        clocks = m['clocks']
        if max(clocks[k]['uncertainty_s'] for k in ('before','after')) > 1 or abs(clocks['after']['offset_s'] - clocks['before']['offset_s']) > 1:
            errors.append('clock drift/uncertainty exceeds 1 s')
        if m['phase'] == 'formal':
            f = p['freeze']
            if m['experiment_id'] != p['experiment_id']:
                errors.append('formal experiment/profile mismatch')
            if m['commit'] != f['commit'] or m['source_hashes'] != f['source_hashes'] or not m.get('clean'):
                errors.append('formal source differs from frozen clean commit')
            if m['guest'] != m.get('preflight_guest'):
                warnings.append('guest metadata changed; inspect worker/system state')
            frozen_guest=f['software']['guests'][m['os']]
            for key in ('python','python_build','python_compiler','dependencies','kernel','logical_cpus','mem_total_kib','root_filesystem'):
                if m['guest'][key] != frozen_guest[key]:
                    errors.append('frozen guest mismatch: '+key)
            for key in ('python_implementation','distribution'):
                if key in frozen_guest and m['guest'].get(key) != frozen_guest[key]:
                    errors.append('frozen guest mismatch: '+key)
            validate_frozen_vm(m,f['hardware'])
            if m['host'] != f['hardware']['host'] or m['monitoring'] != frozen_monitoring(f,m['os']):
                errors.append('frozen host/VM/monitoring mismatch')
            if 'targets_by_os' in f and m['target'] != f['targets_by_os'][m['os']]:
                errors.append('frozen per-OS target mapping mismatch')
            info=m['target'];target(info['guest_ip'],info['allowed_ips'],info['subnet'])
            if info['port'] != 8000:
                errors.append('wrong target port')
            order=m['order']
            result['pair_index']=order['pair_index']
            if order['pair_index'] not in range(1,len(FORMAL_ORDER)+1) or order['position'] not in ('first','second'):
                errors.append('formal alternating order mismatch')
            else:
                planned_order=f['protocol']['order'][order['pair_index']-1].split('-')
                if m['os'] != planned_order[0 if order['position']=='first' else 1]:
                    errors.append('formal alternating order mismatch')
        metrics = aggregate(directory / 'k6.json.gz', p)
        result['metrics'] = {k:v for k,v in metrics.items() if k not in ('windows','late_windows')}
        all_sessions = metrics['all_sessions']
        if metrics['missing_metrics']:
            errors.append('missing session counters: ' + ', '.join(metrics['missing_metrics']))
        if all_sessions['completed'] != all_sessions['success'] + all_sessions['failure'] or all_sessions['unfinished'] != 0:
            errors.append('session completion accounting/incomplete sessions')
        if all_sessions['successful_n'] != all_sessions['success'] or all_sessions['failed_n'] != all_sessions['failure']:
            errors.append('outcome/latency sample count mismatch')
        if metrics['http_requests'] < 4*all_sessions['success'] or metrics['http_requests'] > 4*all_sessions['completed']:
            errors.append('HTTP/session request accounting mismatch')
        if metrics['secondary'].get('http_req_failed',{}).get('n') != metrics['http_requests']:
            errors.append('missing HTTP error-rate samples')
        for b in metrics['windows'] + metrics['late_windows']:
            if b['completed'] != b['success'] + b['failure'] or b['started'] != b['completed']:
                errors.append('arrival-cohort accounting mismatch')
                break
        if abs(all_sessions['offered'] - metrics['planned']) > max(2, .01 * metrics['planned']):
            errors.append('offered differs from planned beyond max(2,1%)')
        if metrics['drop_fraction'] and metrics['drop_fraction'] > .005:
            warnings.append('unsent arrivals: inspect VUs, host pressure and slow guest sessions; no automatic guest attribution')
        summary = json.loads((directory / 'k6-summary.json').read_text(encoding='utf-8-sig'))
        for raw, key in [('session_started','started'),('session_completed','completed'),('session_success','success'),('session_failure','failure')]:
            if summary['metrics'][raw]['values']['count'] != all_sessions[key]:
                errors.append('raw/summary counter mismatch: ' + raw)
        try:
            g = guest_metrics(directory / 'guest.jsonl', m, metrics, p)
            result['guest_metrics'] = {k:v for k,v in g.items() if k != 'guest_intervals'}
            if g['guest_coverage'] < .95 or g['guest_max_gap_s'] > 2:
                mechanism.append('guest sampling gaps; mechanism comparisons limited')
            if g['guest_cpu_seconds'] is None:
                mechanism.append('guest active CPU seconds unavailable/reset or sampled with gaps')
            if g['baseline_mem_available_mib'] is None:
                mechanism.append('baseline MemAvailable unavailable')
            if g['guest_required_error_samples'] > .05*g['guest_samples']:
                mechanism.append('required guest counter groups missing in >5% of samples; inspect raw errors')
            if not any(-30 <= r['t_s'] < 0 for r in g['guest_intervals']) or not any(r['t_s'] >= p['duration_s']+14 for r in g['guest_intervals']):
                mechanism.append('guest baseline/event/tail coverage incomplete')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            mechanism.append('guest data unavailable: ' + str(exc))
        with (directory / 'host.csv').open(encoding='utf-8-sig', newline='') as stream:
            host = list(csv.DictReader(stream))
        if len(host) < 2 or any(not r.get('epoch_s') for r in host):
            errors.append('critical host monitoring missing')
        else:
            for row in host:
                for key in ('epoch_s','host_cpu_pct','available_mib'):
                    if row.get(key) and not math.isfinite(float(row[key])):
                        raise ValueError('nonfinite host counter: '+key)
            gaps = [float(b['epoch_s']) - float(a['epoch_s']) for a,b in zip(host,host[1:])]
            if any(dt <= 0 for dt in gaps) or max(gaps) > 2.5:
                warnings.append('host sampling gaps; bottleneck exclusion requires review')
            aligned=[float(row['epoch_s'])-metrics['t0_epoch_s'] for row in host]
            primary=[t for t in aligned if -30 <= t <= p['duration_s']+15]
            if len(primary) < .95*(p['duration_s']+45) or min(aligned)>-29 or max(aligned)<p['duration_s']+14:
                warnings.append('host baseline/event/drain coverage below 95% or incomplete; bottleneck exclusion requires review')
            hot = sum(float(r['host_cpu_pct']) >= 95 for r in host if r.get('host_cpu_pct'))
            if hot >= 10:
                warnings.append('host CPU >=95% in at least 10 samples; capacity suspect, inspect time series')
            if any(r.get('abort_reason') for r in host):
                errors.append('host safety abort')
            if any(not r.get('host_cpu_pct') or not r.get('available_mib') for r in host):
                warnings.append('missing host CPU/memory counters; bottleneck exclusion requires review')
        if sealed:
            errors.extend(check_seal(directory))
    except (OSError, ValueError, KeyError, TypeError, EOFError, IndexError) as exc:
        errors.append(f'{type(exc).__name__}: {exc}')
    result['valid'] = not errors
    return result


def validate_set(paths, fixtures=False):
    reports = [validate_run(path, fixtures) for path in paths]
    seen, pairs, diagnostics = set(), {}, []
    for r in reports:
        rid = r.get('run_id')
        if rid in seen:
            diagnostics.append('duplicate run ID: ' + str(rid))
        seen.add(rid)
        key = (r.get('experiment_id'), r.get('pair_id'))
        pair = pairs.setdefault(key, {})
        if r.get('os') in pair:
            diagnostics.append('duplicate OS within pair: ' + str(key))
        pair[r.get('os')] = r
    for key,pair in pairs.items():
        if set(pair) != {'desktop','server'}:
            diagnostics.append('incomplete pair: ' + str(key))
        elif any(pair['desktop'].get(field) != pair['server'].get(field) for field in ('hardware_exception','vm_by_os')):
            diagnostics.append('paired hardware/exception metadata differs: ' + str(key))
        elif pair['desktop'].get('pair_index') != pair['server'].get('pair_index'):
            diagnostics.append('paired formal order indices differ: ' + str(key))
    formal = {}
    for r in reports:
        if r.get('phase') == 'formal':
            formal.setdefault(r['experiment_id'],set())
    for (experiment,pair_id),pair in pairs.items():
        if experiment in formal and set(pair)=={'desktop','server'} and all(r['valid'] for r in pair.values()):
            index=pair['desktop'].get('pair_index')
            formal[experiment].add(index)
    for experiment,indices in formal.items():
        if indices != {1,2,3}:
            diagnostics.append(f'formal experiment {experiment} requires three complete pairs at indices 1, 2, 3; observed {sorted(i for i in indices if i is not None)}')
    return dict(runs=reports, pairing_diagnostics=diagnostics,
                analysis_provenance=dict(**git_state(),source_hashes=source_hashes()),
                valid=all(r['valid'] for r in reports) and not diagnostics)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--fixtures', action='store_true')
    a = p.parse_args()
    paths = [a.root] if (a.root / 'manifest.json').exists() else sorted(f.parent for f in a.root.rglob('manifest.json'))
    if not paths:
        p.error('no measured runs found')
    if any(a.out.resolve().is_relative_to(path.resolve()) for path in paths):
        p.error('write validation reports outside sealed raw directories')
    report = validate_set(paths, a.fixtures)
    write_json(a.out, report)
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report['valid'] else 1)


if __name__ == '__main__':
    main()
