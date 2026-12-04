"""Raw-point aggregation. Request samples are not independent experimental trials."""
from collections import Counter, defaultdict
from datetime import datetime
import gzip
import json
import math
from statistics import median

from scripts.common import planned


def percentile(values, q, minimum=1):
    if len(values) < minimum:
        return None
    s = sorted(values)
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def epoch(value):
    stamp=datetime.fromisoformat(value.replace('Z', '+00:00'))
    if stamp.tzinfo is None:
        raise ValueError('timezone-aware timestamp required')
    return stamp.timestamp()


def read_points(path):
    with gzip.open(path, 'rt', encoding='utf-8-sig') as stream:
        for number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
                if not isinstance(row,dict):
                    raise ValueError('point record must be an object')
                if row.get('type') != 'Point':
                    continue
                data = row['data']
                if not isinstance(row['metric'], str) or not math.isfinite(data['value']):
                    raise ValueError('nonfinite/non-numeric metric')
                yield row['metric'], epoch(data['time']), data['value'], data.get('tags') or {}
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f'malformed k6 point line {number}: {exc}') from exc


def empty_bin(t):
    return dict(t_s=t, started=0, completed=0, success=0, failure=0, dropped=0,
                durations=[], failed_durations=[], completion_success=0)


def finish_bin(b, width=10):
    offered = b['started'] + b['dropped']
    durations = b.pop('durations')
    failed = b.pop('failed_durations')
    return dict(**b, offered=offered, success_fraction=ratio(b['success'], offered),
                drop_fraction=ratio(b['dropped'], offered),
                successful_n=len(durations), p50_ms=percentile(durations, .5),
                p95_ms=percentile(durations, .95, 20), p99_ms=percentile(durations, .99, 100),
                failed_p95_ms=percentile(failed, .95, 20),
                completion_success_s=b['completion_success'] / width)


def qualifies(b):
    return (b.get('successful_n', 0) >= 20 and b['success_fraction'] is not None and b['success_fraction'] >= .99
            and b['drop_fraction'] <= .005 and b['p95_ms'] is not None and b['p95_ms'] <= 500)


def recovery(bins, duration=300):
    peak = [b for b in bins if 100 <= b['t_s'] < 160]
    if peak and all(qualifies(b) for b in peak):
        return dict(status='not needed', time_s=None, confirmation_s=30)
    # Low-n peak cannot establish absence of degradation or recovery.
    streak = []
    for b in bins:
        if not 160 <= b['t_s'] < duration:
            continue
        if qualifies(b) and (not streak or b['t_s'] == streak[-1]['t_s'] + 10):
            streak.append(b)
        else:
            streak = [b] if qualifies(b) else []
        if len(streak) == 3:
            return dict(status='recovered', time_s=streak[0]['t_s'] - 160,
                        cohort_start_s=streak[0]['t_s'], confirmation_s=30)
    return dict(status='not recovered within event', time_s=None, right_censored=True, confirmation_s=30)


def aggregate(path, profile, interval=None):
    """Cohort outcomes through drain; completion throughput uses actual timestamps."""
    t0 = None
    for name, timestamp, value, tags in read_points(path):
        if name == 'scenario_epoch_ms':
            t0 = value / 1000
            break
    if t0 is None:
        raise ValueError('missing actual scenario epoch; no start time inferred')
    lo, hi = interval or (0, profile['duration_s'])
    # Preserve post-event starts in their actual cohorts, separately from event outcomes.
    end = profile['duration_s'] + profile['graceful_stop_s']
    bins = {i: empty_bin(i) for i in range(0, math.ceil(end / 10) * 10, 10)}
    late_bins = {i: empty_bin(i) for i in bins}
    all_counts, late_counts = Counter(), Counter()
    all_successful_n = all_failed_n = 0
    late_start_times = []
    totals, seen, reasons = Counter(), set(), Counter()
    durations, failed_durations, peak_durations = [], [], []
    secondary = defaultdict(list)
    counter_names = dict(session_started='started', session_completed='completed',
                         session_success='success', session_failure='failure')
    for name, timestamp, value, tags in read_points(path):
        seen.add(name)
        if name == 'scenario_epoch_ms' and abs(value / 1000 - t0) > .001:
            raise ValueError('multiple scenario epochs in one raw file')
        actual_bin = math.floor((timestamp - t0) / 10) * 10
        if name in counter_names or name in ('session_duration_ms', 'successful_session_duration_ms', 'failed_session_duration_ms'):
            if value < 0:
                raise ValueError('negative session counter/duration')
            try:
                cohort = int(tags['cohort'])
                if cohort % 10 or not 0 <= cohort < end:
                    raise ValueError('invalid cohort')
            except (KeyError, ValueError):
                raise ValueError('missing/invalid arrival cohort') from None
            late = cohort >= profile['duration_s'] or tags.get('stage') == 'drain'
            selected_bins = late_bins if late else bins
            if name in counter_names:
                if value < 0 or value != int(value):
                    raise ValueError('invalid session counter')
                key = counter_names[name]
                all_counts[key] += value
                if late:
                    late_counts[key] += value
                if key == 'started' and value:
                    elapsed = timestamp - t0
                    if not 0 <= elapsed < end or (late and elapsed < profile['duration_s']):
                        raise ValueError('arrival timestamp outside event/drain or inconsistent late cohort')
                    if late:
                        late_start_times.append(elapsed)
                selected_bins[cohort][key] += value
                if not late and lo <= cohort < hi:
                    totals[key] += value
                    if key == 'failure' and value:
                        reasons[tags.get('reason', 'missing')] += value
                if key == 'success' and actual_bin in selected_bins:
                    selected_bins[actual_bin]['completion_success'] += value
            if name == 'successful_session_duration_ms':
                all_successful_n += 1
                selected_bins[cohort]['durations'].append(value)
                if not late and lo <= cohort < hi:
                    durations.append(value)
                if not late and 100 <= cohort < 160:
                    peak_durations.append(value)
            elif name == 'failed_session_duration_ms':
                all_failed_n += 1
                selected_bins[cohort]['failed_durations'].append(value)
                if not late and lo <= cohort < hi:
                    failed_durations.append(value)
        elif name == 'dropped_iterations':
            if value < 0 or value != int(value):
                raise ValueError('invalid drop count')
            if not 0 <= timestamp - t0 < end:
                raise ValueError('dropped iteration timestamp outside event/drain')
            late = timestamp - t0 >= profile['duration_s']
            all_counts['dropped'] += value
            if late:
                late_counts['dropped'] += value
            (late_bins if late else bins)[actual_bin]['dropped'] += value
            if lo <= timestamp - t0 < hi:
                totals['dropped'] += value
        elif name.startswith('http_') or name in ('checks', 'vus', 'vus_max', 'iterations', 'data_sent', 'data_received'):
            secondary[name].append(value)
    offered = totals['started'] + totals['dropped']
    windows = [finish_bin(bins[i]) for i in sorted(bins)]
    late_windows = [finish_bin(late_bins[i]) for i in sorted(late_bins)
                    if any(late_bins[i][key] for key in ('started','completed','success','failure','dropped','completion_success'))]
    for b in late_windows:
        b.update(planned=0,planned_s=0,stage='after_event')
    for b in windows:
        b['planned'] = planned(profile, b['t_s'], min(b['t_s'] + 10, profile['duration_s'])) if b['t_s'] < profile['duration_s'] else 0
        b['planned_s'] = b['planned'] / 10
        b['stage'] = 'drain'
        boundary = 0
        for stage in profile['stages']:
            boundary += stage['duration_s']
            if b['t_s'] < boundary:
                b['stage'] = stage['name']
                break
    peak = [b for b in windows if 100 <= b['t_s'] < 160]
    peak_offered = sum(b['offered'] for b in peak)
    def counts(values):
        return dict(**{key:values[key] for key in ('started','completed','success','failure','dropped')},
                    offered=values['started']+values['dropped'],unfinished=values['started']-values['completed'])
    return dict(t0_epoch_s=t0, **{key: totals[key] for key in ('started','completed','success','failure','dropped')},
                all_sessions=dict(**counts(all_counts),successful_n=all_successful_n,failed_n=all_failed_n),
                late_arrivals=dict(**counts(late_counts),first_start_s=min(late_start_times,default=None),
                                   last_start_s=max(late_start_times,default=None)),late_windows=late_windows,
                offered=offered, unfinished=totals['started'] - totals['completed'],
                success_fraction=ratio(totals['success'], offered), drop_fraction=ratio(totals['dropped'], offered),
                planned=planned(profile, lo, hi), successful_n=len(durations), failed_n=len(failed_durations),
                p50_ms=percentile(durations, .5), p95_ms=percentile(durations, .95, 20),
                p99_ms=percentile(durations, .99, 100), peak_n=len(peak_durations),
                peak_p95_ms=percentile(peak_durations, .95, 20),
                peak_success_fraction=ratio(sum(b['success'] for b in peak), peak_offered),
                peak_failure_fraction=ratio(sum(b['failure'] for b in peak), peak_offered),
                peak_drop_fraction=ratio(sum(b['dropped'] for b in peak), peak_offered),
                failed_p95_ms=percentile(failed_durations, .95, 20), failure_reasons=dict(reasons),
                http_requests=sum(secondary['http_reqs']),
                http_error_fraction=ratio(sum(secondary['http_req_failed']), len(secondary['http_req_failed'])),
                secondary={key: dict(n=len(v), sum=sum(v), p50=percentile(v,.5), p95=percentile(v,.95,20),
                                     p99=percentile(v,.99,100)) for key,v in secondary.items()},
                missing_metrics=sorted((set(counter_names) | {'session_duration_ms','http_reqs','http_req_failed'}) - seen), windows=windows,
                recovery=recovery(windows, profile['duration_s']) if profile['phase'] == 'formal' else None)


def guest_metrics(path, manifest, metrics, profile):
    from monitoring.collect_metrics import derive
    samples = [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines()]
    if not samples:
        raise ValueError('no guest samples')
    for s in samples:
        if any(not isinstance(s.get(k),(int,float)) or not math.isfinite(s[k]) for k in ('epoch_s','monotonic_s','ticks_per_s','page_size_bytes')):
            raise ValueError('invalid/nonfinite guest timing or counter units')
        if s['ticks_per_s'] <= 0 or s['page_size_bytes'] <= 0:
            raise ValueError('invalid guest clock tick/page size')
    clocks = manifest['clocks']
    before, after = clocks['before'], clocks['after']
    def offset(wall):
        dt = after['host_epoch_s'] - before['host_epoch_s']
        f = min(1, max(0, (wall - before['host_epoch_s']) / dt)) if dt > 0 else 0
        return before['offset_s'] + f * (after['offset_s'] - before['offset_s'])
    t0 = metrics['t0_epoch_s']
    baseline, intervals, rows = [], [], []
    for i, sample in enumerate(samples):
        corrected = sample['epoch_s'] - offset(sample['epoch_s'])
        t = corrected - t0
        if -30 <= t < 0 and (sample.get('mem_kib') or {}).get('MemAvailable') is not None:
            baseline.append(sample['mem_kib']['MemAvailable'] / 1024)
        if i:
            d = derive(samples[i-1], sample)
            intervals.append(d['elapsed_s'])
            row = dict(t_s=t, **d, mem_available_mib=sample['mem_kib'].get('MemAvailable', 0) / 1024
                       if sample.get('mem_kib') and 'MemAvailable' in sample['mem_kib'] else None,
                       swap_used_mib=(sample['mem_kib']['SwapTotal'] - sample['mem_kib']['SwapFree']) / 1024
                       if sample.get('mem_kib') and 'SwapTotal' in sample['mem_kib'] else None,
                       procs_running=sample['stat']['procs_running'] if sample.get('stat') else None,
                       app_pss_mib=sample['app_pss_kib'] / 1024 if sample.get('app_pss_kib') is not None else None)
            row['app_pids']=sample.get('app_pids')
            row['app_pids_changed']=sample.get('app_pids') != samples[i-1].get('app_pids')
            rows.append(row)
    event = [r for r in rows if 0 <= r['t_s'] <= profile['duration_s'] + 15]
    active = [r.get('cpu_active_seconds') for r in event]
    cpu_seconds = sum(active) if active and all(v is not None for v in active) and all(0 < r['elapsed_s'] <= 2 for r in event) else None
    duration = samples[-1]['monotonic_s'] - samples[0]['monotonic_s']
    coverage = min(1., sum(min(max(dt, 0), 1.5) for dt in intervals) / max(duration, 1))
    return dict(baseline_mem_available_mib=median(baseline) if baseline else None,
                guest_coverage=coverage, guest_samples=len(samples), guest_max_gap_s=max(intervals, default=None),
                guest_required_error_samples=sum(any(e.split(':',1)[0] in {'stat','mem','vmstat','net','disk'} for e in s.get('errors',[])) for s in samples),
                guest_cpu_seconds=cpu_seconds,
                guest_cpu_seconds_per_success=ratio(cpu_seconds, metrics['success']) if cpu_seconds is not None else None,
                guest_intervals=rows)
