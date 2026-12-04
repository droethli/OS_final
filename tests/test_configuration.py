"""Synthetic compatibility and operational-identifier tests; no VM measurements."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.common import ROOT, frozen_monitoring
from scripts.freeze_profile import monitoring_maps
from scripts.guest_metadata import compatibility_errors, dependency_versions, disk_names


class ConfigurationTests(unittest.TestCase):
    def info(self):
        return dict(distribution=dict(ID='ubuntu',VERSION_ID='26.04',PRETTY_NAME='Ubuntu 26.04.1 LTS'),
                    python='3.14.4',python_implementation='CPython',root_filesystem='ext4',
                    dependencies={'Flask':'3.1.3'})

    def test_report_release_runtime_and_dependency_discrepancies(self):
        observed=self.info()
        self.assertEqual(compatibility_errors(observed,{'Flask':'3.1.3'}),[])
        observed['distribution']=dict(ID='ubuntu',VERSION_ID='24.04',PRETTY_NAME='Ubuntu 24.04.3 LTS')
        observed['python']='3.12.3'
        observed['dependencies']['Flask']=None
        errors=compatibility_errors(observed,{'Flask':'3.1.3'})
        self.assertEqual(len(errors),3)
        self.assertIn('24.04.3',errors[0]);self.assertIn('3.12.3',errors[1])
        self.assertIn('requires 3.1.3',errors[2])

    def test_missing_installed_dependency_is_reported_not_hidden(self):
        from importlib.metadata import PackageNotFoundError
        with patch('scripts.guest_metadata.importlib.metadata.version',side_effect=PackageNotFoundError):
            expected,actual=dependency_versions()
        self.assertEqual(set(expected),set(actual))
        self.assertTrue(all(value is None for value in actual.values()))
        self.assertNotIn('colorama',actual)

    def test_root_lvm_partition_maps_to_whole_disk_once(self):
        disk={'name':'/dev/sda','type':'disk'}
        partition={'name':'/dev/sda3','type':'part','children':[disk]}
        tree=[{'name':'/dev/mapper/root','type':'lvm','children':[partition,copy.deepcopy(partition)]}]
        self.assertEqual(disk_names(tree),['sda'])
        tree[0]['children'].append({'name':'/dev/nvme0n1','type':'disk'})
        self.assertEqual(disk_names(tree),['nvme0n1','sda'])

    def test_different_monitor_identifiers_same_cadence(self):
        snapshots={'desktop':{'monitoring':dict(interface='ens37',device='nvme0n1',interval_s=1,pss_every_s=5)},
                   'server':{'monitoring':dict(interface='enp0s8',device='sda',interval_s=1,pss_every_s=5)}}
        mapping=monitoring_maps(snapshots)
        self.assertNotEqual(mapping['desktop']['device'],mapping['server']['device'])
        self.assertEqual(frozen_monitoring({'monitoring_by_os':mapping},'desktop'),mapping['desktop'])
        legacy={'monitoring':mapping['server']}
        self.assertEqual(frozen_monitoring(legacy,'server'),mapping['server'])
        snapshots['desktop']['monitoring']['interval_s']=2
        with self.assertRaisesRegex(ValueError,'cadence'):monitoring_maps(snapshots)

    def test_template_uses_owner_verified_connections_without_machine_ids(self):
        config=json.loads((ROOT/'scripts/local_config.example.json').read_text())
        self.assertEqual(config['host_only_interface'],'Ethernet 3')
        self.assertEqual(config['guests']['desktop']['ip'],'192.168.56.101')
        self.assertEqual(config['guests']['desktop']['ssh_user'],'desktop')
        self.assertEqual(config['guests']['server']['guest_repo'],'/home/server/OS_final')
        self.assertEqual(config['guests']['server']['guest_device'],'sda')
        self.assertEqual(config['guests']['desktop']['vm'],'UBUNTUDESKTOP')
        self.assertEqual(config['guests']['server']['vm'],'UBUNTUSERVER')
        text=json.dumps(config).lower()
        self.assertNotIn('macaddress',text);self.assertNotIn('uuid',text.split('"guests":')[1])
