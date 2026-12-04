"""Establish one common profile from preserved, reviewed pilot plateaus on both OSs."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
from analysis.metrics import aggregate
from analysis.validate import validate_run
from scripts.common import (DURATIONS, FACTORS, FORMAL_ORDER, STAGES, git_state, identifier, sha,
                            source_hashes, validate_profile, write_json)
from scripts.hardware import freeze_hardware


def confirmed_capacity(passing):
    confirmed={os:[rate for rate,runs in passing.get(os,{}).items() if len(set(runs))>=2]
               for os in ('desktop','server')}
    if not all(confirmed.values()):
        raise ValueError('repeat highest passing boundary at least twice on each OS')
    highest={os:max(rates) for os,rates in confirmed.items()}
    return min(highest.values()),highest


def monitoring_maps(snapshots):
    monitors={os:m['monitoring'] for os,m in snapshots.items()}
    for os,monitor in monitors.items():
        if monitor['interval_s'] != 1 or monitor['pss_every_s'] != 5:
            raise ValueError(f'{os} monitoring cadence differs from common 1 s / 5 s protocol')
    return monitors


def freeze(root, reviews, experiment, vus, max_rate, max_vus):
    identifier(experiment)
    state = git_state()
    if not state['clean']:
        raise ValueError('commit all tracked implementation changes before freezing')
    if not reviews.get('physical_hardware_confirmed') or not reviews.get('storage_and_backend_review'):
        raise ValueError('actual physical hardware/storage/backend confirmation required')
    passing = {'desktop': defaultdict(list), 'server': defaultdict(list)}
    evidence, snapshots, assessments, run_ids = [], {}, [], set()
    for path in sorted(Path(root).rglob('manifest.json')):
        directory = path.parent
        m = json.loads(path.read_text(encoding='utf-8-sig'))
        if m['run_id'] in run_ids:
            raise ValueError('duplicate pilot run ID')
        run_ids.add(m['run_id'])
        if m.get('phase') != 'pilot' or m.get('synthetic'):
            raise ValueError('pilot input must contain only real pilot measurements')
        report = validate_run(directory)
        p = json.loads((directory / 'profile.json').read_text(encoding='utf-8-sig'))
        metrics = aggregate(directory / 'k6.json.gz', p, (20,60)) if report['valid'] else None
        review = reviews.get('runs', {}).get(m['run_id'])
        if not review or not review.get('notes'):
            raise ValueError('review every pilot, including failures: ' + m['run_id'])
        acceptable = bool(report['valid'] and metrics and metrics['success_fraction'] is not None
                          and metrics['success_fraction'] >= .99 and metrics['drop_fraction'] <= .005
                          and metrics['p95_ms'] is not None and metrics['p95_ms'] <= 500
                          and abs(metrics['offered']-metrics['planned']) <= max(2,.01*metrics['planned'])
                          and review.get('no_host_or_generator_limit') is True
                          and review.get('no_server_crash') is True and not report['mechanism_warnings'])
        rate = p['start_rate']
        if p['duration_s'] != 60 or any(s['target'] != rate for s in p['stages']):
            raise ValueError('pilot must be a constant 60 s plateau')
        if acceptable and (m.get('commit') != state['commit'] or m.get('source_hashes') != source_hashes()):
            raise ValueError('pilot source differs; repilot both with final source')
        assessment = dict(run_id=m['run_id'], os=m['os'], rate=rate, sustainable=acceptable,
                          metrics=metrics, review=review, validation=report)
        assessments.append(assessment)
        evidence.append(dict(run_id=m['run_id'], manifest_sha256=sha(path),
                             checksums_sha256=sha(directory/'checksums.sha256'), assessment=assessment))
        if acceptable:
            if p['vus'] != vus or p['safety'] != dict(max_rate=max_rate,max_vus=max_vus):
                raise ValueError('passing pilots must use same frozen VU allocation and safety caps; repilot if changed')
            passing[m['os']][rate].append(m['run_id'])
            if m['os'] in snapshots:
                prior=snapshots[m['os']]
                if (prior['host'] != m['host'] or prior['vm'] != m['vm'] or prior['monitoring'] != m['monitoring'] or prior['target'] != m['target']
                        or prior.get('vm_by_os') != m.get('vm_by_os') or prior.get('hardware_exception') != m.get('hardware_exception')
                        or any(prior['guest'][k] != m['guest'][k] for k in ('python','python_implementation','python_build','python_compiler','dependencies','kernel','logical_cpus','mem_total_kib','root_filesystem'))):
                    raise ValueError('passing pilots changed host/guest settings; separate experiment versions')
            snapshots[m['os']] = m
    if set(snapshots) != {'desktop','server'}:
        raise ValueError('reviewed sustainable real measurements required on both guests')
    capacity,highest=confirmed_capacity(passing)
    return assemble_profile(snapshots,reviews['storage_and_backend_review'],experiment,vus,max_rate,max_vus,
                            state,evidence,capacity,highest)


def assemble_profile(snapshots,manual_review,experiment,vus,max_rate,max_vus,state,evidence,capacity,highest):
    """Pure assembly after real-pilot gates; also exercises freeze shape in synthetic tests."""
    d, s = snapshots['desktop'], snapshots['server']
    shared_keys = ('python','python_implementation','python_build','python_compiler','dependencies')
    if any(d['guest'][k] != s['guest'][k] for k in shared_keys) or d['host'] != s['host']:
        raise ValueError('pilot Python runtime/build/dependencies, host or virtual hardware differ; resolve the discrepancy and repilot both')
    hardware=freeze_hardware(snapshots,manual_review)
    monitors=monitoring_maps(snapshots)
    targets={os:m['target'] for os,m in snapshots.items()}
    if any(t.get('ip_assignment') not in ('static','reserved') for t in targets.values()):
        raise ValueError('verify static/reserved addressing on both guests before freeze')
    if d['host']['ram_bytes'] <= 0 or not d['host']['cpu']:
        raise ValueError('actual host hardware not established')
    rates = [min(max_rate,max(1, math.floor(capacity*f+.5))) for f in FACTORS]
    p = dict(schema_version=1, phase='formal', frozen=True, experiment_id=experiment,
             capacity=capacity, highest_confirmed=highest,
             capacity_note='Observed sustainable lower reference, not proven maximum capacity. See pilot evidence.',
             peak_capped=rates[2] < math.floor(capacity*1.5+.5),
             start_rate=rates[0], stages=[dict(name=n,duration_s=t,target=r) for n,t,r in zip(STAGES,DURATIONS,rates)],
             duration_s=300, vus=vus, request_timeout_s=2, graceful_stop_s=15,
             safety=dict(max_rate=max_rate,max_vus=max_vus),
             freeze=dict(commit=state['commit'],source_hashes=source_hashes(),
                         monitoring=dict(interval_s=1,pss_every_s=5),monitoring_by_os=monitors,targets_by_os=targets,
                         hardware=hardware,
                         software=dict(guests={os:m['guest'] for os,m in snapshots.items()}),
                         pilot_evidence=evidence,
                         protocol=dict(stabilize_s=120,warmup_s=20,warmup_wait_s=30,idle_s=30,tail_s=15,
                                       monitor_s=1,pss_every_s=5,cooldown_s=60,minimum_pairs=3,
                                       order=FORMAL_ORDER,
                                       success_min=.99,drop_max=.005,p95_max_ms=500,recovery_bin_s=10,
                                       recovery_streak=3,recovery_min_successes=20,p95_min_n=20,p99_min_n=100,
                                       schedule_tolerance='max(2,1% planned)',extra_trials='No optional stopping; predeclare replacement pairs with reasons.')))
    return validate_profile(p, 'formal')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pilot_root', type=Path)
    p.add_argument('--reviews', type=Path, required=True)
    p.add_argument('--experiment', required=True)
    p.add_argument('--vus',type=int,required=True)
    p.add_argument('--max-rate',type=int,required=True)
    p.add_argument('--max-vus',type=int,required=True)
    p.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    result = freeze(a.pilot_root,json.loads(a.reviews.read_text()),a.experiment,a.vus,a.max_rate,a.max_vus)
    write_json(a.out,result)
    print('Frozen common profile SHA256:', sha(a.out))


if __name__ == '__main__':
    main()
