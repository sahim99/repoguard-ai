"""CI-only real gateway -> actual n8n webhook -> loopback worker smoke."""
import json,os,subprocess,sys,socket,time,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parents[1]
with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
env={**os.environ,"REPOGUARD_USE_N8N":"1","REPOGUARD_ENABLE_LOCAL_REVIEW":"0","REPOGUARD_ALLOWED_REPOS":"","VERCEL":""}
p=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port),"--no-proxy-headers"],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
base=f"http://127.0.0.1:{port}"
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    for _ in range(60):
        try:
            with opener.open(base+"/api/health",timeout=.2) as r:h=json.load(r)
            assert h["configured_execution"]=="n8n-private-webhook";break
        except OSError:time.sleep(.15)
    else:raise RuntimeError("Gateway not ready")
    with opener.open(base+"/",timeout=3) as r:assert b"Run verified fixture" in r.read()
    req=urllib.request.Request(base+"/api/run",data=b'{"mode":"fixture"}',headers={"Content-Type":"application/json"},method="POST")
    with opener.open(req,timeout=55) as r:b=json.load(r)
    assert b["execution"]=="n8n-private-webhook"
    report=b["report"];assert report["status"]=="draft_ready"
    assert sum(not x["passed"] for x in report["tests"]["baseline"])==3
    assert sum(x["passed"] for x in report["tests"]["corrected"])==4
    assert "-    return round(subtotal * (1 +" in report["patch"]
    print("PASS actual gateway -> n8n webhook -> Python fixture worker -> validated evidence")
finally:
    p.terminate();p.wait(timeout=10)
