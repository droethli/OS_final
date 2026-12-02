import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts.server_control import stop


class LifecycleSafetyTests(unittest.TestCase):
    def test_guest_cleanup_cannot_touch_existing_invocation(self):
        from scripts.guest_run import main
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            directory=root/'data/raw/smoke/test/pair/desktop-run'
            directory.mkdir(parents=True)
            path=directory/'guest-lifecycle.json'
            path.write_text(json.dumps(dict(synthetic=True,invocation_id='original')))
            original=path.read_bytes()
            argv=['guest_run','finish','--phase','smoke','--experiment','test','--pair','pair',
                  '--run','run','--os','desktop','--invocation','different']
            with patch('scripts.guest_run.ROOT',root),patch('sys.argv',argv),patch('scripts.guest_run.stop') as stopping:
                with self.assertRaisesRegex(ValueError,'another invocation'):main()
                stopping.assert_not_called()
            self.assertEqual(path.read_bytes(),original)

    def test_reused_pid_is_not_signalled(self):
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp)
            (directory/'app-state.json').write_text(json.dumps(dict(pid=12345,start_ticks='old')))
            with patch('scripts.server_control.identity',return_value='new'), patch('os.killpg',create=True) as kill:
                with self.assertRaisesRegex(ValueError,'PID identity changed'):stop(directory)
                kill.assert_not_called()

    def test_absent_process_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp)
            (directory/'app-state.json').write_text(json.dumps(dict(pid=12345,start_ticks='old')))
            with patch('scripts.server_control.identity',return_value=None), patch('os.killpg',create=True) as kill:
                stop(directory);stop(directory);kill.assert_not_called()
