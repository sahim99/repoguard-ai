"""Read-only GitHub metadata reviewer and a proven synthetic repair demonstration."""
from __future__ import annotations

import base64
import difflib
import json
import os
import re
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9_.-]{1,100}\Z")
SHA = re.compile(r"[a-f0-9]{40}\Z")
FILE_LIMIT = 65_536
MAX_API = 300_000
BUGGY = '"""Synthetic invoice math used only to demonstrate a reproducible repair."""\n\ndef discounted_total(subtotal, discount_percent):\n    return round(subtotal * (1 + discount_percent / 100), 2)\n'
CORRECTED = BUGGY.replace("(1 + discount_percent", "(1 - discount_percent")
TEST_HARNESS = """
import json, runpy
from pathlib import Path
f = runpy.run_path(str(Path(__file__).with_name("billing.py")))["discounted_total"]
cases = [(100,10,90.0),(200,0,200.0),(50,100,0.0),(12.34,5,11.72)]
out = [{"name": f"subtotal={a}, discount={b}%", "expected": c, "actual": f(a,b), "passed": f(a,b)==c} for a,b,c in cases]
print(json.dumps(out))
"""
class ReviewError(Exception):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ReviewError("Redirect refused")

def repo_id(value):
    if not isinstance(value, str) or len(value) > 180:
        raise ReviewError("Use a plain https://github.com/OWNER/REPO URL.")
    prefix = "https://github.com/"
    if not value.startswith(prefix):
        raise ReviewError("Only exact HTTPS github.com repository URLs are accepted.")
    repo = value[len(prefix):].removesuffix("/")
    if not REPO.fullmatch(repo) or repo.split("/")[1] in {".", ".."}:
        raise ReviewError("Invalid owner/repository format; no query, fragment, ref or traversal.")
    return repo

def allowlist():
    return {x.strip().lower() for x in os.environ.get("REPOGUARD_ALLOWED_REPOS", "").split(",") if x.strip()}

def get_json(path):
    if not path.startswith("/repos/") or "://" in path:
        raise ReviewError("Invalid API route")
    url = "https://api.github.com" + path
    # Explicit operator opt-in for restricted environments with a managed TLS
    # HTTP transport. Never follows redirects, uses a fixed provider origin,
    # sends no credentials and receives a bounded public JSON response.
    if os.getenv("REPOGUARD_GITHUB_TRANSPORT")=="managed-curl":
        try:
            res=subprocess.run(["curl","--proto","=https","--fail","--silent","--show-error","--max-time","12","--max-filesize",str(MAX_API),"-H","Accept: application/vnd.github+json","-H","User-Agent: repoguard-readonly-demo","-H","X-GitHub-Api-Version: 2022-11-28","--write-out","\n%{http_code}","--",url],capture_output=True,timeout=15,check=True)
            data,code=res.stdout.rsplit(b"\n",1)
            if code!=b"200" or len(data)>MAX_API:raise ReviewError("GitHub read unavailable; no review result inferred.")
            return json.loads(data)
        except (OSError,ValueError,subprocess.SubprocessError) as error:
            raise ReviewError("GitHub read unavailable; no review result inferred.") from error
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
                                         urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request = urllib.request.Request(url, headers={"Accept":"application/vnd.github+json",
                                                   "User-Agent":"repoguard-readonly-demo",
                                                   "X-GitHub-Api-Version":"2022-11-28"}, method="GET")
    try:
        with opener.open(request, timeout=8) as response:
            raw = response.read(MAX_API + 1)
            if len(raw) > MAX_API:
                raise ReviewError("API response exceeds the review limit")
            return json.loads(raw)
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError, OSError) as error:
        raise ReviewError("GitHub read unavailable; no review result inferred.") from error

def stage(name, status, detail):
    return {"name":name,"status":status,"detail":detail}

def finding(rule, file, detail, severity="review"):
    return {"rule":rule,"file":file,"detail":detail,"severity":severity}

def manifest_findings(package):
    if not isinstance(package, dict):
        return [finding("manifest-format", "package.json", "Non-object manifest; inspect manually.")]
    findings = []
    scripts = package.get("scripts")
    if not isinstance(scripts,dict) or not isinstance(scripts.get("test"),str) or not scripts["test"].strip():
        findings.append(finding("test-entrypoint", "package.json", "No nonempty test script declared."))
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        dependencies = package.get(section, {})
        if isinstance(dependencies,dict):
            for name, version in sorted(dependencies.items())[:100]:
                if isinstance(name,str) and isinstance(version,str) and version.strip() in {"*","latest"}:
                    findings.append(finding("unbounded-dependency", "package.json", "Unbounded version declaration; review dependency pinning."))
                    break
    return findings

def run_fixture_source(source):
    # No input code can reach this function: allow only exact authored strings.
    if source not in (BUGGY, CORRECTED):
        raise ReviewError("Untrusted code execution prohibited")
    with tempfile.TemporaryDirectory(prefix="repoguard-fixture-") as d:
        path = Path(d)
        (path / "billing.py").write_text(source, encoding="utf-8")
        (path / "verify.py").write_text(TEST_HARNESS, encoding="utf-8")
        process = subprocess.run([sys.executable,"-I","-S",str(path/"verify.py")],
                                 cwd=d,env={"PATH":os.defpath,"PYTHONUTF8":"1"},
                                 stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=3,check=True)
        return json.loads(process.stdout)

def fixture_audit():
    source = (ROOT/"fixtures"/"billing.py").read_text(encoding="utf-8")
    if source != BUGGY:
        raise ReviewError("Bundled fixture differs from the verified original. Refusing execution.")
    package = json.loads((ROOT/"fixtures"/"package.json").read_text(encoding="utf-8"))
    before, after = run_fixture_source(source), run_fixture_source(CORRECTED)
    fail = sum(not t["passed"] for t in before)
    passed = sum(t["passed"] for t in after)
    patch = "".join(difflib.unified_diff(source.splitlines(True), CORRECTED.splitlines(True),
                                        fromfile="a/fixtures/billing.py",tofile="b/fixtures/billing.py"))
    verified = fail > 0 and passed == len(after)
    return {"mode":"fixture","status":"draft_ready" if verified else "needs_review",
            "repository":"synthetic/billing-demo","coverage":"Trusted synthetic billing fixture + Node manifest; not a security audit.",
            "stages":[stage("Intake", "passed","Bundled authored fixture only."),
                      stage("Review", "passed","Static manifest review; exact known source verified."),
                      stage("Reproduce", "passed",f"{fail}/{len(before)} baseline failures reproduced."),
                      stage("Propose", "passed","Deterministic one-line correction prepared; original unchanged."),
                      stage("Verify", "passed" if verified else "needs_review",f"{passed}/{len(after)} corrected assertions passed."),
                      stage("Handoff","review","Draft only. No push, merge or deploy.")],
            "findings":[finding("fixture-discount-sign","fixtures/billing.py:4",
                                "Adding the percentage increases the invoice instead of applying a discount.","bug"),*manifest_findings(package)],
            "tests":{"baseline":before,"corrected":after,"scope":"exact bundled code in temporary isolated Python processes"},
            "patch":patch,"draft_pr":{"title":"Fix discount calculation in synthetic invoice fixture",
            "body":f"Corrects discount sign. Reproduced {fail} failing assertions; {passed}/{len(after)} pass in the proposed version. This is an evidence report only; review the diff before applying."},
            "limitations":["No LLM, live deployment or remote code execution.","No write or PR creation. No vulnerability guarantee."]}

def public_audit(repo):
    if repo.lower() not in allowlist():
        raise ReviewError("Repository is not on the local operator's explicit allowlist.")
    prefix = "/repos/" + "/".join(urllib.parse.quote(x, safe="") for x in repo.split("/"))
    metadata = get_json(prefix)
    if not isinstance(metadata,dict) or metadata.get("private") is not False or not isinstance(metadata.get("full_name"),str) or metadata["full_name"].lower()!=repo.lower():
        raise ReviewError("Repository is not verified public.")
    ref = metadata.get("default_branch")
    if not isinstance(ref,str) or not 1<=len(ref)<=250:
        raise ReviewError("Default branch unavailable.")
    commit = get_json(prefix + "/commits/" + urllib.parse.quote(ref,safe=""))
    sha = commit.get("sha") if isinstance(commit,dict) else None
    if not isinstance(sha,str) or not SHA.fullmatch(sha):
        raise ReviewError("Immutable commit could not be verified.")
    query = "?ref=" + sha
    root = get_json(prefix + "/contents" + query)
    if not isinstance(root,list):
        raise ReviewError("Root directory listing unavailable.")
    names = {item.get("name"):item for item in root if isinstance(item,dict) and isinstance(item.get("name"),str)}
    findings = []
    if not any(name.lower().startswith("readme") for name in names):
        findings.append(finding("root-documentation","repository root","No README in the returned root listing."))
    if not any(name.lower().startswith("license") for name in names):
        findings.append(finding("root-license","repository root","No LICENSE file in the returned root listing; check actual licensing manually."))
    manifest = names.get("package.json")
    checked = False
    if manifest and manifest.get("type")=="file" and isinstance(manifest.get("size"),int) and 0<=manifest["size"]<=FILE_LIMIT:
        obj=get_json(prefix+"/contents/package.json"+query)
        if not isinstance(obj,dict) or obj.get("encoding")!="base64" or obj.get("type")!="file":
            raise ReviewError("Manifest content unavailable.")
        encoded=obj.get("content")
        if not isinstance(encoded,str) or len(encoded)>FILE_LIMIT*2:
            raise ReviewError("Manifest content exceeds the review limit.")
        try:
            raw=base64.b64decode("".join(encoded.split()),validate=True)
            if len(raw)>FILE_LIMIT:
                raise ReviewError("Manifest content exceeds the review limit.")
            findings.extend(manifest_findings(json.loads(raw)))
            checked = True
        except (ValueError,UnicodeError):
            findings.append(finding("manifest-format","package.json","Manifest could not be parsed; manual review required."))
    return {"mode":"public","status":"needs_review","repository":repo,"commit":sha,
            "coverage":"Public GitHub metadata and root listing; package.json reviewed only when bounded and parseable.",
            "stages":[stage("Intake","passed","Explicit allowlist and public repository verified."),
                      stage("Review","passed",f"Read-only root metadata; package manifest parsed: {checked}."),
                      stage("Reproduce","skipped","Remote repository code is never executed."),
                      stage("Propose","skipped","No automated remote code patch."),
                      stage("Verify","skipped","Remote tests never run."),
                      stage("Handoff","review","Manual-review report only.")],
            "findings":findings,"tests":None,"patch":None,
            "draft_pr":{"title":"Read-only repository maintenance review","body":"Review the bounded observations manually. Absence of findings is not evidence of security."},
            "limitations":["No source checkout or dependency installation.","Not a full code or security audit. No LLM, PR creation or external writes."]}

def audit(payload):
    if not isinstance(payload,dict) or set(payload)-{"mode","repository"}:
        raise ReviewError("Request object accepts only mode and repository.")
    if payload.get("mode")=="fixture" and "repository" not in payload:
        return fixture_audit()
    if payload.get("mode")=="public":
        return public_audit(repo_id(payload.get("repository")))
    raise ReviewError("Use fixture mode or an explicitly allowlisted public repository.")

if __name__=="__main__":
    print(json.dumps(fixture_audit(),indent=2))
