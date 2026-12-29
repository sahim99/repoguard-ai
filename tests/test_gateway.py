import json,os,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app, validate_result, SLOTS
from repoguard import fixture_audit, ReviewError
class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{"VERCEL":"","REPOGUARD_USE_N8N":"","REPOGUARD_ENABLE_LOCAL_REVIEW":"","REPOGUARD_ALLOWED_REPOS":""})
        self.env.start()
        self.client=TestClient(app,base_url="http://localhost:8080")
    def tearDown(self):self.env.stop();self.client.close()
    def test_exact_paths(self):
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertEqual(self.client.get("/api/health").json()["configured_execution"],"python-worker")
        for p in ("/repoguard.py","/app.py","/docs/TEST_RESULTS.md","/fixtures/billing.py","/requirements.txt"):
            self.assertEqual(self.client.get(p).status_code,404)
    def test_fresh_execution(self):
        r=self.client.post("/api/run",json={"mode":"fixture"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers["cache-control"],"no-store")
        b=r.json()
        self.assertEqual(b["execution"],"python-worker")
        self.assertEqual(b["report"],fixture_audit())
        self.assertEqual(sum(not t["passed"] for t in b["report"]["tests"]["baseline"]),3)
        self.assertEqual(sum(t["passed"] for t in b["report"]["tests"]["corrected"]),4)
    def test_reject_arbitrary_payload(self):
        for v in [{"mode":"fixture","command":"test"},{"mode":"fixture","repository":"a/b"},{"mode":"public","repository":"https://github.com/a/b"},[],None]:
            with self.subTest(v=v):self.assertEqual(self.client.post("/api/run",json=v).status_code,422 if v is not None else 415)
    def test_parse_limits(self):
        for body in ['{"mode":"fixture","mode":"fixture"}','{"mode":NaN}','{"mode":"fixture"}x']:
            self.assertEqual(self.client.post("/api/run",content=body,headers={"Content-Type":"application/json"}).status_code,422)
        self.assertEqual(self.client.post("/api/run",content="x"*4097,headers={"Content-Type":"application/json"}).status_code,413)
        self.assertEqual(self.client.post("/api/run",content="x").status_code,415)
    def test_origin_boundary(self):
        self.assertEqual(self.client.post("/api/run",json={"mode":"fixture"},headers={"Origin":"https://other.test"}).status_code,403)
        self.assertEqual(self.client.post("/api/run",json={"mode":"fixture"},headers={"Sec-Fetch-Site":"same-site"}).status_code,403)
        self.assertEqual(self.client.post("/api/run",json={"mode":"fixture"},headers={"Origin":"http://localhost:8080"}).status_code,200)
    def test_n8n_configured_no_fallback(self):
        with patch.dict(os.environ,{"REPOGUARD_USE_N8N":"1"}),patch("app.from_n8n",side_effect=ReviewError("unavailable")),patch("app.audit") as fallback:
            r=self.client.post("/api/run",json={"mode":"fixture"})
            self.assertEqual(r.status_code,503);fallback.assert_not_called()
    def test_n8n_result_validation(self):
        with patch.dict(os.environ,{"REPOGUARD_USE_N8N":"1"}),patch("app.from_n8n",return_value={"mode":"fixture","status":"draft_ready"}):
            self.assertEqual(self.client.post("/api/run",json={"mode":"fixture"}).status_code,503)
        with patch.dict(os.environ,{"REPOGUARD_USE_N8N":"1"}),patch("app.from_n8n",return_value=fixture_audit()):
            self.assertEqual(self.client.post("/api/run",json={"mode":"fixture"}).json()["execution"],"n8n-private-webhook")
    def test_hosted_disables_local_optins(self):
        with patch.dict(os.environ,{"VERCEL":"1","REPOGUARD_USE_N8N":"1","REPOGUARD_ENABLE_LOCAL_REVIEW":"1","REPOGUARD_ALLOWED_REPOS":"a/b"}):
            b=self.client.get("/api/health").json()
            self.assertFalse(b["local_review"]);self.assertEqual(b["configured_execution"],"python-worker")
            self.assertEqual(self.client.post("/api/run",json={"mode":"public","repository":"https://github.com/a/b"}).status_code,422)
    def test_capacity_bound(self):
        SLOTS.acquire();SLOTS.acquire()
        try:self.assertEqual(self.client.post("/api/run",json={"mode":"fixture"}).status_code,429)
        finally:SLOTS.release();SLOTS.release()
if __name__=="__main__":unittest.main()
