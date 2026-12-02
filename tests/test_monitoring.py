import copy
import unittest
from monitoring.collect_metrics import derive,parse_pressure,parse_stat,snapshot
from tests.support import sample


class MonitoringTests(unittest.TestCase):
    def test_units_and_cpu_duplicates(self):
        stat=parse_stat('cpu 10 0 20 70 0 0 0 0 90 10\nctxt 200\nprocs_running 2\nprocs_blocked 1\n')
        self.assertNotIn('guest',stat['cpu'])
        a,b=sample(0),sample(2)
        d=derive(a,b)
        self.assertEqual(d['cpu_active_pct'],20)
        self.assertEqual(d['cpu_active_seconds'],4)
        self.assertEqual(d['context_switches_s'],100)
        self.assertEqual(d['disk_read_bytes_s'],51200)
        self.assertEqual(d['psi_cpu_some_pct'],.01)
        self.assertNotIn('psi_cpu_full_pct',d)

    def test_missing_reset_and_elapsed(self):
        a,b=sample(0),sample(2)
        b['net']=None
        b['vmstat']['pswpin']=-1
        d=derive(a,b)
        self.assertIsNone(d['net_rx_bytes_s'])
        self.assertIsNone(d['vmstat_pswpin_s'])
        self.assertTrue(d['errors'])
        b['monotonic_s']=a['monotonic_s']
        self.assertEqual(derive(a,b)['errors'],['nonpositive monotonic interval'])

    def test_pressure_parser(self):
        p=parse_pressure('some avg10=1.10 avg60=2.20 avg300=3.30 total=123\n')
        self.assertEqual(p['some']['total'],123)
        self.assertEqual(p['some']['avg10'],1.1)

    @unittest.skipUnless(__import__('sys').platform=='linux','Linux /proc only')
    def test_live_proc_missing_device_is_null(self):
        s=snapshot('nonexistent_fixture_interface','nonexistent_fixture_device')
        self.assertIsNotNone(s['stat'])
        self.assertIsNone(s['net']);self.assertIsNone(s['disk'])
        self.assertTrue(s['errors'])
