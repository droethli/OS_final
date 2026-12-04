"""SYNTHETIC hardware fingerprints and pilot fixtures; no VM or formal results."""
import copy
import csv
import json
from pathlib import Path
import tempfile
import unittest

from analysis.analyze import analyze
from analysis.validate import validate_run, validate_set
from scripts.common import ROOT, seal, write_json
from scripts.hardware import (GRAPHICS_EXCEPTION, freeze_hardware, validate_frozen_vm,
                              validate_vm_pair, validate_vm_record)
from tests.support import run


def vm_pair():
    common=dict(cpus='1',memory='4096',vram='128',accelerate3d='off',nic1='nat',nic2='hostonly',
                cableconnected1='off',cableconnected2='on',cpuexecutioncap='100',
                storagecontrollertype0='IntelAhci',firmware='BIOS')
    return {os:dict(common,graphicscontroller=controller)
            for os,controller in GRAPHICS_EXCEPTION['graphicscontroller_by_os'].items()}


def record(os):
    vms=vm_pair()
    return dict(os=os,vm=vms[os],vm_by_os=vms,hardware_exception=copy.deepcopy(GRAPHICS_EXCEPTION),
                host=dict(synthetic_test_fixture=True))


class HardwareTests(unittest.TestCase):
    def test_exact_per_os_controllers_and_config(self):
        vms=vm_pair()
        common=validate_vm_pair(vms)
        self.assertNotIn('graphicscontroller',common)
        config=json.loads((ROOT/'scripts/local_config.example.json').read_text())
        for os in vms:
            self.assertEqual(config['guests'][os]['expected_graphics_controller'],vms[os]['graphicscontroller'])
            for wrong in ('none','vboxvga',vms['server' if os=='desktop' else 'desktop']['graphicscontroller']):
                changed=copy.deepcopy(vms);changed[os]['graphicscontroller']=wrong
                with self.subTest(os=os,controller=wrong),self.assertRaisesRegex(ValueError,'graphicscontroller'):
                    validate_vm_pair(changed)

    def test_all_other_hardware_stays_equal(self):
        vms=vm_pair()
        for key in vms['server']:
            if key=='graphicscontroller':continue
            changed=copy.deepcopy(vms);changed['server'][key]='synthetic_changed'
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,key):validate_vm_pair(changed)
        changed=copy.deepcopy(vms);changed['server']['extra']='unexpected'
        with self.assertRaisesRegex(ValueError,'extra'):validate_vm_pair(changed)
        for key in ('vram','accelerate3d'):
            changed=copy.deepcopy(vms)
            for vm in changed.values():vm[key]='synthetic_changed'
            with self.assertRaisesRegex(ValueError,key):validate_vm_pair(changed)

    def test_freeze_keeps_observed_pair_and_selected_fingerprint(self):
        snapshots={os:record(os) for os in ('desktop','server')}
        hardware=freeze_hardware(snapshots,'SYNTHETIC unit-test review')
        self.assertEqual(hardware['vm_by_os'],vm_pair())
        self.assertNotIn('graphicscontroller',hardware['vm'])
        self.assertEqual(hardware['exception'],GRAPHICS_EXCEPTION)
        for m in snapshots.values():validate_frozen_vm(m,hardware)
        changed=copy.deepcopy(snapshots)
        changed['server']['vm_by_os']['desktop']['memory']='8192'
        with self.assertRaisesRegex(ValueError,'hardware differs'):freeze_hardware(changed,'SYNTHETIC')
        changed=copy.deepcopy(snapshots)
        changed['server']['vm_by_os']['desktop']['cpus']='2'
        changed['server']['vm_by_os']['server']['cpus']='2'
        with self.assertRaisesRegex(ValueError,'mappings changed'):freeze_hardware(changed,'SYNTHETIC')

    def test_formal_frozen_hardware_drift_and_legacy_stay_strict(self):
        hardware=freeze_hardware({os:record(os) for os in ('desktop','server')},'SYNTHETIC')
        changed=record('server')
        for vm in changed['vm_by_os'].values():vm['memory']='8192'
        # Equal between guests still cannot drift from frozen hardware.
        validate_vm_record(changed)
        with self.assertRaisesRegex(ValueError,'frozen per-OS'):validate_frozen_vm(changed,hardware)
        altered=copy.deepcopy(hardware);altered['exception']['reason']='unapproved'
        with self.assertRaisesRegex(ValueError,'frozen per-OS'):validate_frozen_vm(record('server'),altered)
        validate_frozen_vm(record('desktop'),{'vm':vm_pair()['desktop']})
        with self.assertRaisesRegex(ValueError,'frozen VM'):validate_frozen_vm(record('server'),{'vm':vm_pair()['desktop']})
        missing=record('desktop');del missing['hardware_exception']
        with self.assertRaisesRegex(ValueError,'authorized hardware exception'):validate_vm_record(missing)

    def test_pilot_validation_paired_analysis_and_confound_disclosure(self):
        with tempfile.TemporaryDirectory(prefix='synthetic-graphics-') as temp:
            root=Path(temp);paths=[]
            for os in ('desktop','server'):
                directory=run(root/'raw'/os,os=os,run_id='fixture_'+os)
                m=json.loads((directory/'manifest.json').read_text())
                m.update(record(os));write_json(directory/'manifest.json',m,exclusive=False);seal(directory)
                paths.append(directory)
            self.assertTrue(validate_set(paths,fixtures=True)['valid'])
            rows=analyze(root/'raw',root/'derived',fixtures=True)
            self.assertTrue(all(row['comparison_eligible'] for row in rows))
            with (root/'derived'/'paired.csv').open() as stream:paired=list(csv.DictReader(stream))
            self.assertTrue(paired)
            self.assertTrue(all(row['desktop_graphicscontroller']=='vboxsvga' and row['server_graphicscontroller']=='vmsvga'
                                and row['hardware_exception_id']==GRAPHICS_EXCEPTION['id'] for row in paired))
            limitations=(root/'derived'/'limitations.txt').read_text()
            self.assertIn('SYNTHETIC',limitations)
            self.assertIn('not assumed to be zero',limitations)
            metadata=json.loads((root/'derived'/'analysis-metadata.json').read_text())
            self.assertEqual(metadata['hardware_exceptions'],[GRAPHICS_EXCEPTION])
            # Editing and resealing synthetic input cannot make unauthorized hardware valid.
            m['vm_by_os']['server']['graphicscontroller']='vboxsvga'
            write_json(paths[-1]/'manifest.json',m,exclusive=False);seal(paths[-1])
            self.assertFalse(validate_run(paths[-1],fixtures=True)['valid'])

    def test_selected_vm_or_exception_cannot_be_forged(self):
        changed=record('desktop');changed['vm']=copy.deepcopy(changed['vm']);changed['vm']['cpus']='8'
        with self.assertRaisesRegex(ValueError,'selected VM'):validate_vm_record(changed)
        changed=record('server');changed['hardware_exception']['graphicscontroller_by_os']['server']='vboxsvga'
        with self.assertRaisesRegex(ValueError,'altered authorized'):validate_vm_record(changed)

    def test_paired_hardware_drift_disables_effects(self):
        with tempfile.TemporaryDirectory(prefix='synthetic-graphics-drift-') as temp:
            root=Path(temp);paths=[]
            for os in ('desktop','server'):
                directory=run(root/'raw'/os,os=os,run_id='fixture_'+os)
                m=json.loads((directory/'manifest.json').read_text());m.update(record(os))
                if os=='server':
                    for vm in m['vm_by_os'].values():vm['memory']='8192'
                write_json(directory/'manifest.json',m,exclusive=False);seal(directory)
                self.assertTrue(validate_run(directory,fixtures=True)['valid'])
                paths.append(directory)
            self.assertFalse(validate_set(paths,fixtures=True)['valid'])
            analyze(root/'raw',root/'derived',fixtures=True)
            self.assertFalse(json.loads((root/'derived'/'analysis-metadata.json').read_text())['comparable'])
            with (root/'derived'/'paired.csv').open() as stream:self.assertEqual(list(csv.DictReader(stream)),[])
