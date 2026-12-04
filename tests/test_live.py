"""SYNTHETIC loopback integration only. No OS comparison or capacity measurement."""
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from analysis.metrics import aggregate
from scripts.common import ROOT,write_json
from scripts.make_profile import make


@unittest.skipUnless(sys.platform=='linux','Gunicorn integration requires Linux')
class LiveTests(unittest.TestCase):
    def test_own_process_lifecycle(self):
        from unittest.mock import patch
        from scripts.server_control import start,stop,identity
        with tempfile.TemporaryDirectory(prefix='synthetic-lifecycle-') as temp:
            directory=Path(temp)
            # Production target validation remains private-host-only; this mock is test-only.
            with patch('scripts.server_control.target',return_value='http://127.0.0.1:8000'):
                pid=start('127.0.0.1',['127.0.0.1'],'127.0.0.0/8',directory)
                try:
                    self.assertIsNotNone(identity(pid))
                    self.assertEqual(os.getpgid(pid),pid)
                    with self.assertRaises(ValueError):start('127.0.0.1',['127.0.0.1'],'127.0.0.0/8',directory)
                finally:
                    stop(directory)
                    try:os.waitpid(pid,0)
                    except ChildProcessError:pass
                self.assertIsNone(identity(pid))

    def test_k6_semantic_failure_is_fail_fast(self):
        from http.server import BaseHTTPRequestHandler,HTTPServer
        import threading
        k6=os.environ.get('K6_BINARY') or shutil.which('k6')
        if not k6:self.skipTest('k6 not installed: semantic failure integration pending')
        class WrongProduct(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200);self.end_headers();self.wfile.write(b'<h1>Wrong synthetic fixture</h1>')
            def log_message(self,*args):pass
        server=HTTPServer(('127.0.0.1',8000),WrongProduct)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with tempfile.TemporaryDirectory(prefix='synthetic-failure-') as temp:
                directory=Path(temp);p=make('smoke',2,4,5,8)
                p['duration_s']=2;p['stages'][0]['duration_s']=2
                path=directory/'profile.json';write_json(path,p)
                env=dict(os.environ,PROFILE=str(path),GUEST_IP='127.0.0.1',ALLOWED_IPS='127.0.0.1',
                         RUN_ID='synthetic_failure',MODE='smoke',SYNTHETIC_LOOPBACK='1',
                         SUMMARY_PATH=str(directory/'summary.json'),K6_NO_USAGE_REPORT='true',
                         NO_PROXY='*',no_proxy='*',HTTP_PROXY='',HTTPS_PROXY='',ALL_PROXY='',
                         http_proxy='',https_proxy='',all_proxy='')
                result=subprocess.run([k6,'run','--out',f'json={directory}/raw.gz','workload/product_launch.js'],
                                      cwd=ROOT,env=env,capture_output=True,text=True,timeout=30)
                self.assertEqual(result.returncode,0,result.stderr)
                metrics=aggregate(directory/'raw.gz',p)
                self.assertGreaterEqual(metrics['started'],3)
                self.assertEqual(metrics['failure'],metrics['started'])
                self.assertEqual(metrics['http_requests'],metrics['all_sessions']['started'])
                self.assertEqual(metrics['failure_reasons']['semantic'],metrics['started'])
                self.assertEqual(metrics['success'],0)
                self.assertIsNone(metrics['p95_ms'])
                # Same synthetic handler with a slow first request tests the fixed timeout.
                original=WrongProduct.do_GET
                def slow(handler):
                    time.sleep(2.3)
                    try:original(handler)
                    except (BrokenPipeError,ConnectionResetError):pass
                WrongProduct.do_GET=slow
                env['SUMMARY_PATH']=str(directory/'timeout-summary.json')
                result=subprocess.run([k6,'run','--out',f'json={directory}/timeout.gz','workload/product_launch.js'],
                                      cwd=ROOT,env=env,capture_output=True,text=True,timeout=30)
                self.assertEqual(result.returncode,0,result.stderr)
                timed=aggregate(directory/'timeout.gz',p)
                self.assertEqual(timed['failure'],timed['started'])
                self.assertEqual(timed['failure_reasons']['timeout'],timed['started'])
                self.assertEqual(timed['unfinished'],0)
        finally:
            server.shutdown();server.server_close();thread.join(timeout=3)

    def test_gunicorn_workers_and_k6_if_available(self):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try:sock.bind(('127.0.0.1',8000))
            except OSError:self.skipTest('loopback port 8000 in use; refusing to kill listener')
        with tempfile.TemporaryDirectory(prefix='synthetic-loopback-') as temp:
            directory=Path(temp)
            with (directory/'gunicorn.log').open('w') as log:
                process=subprocess.Popen([sys.executable,'-m','gunicorn','-c','application/gunicorn.conf.py',
                                          '--bind','127.0.0.1:8000','application.app:app'],cwd=ROOT,
                                         stdout=log,stderr=log,start_new_session=True)
                try:
                    for _ in range(100):
                        try:
                            with urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=1) as response:
                                self.assertEqual(json.load(response),dict(status='ok'))
                            break
                        except OSError:
                            if process.poll() is not None:self.fail((directory/'gunicorn.log').read_text())
                            time.sleep(.1)
                    else:self.fail('Gunicorn did not start')
                    time.sleep(.3)
                    children=Path(f'/proc/{process.pid}/task/{process.pid}/children').read_text().split()
                    self.assertEqual(len(children),2)
                    def reserve(i):
                        body=dict(session_id=f'synthetic_{i}',sku='ORBIT-001',quantity=1)
                        request=urllib.request.Request('http://127.0.0.1:8000/reserve',json.dumps(body).encode(),
                                                       {'Content-Type':'application/json'})
                        with urllib.request.urlopen(request,timeout=2) as response:return json.load(response)
                    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                        responses=list(pool.map(reserve,range(24)))
                    self.assertEqual(len({r['session_id'] for r in responses}),24)
                    self.assertTrue(all(r['simulated'] and r['quoted_total_cents']==2400 for r in responses))
                    k6=os.environ.get('K6_BINARY') or shutil.which('k6')
                    if k6:
                        profile=make('smoke',5,10,10,20)
                        profile['duration_s']=2;profile['stages'][0]['duration_s']=2
                        path=directory/'synthetic-profile.json';write_json(path,profile)
                        env=dict(os.environ,PROFILE=str(path),GUEST_IP='127.0.0.1',ALLOWED_IPS='127.0.0.1',
                                 RUN_ID='synthetic_only',MODE='smoke',SYNTHETIC_LOOPBACK='1',
                                 SUMMARY_PATH=str(directory/'k6-summary.json'),K6_NO_USAGE_REPORT='true',
                                 NO_PROXY='*',no_proxy='*',HTTP_PROXY='',HTTPS_PROXY='',ALL_PROXY='',
                                 http_proxy='',https_proxy='',all_proxy='')
                        result=subprocess.run([k6,'run','--out',f'json={directory}/k6.json.gz','workload/product_launch.js'],
                                              cwd=ROOT,env=env,capture_output=True,text=True,timeout=30)
                        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
                        metrics=aggregate(directory/'k6.json.gz',profile)
                        self.assertGreaterEqual(metrics['started'],9)
                        self.assertEqual(metrics['started'],metrics['success'])
                        self.assertEqual(metrics['unfinished'],0)
                        self.assertEqual(metrics['failure'],0)
                        self.assertEqual(metrics['http_requests'],metrics['all_sessions']['success']*4)
                        # Even test mode cannot turn a public address into an allowed target.
                        env['GUEST_IP']='8.8.8.8';env['ALLOWED_IPS']='8.8.8.8'
                        rejected=subprocess.run([k6,'inspect','workload/product_launch.js'],cwd=ROOT,env=env,
                                                capture_output=True,text=True,timeout=10)
                        self.assertNotEqual(rejected.returncode,0)
                finally:
                    process.terminate()
                    try:process.wait(timeout=10)
                    except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
