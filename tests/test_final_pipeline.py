"""Explicit SYNTHETIC regression/three-pair pipeline, outside real formal paths."""
import copy
import csv
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
import tempfile
import unittest

from analysis.analyze import analyze
from analysis.graphs import graphs
from analysis.metrics import aggregate
from analysis.validate import validate_run, validate_set
from scripts.common import (FORMAL_ORDER, check_seal,
                            planned, seal, sha, validate_profile, write_json)
from scripts.export_data import export
from tests.support import T0, run, sample
from tests.test_hardware import record
from scripts.freeze_profile import assemble_profile


def formal_profile():
    snapshots={os:record(os) for os in ('desktop','server')}
    guest=dict(python='3.14.4',python_implementation='CPython',python_build=['SYNTHETIC'],
               python_compiler='SYNTHETIC',dependencies={'fixture':'SYNTHETIC'},kernel='SYNTHETIC',
               logical_cpus=1,mem_total_kib=4194304,root_filesystem='ext4')
    for os,m in snapshots.items():
        m['guest']=copy.deepcopy(guest)
        m['host'].update(ram_bytes=16*1024**3,cpu=[{'Name':'SYNTHETIC ONLY'}])
        m['monitoring']=dict(interval_s=1,pss_every_s=5,interface='fixture',device='fixture')
        m['target']=dict(guest_ip='192.168.56.101' if os=='desktop' else '192.168.56.102',
                        allowed_ips=['192.168.56.101','192.168.56.102'],subnet='192.168.56.0/24',port=8000,ip_assignment='static')
    p=assemble_profile(snapshots,'SYNTHETIC ONLY','synthetic_only',10,10,20,
                       dict(commit='a'*40,clean=True),[dict(synthetic=True) for _ in range(4)],1,
                       dict(desktop=1,server=1))
    return validate_profile(p)


def points(profile, arrivals, drops=()):
    rows=[]
    def point(name,t,value,tags=None):
        rows.append(dict(type='Point',metric=name,data=dict(value=value,
                    time=datetime.fromtimestamp(T0+t,timezone.utc).isoformat(),tags=tags or {})))
    point('scenario_epoch_ms',0,T0*1000)
    for begin,end in arrivals:
        boundary=0;stage='drain'
        for item in profile['stages']:
            boundary+=item['duration_s']
            if begin<boundary:stage=item['name'];break
        tags=dict(cohort=str(math.floor(begin/10)*10),stage=stage)
        point('session_started',begin,1,tags)
        for name,value in [('session_completed',1),('session_success',1),('session_failure',0),
                           ('session_duration_ms',(end-begin)*1000),('successful_session_duration_ms',(end-begin)*1000)]:
            point(name,end,value,tags)
        for _ in range(4):point('http_reqs',end,1);point('http_req_failed',end,0)
    for t,count in drops:point('dropped_iterations',t,count)
    return rows


def save_points(path,rows):
    with gzip.open(path,'wt') as stream:
        for row in rows:stream.write(json.dumps(row)+'\n')


class FinalPipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='synthetic-final-pipeline-');self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()

    def test_observed_boundary_counts_preserve_original_artifacts(self):
        # Reproduce the reported shapes, explicitly synthetic rather than owner data.
        for rate,late in [(20,True),(80,True),(80,False)]:
            directory=run(self.root/f'rate{rate}_{late}')
            p=json.loads((directory/'profile.json').read_text());p['start_rate']=rate
            p['safety']['max_rate']=80;p['stages'][0]['target']=rate
            n=rate*60 if late else rate*60-1
            arrivals=[(i/rate+.001,i/rate+.011) for i in range(n-int(late))]
            if late:arrivals.append((60.001,60.011))
            save_points(directory/'k6.json.gz',points(p,arrivals))
            write_json(directory/'profile.json',p,exclusive=False)
            m=json.loads((directory/'manifest.json').read_text());m['profile_sha256']=sha(directory/'profile.json')
            write_json(directory/'manifest.json',m,exclusive=False)
            write_json(directory/'k6-summary.json',dict(metrics={key:dict(values=dict(count=0 if key=='session_failure' else n))
                       for key in ('session_started','session_completed','session_success','session_failure')}),exclusive=False)
            seal(directory);original=sha(directory/'checksums.sha256')
            report=validate_run(directory,fixtures=True)
            self.assertTrue(report['valid'],report)
            self.assertEqual(report['metrics']['all_sessions']['success'],n)
            self.assertEqual(report['metrics']['success'],n-int(late))
            self.assertEqual(report['metrics']['late_arrivals']['started'],int(late))
            self.assertEqual(sha(directory/'checksums.sha256'),original)
            self.assertFalse(check_seal(directory))

    def test_formal_edges_stage_transitions_drain_drops_and_recovery(self):
        p=formal_profile();path=self.root/'synthetic.gz'
        arrivals=[(t,t+.02) for t in (29.999,30,89.999,90,99.999,100,159.999,160,299.999,300,300.001)]
        save_points(path,points(p,arrivals,[(299.999,1),(300.001,1)]))
        m=aggregate(path,p)
        self.assertEqual(m['all_sessions']['started'],11)
        self.assertEqual(m['started'],9);self.assertEqual(m['late_arrivals']['started'],2)
        self.assertEqual(m['dropped'],1);self.assertEqual(m['late_arrivals']['dropped'],1)
        self.assertEqual(m['all_sessions']['offered'],13)
        self.assertEqual(m['peak_n'],2)
        bins={b['t_s']:b for b in m['windows']}
        self.assertEqual(bins[90]['stage'],'launch');self.assertEqual(bins[100]['stage'],'peak')
        self.assertEqual(bins[160]['stage'],'decline')
        self.assertEqual(bins[300]['completion_success'],1) # pre-end arrival completed in drain
        self.assertEqual(m['late_windows'][0]['t_s'],300)
        self.assertEqual(m['recovery']['status'],'not recovered within event')
        for bad in (-10,315.001,320):
            rows=points(p,[(300.001,300.02)])
            rows[1]['data']['tags']['cohort']=str(bad)
            save_points(path,rows)
            with self.assertRaisesRegex(ValueError,'cohort'):aggregate(path,p)

    def test_six_formal_fixtures_validate_analyze_graph_and_export(self):
        p=formal_profile();paths=[]
        for index,sequence in enumerate(FORMAL_ORDER,1):
            for position,os in zip(('first','second'),sequence.split('-')):
                directory=run(self.root/'synthetic-input'/f'{index}_{os}',os=os,run_id=f'fixture_{index}_{os}',pair=f'p0{index}')
                m=json.loads((directory/'manifest.json').read_text());m.update(record(os))
                m.update(phase='formal',guest=p['freeze']['software']['guests'][os],
                         preflight_guest=p['freeze']['software']['guests'][os],monitoring=p['freeze']['monitoring_by_os'][os],
                         target=p['freeze']['targets_by_os'][os],host=p['freeze']['hardware']['host'],
                         source_hashes=p['freeze']['source_hashes'],
                         order=dict(pair_index=index,position=position))
                write_json(directory/'profile.json',p,exclusive=False);m['profile_sha256']=sha(directory/'profile.json')
                write_json(directory/'manifest.json',m,exclusive=False)
                arrivals=[]
                for t in range(0,300,10):
                    n=round(planned(p,t,t+10))
                    arrivals += [(t+(i+.5)*10/n,t+(i+.5)*10/n+.01) for i in range(n)]
                arrivals.append((300.001,300.011));n=len(arrivals)
                save_points(directory/'k6.json.gz',points(p,arrivals))
                write_json(directory/'k6-summary.json',dict(metrics={key:dict(values=dict(count=0 if key=='session_failure' else n))
                           for key in ('session_started','session_completed','session_success','session_failure')}),exclusive=False)
                with (directory/'guest.jsonl').open('w') as stream:
                    for t in range(-30,331):stream.write(json.dumps(sample(t))+'\n')
                with (directory/'host.csv').open('w') as stream:
                    stream.write('epoch_s,host_cpu_pct,available_mib,abort_reason\n')
                    for t in range(-30,331):stream.write(f'{T0+t},20,8000,\n')
                seal(directory);paths.append(directory)
        report=validate_set(paths,fixtures=True)
        self.assertTrue(report['valid'],report)
        self.assertFalse(validate_set(paths)['valid'])
        self.assertFalse(validate_set(paths[:-1],fixtures=True)['valid'])
        originals={path:sha(path/'checksums.sha256') for path in paths}
        analyze(self.root/'synthetic-input',self.root/'derived',fixtures=True)
        meta=json.loads((self.root/'derived'/'analysis-metadata.json').read_text())
        self.assertEqual(meta['formal_pairs'],3);self.assertEqual(meta['required_pairs'],3)
        self.assertTrue(meta['synthetic']);self.assertIn('commit',meta['analysis_provenance'])
        with (self.root/'derived'/'paired.csv').open() as stream:self.assertEqual(len(list(csv.DictReader(stream))),12)
        self.assertIn('very limited statistical strength',(self.root/'derived'/'limitations.txt').read_text())
        graphs(self.root/'derived',fixtures=True)
        self.assertIn('3/3 pairs',(self.root/'derived'/'sessions.svg').read_text())
        export(self.root/'synthetic-input',self.root/'synthetic-export.tar.gz')
        self.assertTrue(all(sha(path/'checksums.sha256')==digest and not check_seal(path) for path,digest in originals.items()))
        # Fixture permission is never permission to place synthetic data in a real formal path.
        bad=self.root/'formal'/'synthetic';bad.parent.mkdir();paths[0].rename(bad)
        self.assertFalse(validate_run(bad,fixtures=True)['valid'])
