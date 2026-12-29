"""Verify the actual owner-local UI to Python worker, including metadata scope."""
from pathlib import Path
import os, subprocess, sys, time, socket
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
ARTIFACTS=Path(os.environ["REPOGUARD_ARTIFACT_DIR"]).resolve() if os.getenv("REPOGUARD_ARTIFACT_DIR") else None
if ARTIFACTS: ARTIFACTS.mkdir(parents=True,exist_ok=True)
with socket.socket() as s:
    s.bind(('127.0.0.1',0));port=s.getsockname()[1]
env={**os.environ,"REPOGUARD_ENABLE_LOCAL_REVIEW":"1","REPOGUARD_ALLOWED_REPOS":"sahim99/repoguard-ai","REPOGUARD_GITHUB_TRANSPORT":"managed-curl","REPOGUARD_USE_N8N":"","VERCEL":""}
proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port),"--no-proxy-headers"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    import urllib.request
    url=f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            urllib.request.urlopen(url+"/api/health",timeout=.2).close();break
        except OSError:time.sleep(.15)
    else:raise RuntimeError("Gateway unavailable")
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None,headless=True,args=["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"])
        errors=[];requests=[]
        for w,h in [(1440,1000),(390,844)]:
            page=b.new_page(viewport={"width":w,"height":h},accept_downloads=True)
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:requests.append(r.url))
            page.goto(url,wait_until="networkidle")
            page.locator("#run-now").wait_for()
            assert page.locator("#run-now").is_enabled()
            assert "Gateway ready" in page.locator("#backend-state").inner_text()
            page.locator("#run-now").click()
            page.get_by_text("FRESH BACKEND RUN",exact=True).wait_for(timeout=15000)
            assert page.locator("#baseline").inner_text()=="3/4"
            assert page.locator("#corrected").inner_text()=="4/4"
            assert page.locator("#stages button").count()==6
            assert "Python worker completed" in page.locator("#backend-state").inner_text()
            page.locator("#run-now").click()
            page.wait_for_function("document.querySelector('#run-now').disabled===false")
            assert page.locator("#stages button").count()==6
            assert page.locator("#tests tr").count()==4
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if w==1440:
                if ARTIFACTS:page.screenshot(path=str(ARTIFACTS/"v2-live-dashboard.png"),full_page=True)
                # Our own repository is allowlisted; no remote code or patch.
                page.locator("#repository").fill("https://github.com/sahim99/repoguard-ai")
                page.locator("#review-now").click()
                page.get_by_text("PUBLIC METADATA · OWNER-ALLOWLISTED",exact=True).wait_for(timeout=50000)
                assert page.locator("#decision").inner_text()=="Needs review"
                assert page.locator("#diff").inner_text()=="No repository code was executed or modified."
                assert page.locator("#tests tr").count()==1
                if ARTIFACTS:page.screenshot(path=str(ARTIFACTS/"v2-public-review.png"),full_page=True)
                page.locator("#repository").fill("https://github.com/not-allowed/not-allowed")
                page.locator("#review-now").click()
                page.wait_for_function("document.querySelector('#backend-state').textContent.includes('Run failed')")
                assert page.locator("#decision").inner_text()=="Needs review"
                page.locator("#run-now").click()
                page.get_by_text("SYNTHETIC FIXTURE · EXECUTED NOW",exact=True).wait_for(timeout=15000)
                assert page.locator("#tests tr").count()==4
                if ARTIFACTS:page.locator("#evidence").screenshot(path=str(ARTIFACTS/"v2-live-evidence.png"))
                if ARTIFACTS:page.locator("#patch").screenshot(path=str(ARTIFACTS/"v2-live-patch.png"))
            page.close()
        assert not errors,errors
        assert all(x.startswith(url) or x.startswith("blob:") for x in requests),requests
        b.close()
    print("PASS: actual browser-to-backend fresh fixture desktop/mobile, repeated run, owner repository metadata, denial preserves last evidence, no external browser requests/errors.")
finally:
    proc.terminate();proc.wait(timeout=10)
