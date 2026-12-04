"""Analyze real runs by default, retaining invalid and incomplete trial rows."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median
from analysis.metrics import aggregate, guest_metrics, percentile
from analysis.validate import validate_set
from scripts.common import FORMAL_ORDER, write_json


def table(path, rows):
    columns = sorted({k for row in rows for k in row})
    with path.open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v,(dict,list)) else v for k,v in row.items()})


def analyze(root, out, fixtures=False, reviews=None):
    paths = [root] if (root/'manifest.json').exists() else sorted(p.parent for p in root.rglob('manifest.json'))
    if not paths:
        raise ValueError('no measured runs found; no graphs or example results generated')
    for path in paths:
        try:
            candidate=json.loads((path/'manifest.json').read_text(encoding='utf-8-sig'))
        except (OSError,ValueError):
            continue
        if isinstance(candidate,dict) and candidate.get('synthetic') and not fixtures:
            raise ValueError('synthetic fixtures require explicit --fixtures; no result files written')
    if any(out.resolve().is_relative_to(p.resolve()) for p in paths):
        raise ValueError('derived output may not be inside a raw run')
    out.mkdir(parents=True,exist_ok=False)
    validation=validate_set(paths,fixtures)
    write_json(out/'validation.json',validation)
    trials, windows, late_windows, guest_rows, stages, pilot_rows, limitations = [], [], [], [], [], [], []
    profiles, commits, phases = set(),set(),set()
    hardware_exceptions = {}
    for index,(path,r) in enumerate(zip(paths,validation['runs'])):
        try:
            m=json.loads((path/'manifest.json').read_text(encoding='utf-8-sig'))
        except (OSError,ValueError):
            m={}
        if not isinstance(m,dict):m={}
        identity={k:r.get(k,m.get(k,'unknown')) for k in ('run_id','pair_id','os','phase','experiment_id')}
        review=(reviews or {}).get(identity['run_id'], {})
        # Warnings need a reasoned explicit review before between-OS comparison.
        eligible=r['valid'] and (not r['warnings'] or (review.get('comparison_eligible') is True and review.get('reason')))
        if review.get('comparison_eligible') is False:
            eligible=False
        trial=dict(**identity,valid=r['valid'],comparison_eligible=bool(eligible),review=review,errors=r['errors'],warnings=r['warnings'],
                   mechanism_warnings=r['mechanism_warnings'])
        trial['measurement_commit']=m.get('commit')
        trial['pair_index']=r.get('pair_index')
        trial['graphicscontroller'] = m['vm'].get('graphicscontroller') if isinstance(m.get('vm'),dict) else None
        if r.get('hardware_exception'):
            exception=r['hardware_exception']
            hardware_exceptions[exception['id']]=exception
            trial['hardware_exception_id']=exception['id']
            trial['graphicscontroller_by_os']={os:vm['graphicscontroller'] for os,vm in m['vm_by_os'].items()}
        if r.get('metrics'):
            trial.update({k:v for k,v in r['metrics'].items() if k not in ('windows','secondary')})
        limitations += [f"{identity['run_id']}: {v}" for v in r['errors']+r['warnings']+r['mechanism_warnings']]
        if not eligible:
            limitations.append(f"{identity['run_id']}: not eligible for paired comparisons; review={review}")
        # Never derive results from corrupt or modified raw files.
        if r['valid']:
            p=json.loads((path/'profile.json').read_text(encoding='utf-8-sig'))
            profiles.add(m['profile_sha256']);commits.add(m['commit']);phases.add(m['phase'])
            metrics=aggregate(path/'k6.json.gz',p)
            if p['phase']=='pilot':
                last40=aggregate(path/'k6.json.gz',p,(20,60))
                pilot_rows.append(dict(**identity,**{k:v for k,v in last40.items() if k not in ('windows','secondary','recovery')},
                                       reviewed_host_limit_exclusion_required=True))
            trial.update({k:v for k,v in metrics.items() if k not in ('windows','late_windows','secondary')})
            baseline=json.loads((path/'baseline.json').read_text(encoding='utf-8-sig')) if (path/'baseline.json').exists() else {}
            for key in ('process_count','thread_count','running_service_units'):
                trial['baseline_'+key]=baseline.get(key)
            for row in metrics['windows']:
                windows.append(dict(**identity,comparison_eligible=bool(eligible),**row))
            for row in metrics['late_windows']:
                late_windows.append(dict(**identity,**row))
            if metrics['late_arrivals']['offered']:
                limitations.append(f"{m['run_id']}: {metrics['late_arrivals']['started']} post-event starts and {metrics['late_arrivals']['dropped']} post-event drops retained separately; event-cohort outcomes exclude them.")
            start=0
            for stage in p['stages']:
                end=start+stage['duration_s']
                summary=aggregate(path/'k6.json.gz',p,(start,end))
                stages.append(dict(**identity,stage=stage['name'],start_s=start,end_s=end,
                                   **{k:v for k,v in summary.items() if k not in ('windows','late_windows','secondary','recovery')}))
                start=end
            try:
                g=guest_metrics(path/'guest.jsonl',m,metrics,p)
                trial.update({k:v for k,v in g.items() if k!='guest_intervals'})
                for row in g['guest_intervals']:
                    guest_rows.append(dict(**identity,comparison_eligible=bool(eligible and not r['mechanism_warnings']),**row))
            except (OSError,ValueError,KeyError,TypeError) as exc:
                limitations.append(f"{m['run_id']}: guest derivation unavailable: {exc}")
            write_json(out/f"secondary-{index:03}-{m['run_id']}.json",metrics['secondary'])
        trials.append(trial)
    comparable=len(profiles)==len(commits)==len(phases)==1 and not any(d.startswith(('duplicate','paired ')) for d in validation['pairing_diagnostics'])
    limitations += validation['pairing_diagnostics']
    if not comparable:
        limitations.append('Mixed profiles, commits, phases, hardware/exception metadata or duplicate IDs: paired effects disabled.')
    paired=[]
    numerical=('success_fraction','peak_p95_ms','baseline_mem_available_mib','guest_cpu_seconds_per_success')
    if comparable:
        by_pair={}
        seen_formal_indices=set()
        for row in trials:
            if row['comparison_eligible']:
                by_pair.setdefault((row['experiment_id'],row['pair_id']),{})[row['os']]=row
        for (experiment,pair),values in by_pair.items():
            if set(values)!= {'desktop','server'}:
                limitations.append(f'{pair}: invalid or missing partner; no paired effect')
                continue
            if phases=={'formal'}:
                index=(experiment,values['desktop']['pair_index'])
                if index in seen_formal_indices:
                    limitations.append('Duplicate comparison-eligible formal pair index; review retained attempts before comparison: '+str(index))
                    comparable=False;paired=[];break
                seen_formal_indices.add(index)
            for key in numerical:
                d,s=values['desktop'].get(key),values['server'].get(key)
                if key.startswith(('baseline_','guest_')) and any(values[os]['mechanism_warnings'] for os in ('desktop','server')):
                    d,s=None,None
                paired.append(dict(experiment_id=experiment,pair_id=pair,metric=key,desktop=d,server=s,
                                   desktop_graphicscontroller=values['desktop'].get('graphicscontroller'),
                                   server_graphicscontroller=values['server'].get('graphicscontroller'),
                                   hardware_exception_id=values['desktop'].get('hardware_exception_id'),
                                   server_minus_desktop=s-d if d is not None and s is not None else None,
                                   relative_pct=100*(s-d)/d if d and s is not None else None))
    summary=[]
    paired_summary=[]
    for metric in numerical:
        differences=[r['server_minus_desktop'] for r in paired if r['metric']==metric and r['server_minus_desktop'] is not None]
        paired_summary.append(dict(metric=metric,direction='Server minus Desktop',n=len(differences),
                                   median=median(differences) if differences else None,
                                   minimum=min(differences) if differences else None,maximum=max(differences) if differences else None,
                                   q25=percentile(differences,.25),q75=percentile(differences,.75)))
        for os in ('desktop','server'):
            values=[row[metric] for row in trials if row['os']==os and row['comparison_eligible'] and row.get(metric) is not None
                    and (not metric.startswith(('baseline_','guest_')) or not row['mechanism_warnings'])]
            summary.append(dict(os=os,metric=metric,n=len(values),median=median(values) if values else None,
                                minimum=min(values) if values else None,maximum=max(values) if values else None,
                                q25=percentile(values,.25),q75=percentile(values,.75)))
    formal_pairs=len({r['pair_id'] for r in paired})
    if phases=={'formal'}:
        if formal_pairs<len(FORMAL_ORDER):
            limitations.append(f'Only {formal_pairs} comparable valid pairs; protocol requires three.')
        limitations.append('Three paired observations provide very limited statistical strength. Report individual differences and descriptive median/range/IQR; no strong significance or equivalence claims.')
    limitations += ['p95 suppressed below 20 successes; p99 below 100. Failed and dropped sessions reported separately.',
                    'Dropped cohorts use approximate emission time. Request points are autocorrelated, not independent trials.',
                    'Guest CPU seconds include background work; interval boundaries have about one sample of uncertainty.',
                    'CPU full PSI is ignored. Major faults are not synonymous with swap. Disk counters are virtual-device activity.',
                    'No causal attribution to GUI or kernel alone; one laptop, one workload, default installation bundle.',
                    'Recovery time is relative to peak end at 160 s, confirmed 30 s later; no recovery is right-censored.']
    limitations += [exception['limitation'] for exception in hardware_exceptions.values()]
    if fixtures:
        limitations.insert(0,'SYNTHETIC TEST FIXTURES — NOT EXPERIMENTAL RESULTS')
    for name,rows in [('per-trial',trials),('windows',windows),('late-arrival-windows',late_windows),('guest-timeseries',guest_rows),
                      ('stages',stages),('pilot-last40',pilot_rows),('paired',paired),('paired-summary',paired_summary),('summary',summary)]:
        table(out/f'{name}.csv',rows)
    write_json(out/'analysis-metadata.json',dict(synthetic=fixtures,phases=sorted(phases),comparable=comparable,
                                               trials=len(trials),raw_paths=[str(p) for p in paths],
                                               profile_hashes=sorted(profiles),measurement_commits=sorted(commits),hardware_exceptions=list(hardware_exceptions.values()),
                                               analysis_provenance=validation['analysis_provenance'],
                                               formal_pairs=formal_pairs,required_pairs=len(FORMAL_ORDER)))
    (out/'limitations.txt').write_text('\n'.join(limitations)+'\n')
    return trials


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--fixtures',action='store_true')
    p.add_argument('--reviews',type=Path,help='External JSON keyed by run_id: comparison_eligible and reason')
    a=p.parse_args();analyze(a.root,a.out,a.fixtures,json.loads(a.reviews.read_text()) if a.reviews else None)


if __name__=='__main__':
    main()
