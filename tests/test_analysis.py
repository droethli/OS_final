import gzip
import json
from pathlib import Path
import tempfile
import unittest
from analysis.analyze import analyze
from analysis.metrics import aggregate,percentile,ratio,read_points,recovery
from analysis.validate import validate_run,validate_set
from analysis.graphs import graphs
from scripts.freeze_profile import freeze
from scripts.common import check_seal,seal,write_json
from scripts.export_data import export
from scripts.make_profile import make
from tests.support import run
from datetime import datetime,timezone


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()

    def test_percentiles_and_zero(self):
        self.assertIsNone(ratio(0,0));self.assertIsNone(percentile([], .95))
        self.assertIsNone(percentile(list(range(19)),.95,20))
        self.assertEqual(percentile([0,10],.5),5)

    def test_fixture_gate_accounting_and_tamper(self):
        directory=run(self.root/'fixture')
        self.assertFalse(validate_run(directory)['valid'])
        report=validate_run(directory,fixtures=True)
        self.assertTrue(report['valid'],report)
        self.assertEqual(report['metrics']['success'],300)
        self.assertEqual(report['metrics']['offered'],300)
        self.assertEqual(report['metrics']['http_requests'],1200)
        with (directory/'runner.log').open('a') as stream:stream.write('tampered')
        self.assertTrue(check_seal(directory))
        self.assertFalse(validate_run(directory,fixtures=True)['valid'])

    def test_missing_counter_and_incomplete_sessions(self):
        directory=run(self.root/'fixture',omit='session_completed')
        report=validate_run(directory,fixtures=True)
        self.assertFalse(report['valid'])
        self.assertIn('session_completed',report['metrics']['missing_metrics'])
        self.assertEqual(report['metrics']['unfinished'],300)

    def test_drops_are_offered_but_not_http_errors(self):
        from tests.support import T0
        directory=run(self.root/'fixture')
        with gzip.open(directory/'k6.json.gz','at') as stream:
            stream.write(json.dumps(dict(type='Point',metric='dropped_iterations',data=dict(value=2,
                time=datetime.fromtimestamp(T0+10,timezone.utc).isoformat(),tags={})))+'\n')
        result=aggregate(directory/'k6.json.gz',make('pilot',5,10,10,20))
        self.assertEqual(result['offered'],302)
        self.assertEqual(result['dropped'],2)
        self.assertEqual(result['http_requests'],1200)
        self.assertEqual(result['http_error_fraction'],0)
        self.assertEqual(result['windows'][1]['dropped'],2)

    def test_guest_loss_limits_mechanisms_not_customer_outcomes(self):
        directory=run(self.root/'fixture')
        (directory/'guest.jsonl').unlink();seal(directory)
        result=validate_run(directory,fixtures=True)
        self.assertTrue(result['valid'],result)
        self.assertTrue(result['mechanism_warnings'])

    def test_default_analysis_refuses_fixtures_without_outputs(self):
        run(self.root/'fixture')
        with self.assertRaises(ValueError):analyze(self.root/'fixture',self.root/'out')
        self.assertFalse((self.root/'out').exists())

    def test_failed_preflight_and_bad_manifest_remain_visible(self):
        directory=self.root/'failed';directory.mkdir()
        write_json(directory/'manifest.json',dict(schema_version=1,phase='smoke',synthetic=True,
                   os='desktop',run_id='failed_preflight',pair_id='prep',experiment_id='fixture',status='preflight_failed'))
        rows=analyze(self.root/'failed',self.root/'derived',fixtures=True)
        self.assertEqual(len(rows),1);self.assertFalse(rows[0]['valid'])
        (directory/'manifest.json').write_text('{bad')
        rows=analyze(self.root/'failed',self.root/'derived_bad',fixtures=True)
        self.assertFalse(rows[0]['valid'])

    def test_malformed_and_truncated_raw(self):
        path=self.root/'bad.gz'
        with gzip.open(path,'wt') as stream:stream.write('{bad\n')
        with self.assertRaises(ValueError):list(read_points(path))

    def test_pairing_and_derived_tables(self):
        d=run(self.root/'data'/'d')
        s=run(self.root/'data'/'s',os='server',run_id='fixture_s')
        self.assertTrue(validate_set([d,s],True)['valid'])
        rows=analyze(self.root/'data',self.root/'derived',True)
        self.assertEqual(len(rows),2)
        self.assertIn('SYNTHETIC', (self.root/'derived'/'limitations.txt').read_text())
        self.assertTrue((self.root/'derived'/'paired.csv').exists())
        with self.assertRaises(ValueError):graphs(self.root/'derived')
        graphs(self.root/'derived',fixtures=True)
        self.assertTrue((self.root/'derived'/'sessions.png').exists())
        self.assertIn('SYNTHETIC', (self.root/'derived'/'sessions.svg').read_text())
        with self.assertRaises(FileExistsError):analyze(self.root/'data',self.root/'derived',True)
        self.assertTrue(validate_set([d],True)['pairing_diagnostics'])
        duplicate=run(self.root/'dup',os='server')
        self.assertIn('duplicate run ID: fixture_d',validate_set([d,duplicate],True)['pairing_diagnostics'])

    def test_freeze_requires_physical_hardware_and_actual_pilots(self):
        from unittest.mock import patch
        run(self.root/'pilots'/'fixture')
        with patch('scripts.freeze_profile.git_state',return_value=dict(clean=True,commit='a'*40)):
            with self.assertRaisesRegex(ValueError,'actual physical hardware'):
                freeze(self.root/'pilots',{},'test',10,10,20)
            with self.assertRaisesRegex(ValueError,'only real pilot'):
                freeze(self.root/'pilots',dict(physical_hardware_confirmed=True,storage_and_backend_review='test'),
                       'test',10,10,20)

    def test_recovery_missing_window_breaks_streak(self):
        def b(t,ok=True):return dict(t_s=t,success_fraction=1 if ok else .8,drop_fraction=0,p95_ms=10,successful_n=100)
        bins=[b(t,False) for t in range(100,160,10)]
        self.assertEqual(recovery(bins+[b(160),b(170),b(180)])['time_s'],0)
        self.assertEqual(recovery(bins+[b(160),b(180),b(190)])['status'],'not recovered within event')
        self.assertEqual(recovery([b(t) for t in range(100,160,10)])['status'],'not needed')

    def test_export_checksums_and_no_overwrite(self):
        run(self.root/'raw'/'fixture')
        archive=self.root/'archive.tar.gz';export(self.root/'raw',archive)
        self.assertTrue(Path(str(archive)+'.index.json').exists())
        with self.assertRaises(ValueError):export(self.root/'raw',archive)
