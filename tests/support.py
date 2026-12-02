"""SYNTHETIC fixtures. Never imported by runtime collection tools."""
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
from scripts.common import seal,sha,write_json
from scripts.make_profile import make

T0=1577836800.


def sample(t):
    ticks=int((t+100)*100)
    return dict(epoch_s=T0+t,utc=datetime.fromtimestamp(T0+t,timezone.utc).isoformat(),
                monotonic_s=t+100,ticks_per_s=100,page_size_bytes=4096,
                stat=dict(cpu=dict(user=ticks,system=ticks,nice=0,idle=ticks*7,iowait=ticks,irq=0,softirq=0,steal=0),
                          ctxt=ticks,procs_running=1,procs_blocked=0),
                mem_kib=dict(MemAvailable=2097152,MemTotal=4194304,SwapTotal=1048576,SwapFree=1048576),
                vmstat=dict(pswpin=0,pswpout=0,pgmajfault=0),
                pressure={r:{'some':dict(total=ticks,avg10=0,avg60=0,avg300=0),
                             'full':dict(total=0,avg10=0,avg60=0,avg300=0)} for r in ('cpu','memory','io')},
                net=dict(rx_bytes=ticks,tx_bytes=ticks,rx_packets=ticks,tx_packets=ticks),
                disk=dict(read_sectors=ticks,write_sectors=ticks,reads=ticks,writes=ticks,read_ms=ticks,write_ms=ticks),
                app_pss_kib=1024,app_pids=[999],errors=[])


def run(directory,os='desktop',run_id='fixture_d',pair='pair1',omit=None):
    directory.mkdir(parents=True)
    p=make('pilot',5,10,10,20)
    write_json(directory/'profile.json',p)
    clock=dict(host_epoch_s=T0-30,offset_s=0,uncertainty_s=.01,rtt_s=.02)
    m=dict(schema_version=1,phase='pilot',synthetic=True,os=os,run_id=run_id,pair_id=pair,
           experiment_id='synthetic_only',status='completed',exit_codes=dict(k6=0),
           commit='a'*40,clean=True,source_hashes={'fixture':'test'},profile_sha256=sha(directory/'profile.json'),
           guest={'test_fixture':True},preflight_guest={'test_fixture':True},host={'test_fixture':True},
           clocks=dict(before=clock,after=dict(clock,host_epoch_s=T0+90)),timings={},versions={},deviations=[])
    write_json(directory/'manifest.json',m)
    write_json(directory/'baseline.json',dict(process_count=100,thread_count=200,running_service_units=20))
    for name in ('server-errors.log','runner.log','system-info.txt'):
        (directory/name).write_text('SYNTHETIC TEST FIXTURE\n')
    counts={k:0 for k in ('session_started','session_completed','session_success','session_failure')}
    with gzip.open(directory/'k6.json.gz','wt') as stream:
        def point(name,t,value,tags=None):
            if name==omit:return
            stream.write(json.dumps(dict(type='Point',metric=name,data=dict(value=value,
                time=datetime.fromtimestamp(T0+t,timezone.utc).isoformat(),tags=tags or {})))+'\n')
        point('scenario_epoch_ms',0,T0*1000)
        for i in range(300):
            t=i/5+.05;tags=dict(cohort=str(int(t//10)*10),stage='pilot')
            for key,value in [('session_started',1),('session_completed',1),('session_success',1),('session_failure',0)]:
                point(key,t,value,tags);counts[key]+=value
            point('session_duration_ms',t,10,tags)
            point('successful_session_duration_ms',t,10,tags)
            for _ in range(4):
                point('http_reqs',t,1)
                point('http_req_failed',t,0)
    write_json(directory/'k6-summary.json',dict(metrics={k:dict(values=dict(count=v)) for k,v in counts.items()}))
    with (directory/'guest.jsonl').open('w') as stream:
        for t in range(-30,91):stream.write(json.dumps(sample(t))+'\n')
    with (directory/'host.csv').open('w') as stream:
        stream.write('epoch_s,host_cpu_pct,available_mib,abort_reason\n')
        for t in range(-30,91):stream.write(f'{T0+t},20,8000,\n')
    write_json(directory/'validation.json',dict(synthetic=True))
    seal(directory)
    return directory
