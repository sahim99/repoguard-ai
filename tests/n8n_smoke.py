"""Run after the worker is up and the imported workflow has been activated."""
import json
import urllib.request
import urllib.error

URL="http://127.0.0.1:5678/webhook/repoguard"

def request(payload):
    req=urllib.request.Request(URL,data=json.dumps(payload).encode(),
                               headers={"Content-Type":"application/json"},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=50) as r:
            return r.status,json.load(r)
    except urllib.error.HTTPError as r:
        return r.code,json.load(r)

code,r=request({"mode":"fixture"})
assert code==200 and r["status"]=="draft_ready", (code,r)
assert sum(not t["passed"] for t in r["tests"]["baseline"])==3
assert all(t["passed"] for t in r["tests"]["corrected"])
assert len(r["stages"])==6 and r["patch"]
code,rejected=request({"mode":"fixture","command":"not allowed"})
assert code==422 and rejected["status"]=="rejected",(code,rejected)
print("Actual n8n webhook smoke: fixture evidence and denied unsupported field verified")
