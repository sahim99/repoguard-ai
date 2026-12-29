"""Optional real browser smoke; requires Playwright and a Chromium executable."""
import http.server
import os
import threading
from functools import partial
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
handler=partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT/"docs"))
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}"
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None,
                                    args=["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"])
        for w,h in [(1440,1000),(390,844)]:
            page=browser.new_page(viewport={"width":w,"height":h},reduced_motion="reduce")
            failures=[]; foreign=[]
            page.on("pageerror",lambda e:failures.append(str(e)))
            page.on("request",lambda r:foreign.append(r.url) if not r.url.startswith(url) else None)
            page.goto(url)
            page.locator("#corrected").wait_for()
            page.wait_for_function("document.querySelector('#corrected').textContent === '4/4'")
            assert page.locator("#baseline").inner_text()=="3/4"
            assert page.locator("#decision").inner_text()=="Draft ready"
            assert page.locator(".stage").count()==6
            assert page.locator("#tests tr").count()==4
            assert "(1 -" in page.locator("#diff").inner_text()
            assert not page.locator("#error").is_visible()
            page.wait_for_function("document.querySelector('#backend-state').textContent.includes('Recorded demo only')")
            assert page.locator("#run-now").is_disabled()
            page.locator(".stage").nth(2).click()
            assert "3/4" in page.locator("#stage-detail").inner_text()
            page.locator("#replay").click()
            page.wait_for_function("document.querySelector('#replay-status').textContent === 'Replay complete'")
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            assert not failures,failures
            assert not foreign,foreign
            print(f"PASS {w}x{h}: actual fixture report, stage control, replay, no overflow/errors/external requests")
            page.close()
        browser.close()
finally: server.shutdown()
