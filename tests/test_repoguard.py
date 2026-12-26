import base64
import json
import os
import unittest
import urllib.request
import urllib.error
import subprocess
import sys
import tempfile
import time
import socket
from pathlib import Path
from unittest.mock import patch
from repoguard import audit, ReviewError, fixture_audit, repo_id, run_fixture_source, manifest_findings

ROOT=Path(__file__).resolve().parents[1]

class AuditTests(unittest.TestCase):
    def test_fixture_regression(self):
        report=fixture_audit()
        self.assertEqual(report["status"],"draft_ready")
        self.assertEqual(sum(not t["passed"] for t in report["tests"]["baseline"]),3)
        self.assertTrue(all(t["passed"] for t in report["tests"]["corrected"]))
        self.assertIn("-    return round(subtotal * (1 +",report["patch"])
        self.assertIn("+    return round(subtotal * (1 -",report["patch"])
        self.assertIn("(1 +", (ROOT/"fixtures"/"billing.py").read_text())

    def test_untrusted_source(self):
        with self.assertRaises(ReviewError): run_fixture_source("import os")

    def test_url_validation(self):
        self.assertEqual(repo_id("https://github.com/octocat/Hello-World"),"octocat/Hello-World")
        for value in ["file:///tmp/a","https://api.github.com/a/b","https://github.com@evil.test/a/b",
                      "https://github.com/a/..","https://github.com/a/b?ref=c","https://github.com/a/b#x",
                      "https://github.com/a/b/c","http://github.com/a/b","https://github.com/a/%2e%2e"]:
            with self.subTest(value=value), self.assertRaises(ReviewError): repo_id(value)

    def test_allowlist_before_network(self):
        with patch.dict(os.environ,{"REPOGUARD_ALLOWED_REPOS":""}), patch("repoguard.get_json") as get:
            with self.assertRaises(ReviewError): audit({"mode":"public","repository":"https://github.com/octocat/Hello-World"})
            get.assert_not_called()

    def test_reject_extra_fields(self):
        with self.assertRaises(ReviewError): audit({"mode":"fixture","command":"test"})
        with self.assertRaises(ReviewError): audit({"mode":"fixture","repository":"abc"})

    def test_mock_public_review_pinned_and_read_only(self):
        sha="a"*40
        manifest=base64.b64encode(b'{"dependencies":{"demo":"*"}}').decode()
        data=[{"private":False,"full_name":"octocat/Hello-World","default_branch":"main"},{"sha":sha},
              [{"name":"package.json","type":"file","size":30}],
              {"type":"file","encoding":"base64","content":manifest}]
        with patch.dict(os.environ,{"REPOGUARD_ALLOWED_REPOS":"octocat/Hello-World"}), patch("repoguard.get_json",side_effect=data) as get, patch("repoguard.run_fixture_source") as run:
            result=audit({"mode":"public","repository":"https://github.com/octocat/Hello-World"})
            self.assertEqual(result["commit"],sha)
            self.assertEqual(result["status"],"needs_review")
            self.assertEqual(len(result["findings"]),4)
            self.assertIsNone(result["patch"])
            self.assertIsNone(result["tests"])
            self.assertIn("?ref="+sha,get.call_args_list[2].args[0])
            self.assertIn("?ref="+sha,get.call_args_list[3].args[0])
            run.assert_not_called()

    def test_public_private_rejected(self):
        with patch.dict(os.environ,{"REPOGUARD_ALLOWED_REPOS":"octocat/Hello-World"}), patch("repoguard.get_json",return_value={"private":True,"full_name":"octocat/Hello-World"}) as get:
            with self.assertRaises(ReviewError): audit({"mode":"public","repository":"https://github.com/octocat/Hello-World"})
            self.assertEqual(get.call_count,1)

    def test_manifest_checks(self):
        self.assertEqual(manifest_findings({"scripts":{"test":"pytest"},"dependencies":{"a":"1.0.0"}}),[])
        self.assertEqual(len(manifest_findings({"dependencies":{"a":"latest"}})),2)

class HttpIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with socket.socket() as s:
            s.bind(("127.0.0.1",0))
            port=s.getsockname()[1]
        cls.url=f"http://127.0.0.1:{port}"
        cls.worker=subprocess.Popen([sys.executable,"server.py","--port",str(port)],cwd=ROOT,
                            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(60):
                try:
                    with urllib.request.urlopen(cls.url+"/health",timeout=.1) as r:
                        assert json.load(r)["status"]=="ok"
                        break
                except OSError:
                    time.sleep(.05)
            else: raise RuntimeError("Worker did not start")
        except BaseException:
            cls.worker.terminate()
            cls.worker.wait(timeout=5)
            raise

    @classmethod
    def tearDownClass(cls):
        cls.worker.terminate()
        cls.worker.wait(timeout=5)

    def post(self,path,payload):
        req=urllib.request.Request(self.url+path,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"},method="POST")
        with urllib.request.urlopen(req,timeout=5) as res:
            self.assertEqual(res.headers["Cache-Control"],"no-store")
            return json.load(res)

    def test_cross_site_http(self):
        req=urllib.request.Request(self.url+"/audit",data=b'{"mode":"fixture"}',
                                  headers={"Content-Type":"application/json","Origin":"https://evil.test"})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req,timeout=5)
        self.assertEqual(ctx.exception.code,403)
    def test_rebinding_http(self):
        req=urllib.request.Request(self.url+"/audit",data=b'{"mode":"fixture"}',
                                   headers={"Content-Type":"application/json","Host":"evil.test"})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req,timeout=5)
        self.assertEqual(ctx.exception.code,403)

    def test_fixture_http(self):
        self.assertEqual(self.post("/audit",{"mode":"fixture"})["status"],"draft_ready")
    def test_unscoped_http(self):
        self.assertEqual(self.post("/audit",{"mode":"public","repository":"https://github.com/a/b"})["status"],"rejected")

if __name__=="__main__": unittest.main()
