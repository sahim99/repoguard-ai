"""Deployable RepoGuard web gateway. Public scope: bundled trusted fixture only.

Local operator may opt in to allowlisted public metadata review and n8n.
No arbitrary code, shell command, remote write, unauthenticated private repo,
or external LLM execution is accepted.
"""
from __future__ import annotations
import json, os, re, threading, time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError
from fastapi import FastAPI, Request as WebRequest
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from repoguard import audit, ReviewError, NoRedirect, repo_id, allowlist

ROOT=Path(__file__).resolve().parent
MAX_BODY=4096
MAX_REPORT=120_000
SLOTS=threading.BoundedSemaphore(2)
app=FastAPI(title="RepoGuard review gateway",docs_url=None,redoc_url=None,openapi_url=None)

def config():
    hosted=bool(os.getenv("VERCEL"))
    return {
        "local_review":not hosted and os.getenv("REPOGUARD_ENABLE_LOCAL_REVIEW")=="1",
        "n8n":not hosted and os.getenv("REPOGUARD_USE_N8N")=="1",
        "hosted":hosted,
    }

def response(status, data):
    return JSONResponse(data,status_code=status,headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"})

def fail(status, reason):
    return response(status,{"status":"rejected" if status<500 else "unavailable","reason":reason})

def local_client(req):
    host=req.headers.get("host","").lower()
    return (req.client is not None and req.client.host in {"127.0.0.1","::1"}
        and re.fullmatch(r"(?:127\.0\.0\.1|localhost|\[::1\])(?::[0-9]{1,5})?",host) is not None
        and not any(req.headers.get(h) for h in ("forwarded","x-forwarded-for","x-forwarded-host","x-forwarded-proto")))

def same_origin(req):
    if req.headers.get("sec-fetch-site","").lower() in {"cross-site","same-site"}:
        return False
    origin=req.headers.get("origin")
    if not origin: return True  # CLI server-to-server allowed; no credential on public fixture.
    try:
        p=urlsplit(origin)
        return p.scheme in {"http","https"} and p.netloc.lower()==req.headers.get("host","").lower() and not p.path and not p.query and not p.fragment
    except ValueError: return False

def strict_object(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:raise ValueError("Duplicate JSON member")
        obj[k]=v
    return obj

def validate_payload(body, local_allowed):
    try: value=json.loads(body.decode("utf-8"),object_pairs_hook=strict_object,parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError,UnicodeError): raise ReviewError("Invalid JSON object.") from None
    if not isinstance(value,dict):raise ReviewError("JSON object required.")
    if value=={"mode":"fixture"}:return value
    if set(value)=={"mode","repository"} and value.get("mode")=="public":
        if not local_allowed:raise ReviewError("Public repository review is owner-local and opt-in only.")
        repo=repo_id(value["repository"])
        if repo.lower() not in allowlist():raise ReviewError("Repository is not on the local operator's explicit allowlist.")
        return value
    raise ReviewError("Use fixture mode or an explicitly allowlisted owner-local public repository.")

def from_n8n(payload):
    # Fixed destination in the same private runtime, never derived from user input.
    opener=build_opener(ProxyHandler({}),NoRedirect())
    req=Request("http://127.0.0.1:5678/webhook/repoguard",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","Accept":"application/json"},method="POST")
    try:
        with opener.open(req,timeout=46) as res:
            raw=res.read(MAX_REPORT+1)
    except HTTPError as err:
        if err.code!=422:raise ReviewError("n8n webhook unavailable.") from None
        raw=err.read(MAX_REPORT+1)
    except Exception:raise ReviewError("n8n webhook unavailable.") from None
    if len(raw)>MAX_REPORT:raise ReviewError("n8n report exceeds allowed size.")
    try: report=json.loads(raw)
    except ValueError:raise ReviewError("n8n report invalid.") from None
    return report

def validate_result(report, expected_mode):
    if not isinstance(report,dict) or report.get("status") not in {"draft_ready","needs_review"} or report.get("mode")!=expected_mode:
        raise ReviewError("Review did not return a valid report.")
    stages=report.get("stages")
    if not isinstance(stages,list) or len(stages)!=6 or any(not isinstance(x,dict) or not isinstance(x.get("name"),str) or not isinstance(x.get("detail"),str) for x in stages):
        raise ReviewError("Review stage contract invalid.")
    if expected_mode=="fixture":
        t=report.get("tests")
        if not isinstance(t,dict) or not isinstance(t.get("baseline"),list) or not isinstance(t.get("corrected"),list) or not t["baseline"] or len(t["baseline"])!=len(t["corrected"]) or not isinstance(report.get("patch"),str):
            raise ReviewError("Fixture test contract invalid.")
        for column in (t["baseline"],t["corrected"]):
            if any(not isinstance(x,dict) or type(x.get("passed")) is not bool for x in column):
                raise ReviewError("Fixture assertion contract invalid.")
    elif report.get("tests") is not None or report.get("patch") is not None:
        raise ReviewError("Read-only metadata report cannot contain remote patch/tests.")
    if len(json.dumps(report).encode())>MAX_REPORT:raise ReviewError("Review report exceeds allowed size.")
    return report

def execute(payload, use_n8n):
    acquired=SLOTS.acquire(blocking=False)
    if not acquired:return 429,{"status":"unavailable","reason":"Review worker busy. Retry after current run."}
    started=time.monotonic()
    try:
        report=from_n8n(payload) if use_n8n else audit(payload)
        report=validate_result(report,payload["mode"])
        return 200,{"status":"ok","execution":"n8n-private-webhook" if use_n8n else "python-worker","elapsed_ms":round((time.monotonic()-started)*1000),"report":report}
    except ReviewError:
        return 503,{"status":"unavailable","reason":"Configured review route did not return valid evidence. No fallback or result inferred."}
    except Exception:
        return 503,{"status":"unavailable","reason":"Review failed; no result inferred."}
    finally:SLOTS.release()

@app.get("/api/health")
async def health(req:WebRequest):
    c=config()
    return response(200,{"status":"ok","scope":"bundled fixture; local opt-in metadata only","local_review":bool(c["local_review"] and local_client(req)),"configured_execution":"n8n-private-webhook" if c["n8n"] else "python-worker","note":"Health is gateway readiness, not proof of downstream execution."})

@app.post("/api/run")
async def run(req:WebRequest):
    if not same_origin(req):return fail(403,"Same-origin requests only.")
    if req.headers.get("content-type","").split(";",1)[0].strip().lower()!="application/json":return fail(415,"Expected application/json.")
    raw=bytearray()
    try:
        async for chunk in req.stream():
            if len(raw)+len(chunk)>MAX_BODY:return fail(413,"Request too large.")
            raw.extend(chunk)
    except Exception:return fail(400,"Incomplete request body.")
    c=config()
    try:
        payload=validate_payload(raw,c["local_review"] and local_client(req))
    except ReviewError as e:return fail(422,str(e))
    status,obj=await run_in_threadpool(execute,payload,c["n8n"])
    return response(status,obj)

# Exact fixed routes. Never serve arbitrary files or expose source/config/keys.
@app.get("/")
def home():return FileResponse(ROOT/"docs"/"index.html",headers={"Cache-Control":"no-store"})
@app.get("/app.js")
def js():return FileResponse(ROOT/"docs"/"app.js",media_type="text/javascript",headers={"Cache-Control":"no-store"})
@app.get("/style.css")
def css():return FileResponse(ROOT/"docs"/"style.css",media_type="text/css",headers={"Cache-Control":"no-store"})
@app.get("/fixture-report.json")
def fixture():return FileResponse(ROOT/"docs"/"fixture-report.json",media_type="application/json",headers={"Cache-Control":"no-store"})
