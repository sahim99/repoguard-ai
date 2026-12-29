# RepoGuard AI / review before repair

An **AI-assisted repository maintenance portfolio project**. A real browser-to-backend workflow reproduces a known defect in a trusted synthetic billing fixture, proposes a bounded correction, reruns its assertions, and returns a draft review report. The execution engine is deterministic. LLM orchestration, remote code execution, arbitrary patch generation, and GitHub PR writes are not implemented.

- **Public recorded demo:** https://sahim99.github.io/repoguard-ai/
- **Executable gateway:** FastAPI, browser UI and Python worker; optional private n8n workflow. The dashboard labels recorded reports and freshly executed responses separately and does not silently substitute a fixture for a failed live request.
- **Public repository metadata review:** owner-local explicitly allowlisted public GitHub repos only, immutable commit lookup, root metadata and bounded manifest. This is not a security audit, remote test run or patch.

## Start the executable web app locally

Python 3.12:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8080 --no-proxy-headers
```

Open http://127.0.0.1:8080 and click **Run verified fixture**. The browser calls `POST /api/run`; the worker runs the exact original and corrected fixture in separate temporary Python processes. No file in the repository is changed. Output includes the three failing baseline assertions, four corrected passes, unified diff, and human review handoff.

`GET /api/health` reports gateway configuration, not completed downstream execution. The public hosted mode, including Vercel, accepts only `{"mode":"fixture"}`; it does not execute uploaded or remote code, access private repos, or create branches or PRs. The public GitHub Pages UI continues to work as a recorded offline artifact and disables fresh execution when the gateway is absent.

### Optional private allowlisted metadata review

Run the local gateway with explicit owner opt-in and exact trusted public repo identifiers:

```sh
REPOGUARD_ENABLE_LOCAL_REVIEW=1 REPOGUARD_ALLOWED_REPOS=sahim99/repoguard-ai \
python -m uvicorn app:app --host 127.0.0.1 --port 8080 --no-proxy-headers
```

Enter the allowlisted GitHub URL. The worker fetches public metadata, the default-branch commit SHA, root entries and bounded package manifest from the fixed official GitHub API. Requests for other repos are rejected before network access; no remote code executes. Local review requires loopback, rejects forwarded and cross-site requests, and is forcibly disabled on Vercel. In restricted managed environments where direct network DNS is unavailable, explicitly set `REPOGUARD_GITHUB_TRANSPORT=managed-curl` to use the permitted system HTTPS transport. It sends no credentials, validates exact provider origin, disables redirects and bounds response bytes. Default uses direct verified TLS.

### Optional private n8n orchestration

The n8n Community Edition runtime is source-available under its own license. Import `workflow/repoguard.json` into n8n 2.23.4, start/publish the webhook, and run the Python worker using `python server.py`. Keep both servers private (loopback only). Then set `REPOGUARD_USE_N8N=1` on the gateway. It calls only the fixed loopback webhook and validates the response. An unavailable n8n server is an explicit failure; the gateway does not fall back to direct execution without notice.

A Linux owner-local Docker Compose setup is included. Before starting, generate a private random n8n encryption key and store in a gitignored `.env` at mode 0600:

```sh
umask 077
printf 'N8N_ENCRYPTION_KEY=%s\n' "$(python -c 'import secrets; print(secrets.token_hex(32))')" > .env
docker compose up -d --build
```

Open the n8n editor on http://127.0.0.1:5678, securely set up the local owner, import/publish the workflow, then open http://127.0.0.1:8080. No production port publication, no Docker socket, no remote code execution, and n8n SSRF protection remains enabled with only the pinned loopback destination exception. The compose file uses Linux host networking; it has been syntax/configuration checked but not started on this computer (Docker unavailable). Never expose n8n editor, worker, or private metadata route directly to the public internet. Persistent n8n state is a private named volume; use `docker compose down` rather than deleting the volume if you want to preserve it.

## Deployment

- **GitHub Pages:** main branch `docs/` is only a saved evidence viewer.
- **Vercel:** import the gateway revision into a preview project with FastAPI as framework (root `app.py`, pinned requirements, `vercel.json`). No custom UI build required. Verify `/api/health`, fresh fixture from the browser, denied unsupported payloads and evidence download. This stateless route is Python-only; **it does not host an always-on n8n instance**. Hobby plan quotas and eligibility apply. Never enable paid capacity without the owner's decision.
- **Private VM or authorized container host:** Linux Docker Compose connects the actual n8n instance and Python worker. Always-on cloud hosting may cost money; no free quota or uptime promise.
- **Supabase:** ordinary Postgres compute/database/Edge Functions do not run this Python+n8n stack. Separate Compute private alpha is conditional; no account upgrade or spending required.

## Verification

```sh
python -m unittest discover -s tests -v
node tests/verify_workflow.mjs
python repoguard.py
CHROMIUM_PATH=/path/to/chromium python tests/browser_smoke.py
CHROMIUM_PATH=/path/to/chromium python tests/live_browser_smoke.py
```

Browser tests require Playwright/Chromium. The live smoke checks the owner's public RepoGuard metadata through verified TLS; it requires Internet access. The ordinary backend test suite mocks remote APIs and never runs remote code. The disposable Docker workflow CI verifies the bundled fixture via the real registered n8n webhook. See [verification evidence](docs/TEST_RESULTS.md) for what was actually observed.

**Non-goals:** arbitrary repository execution, penetration testing, production security guarantees, unattended code modifications, automated external PR creation, and LLM/Temporal integration. Future work may add model-assisted explanation, separately authorized isolated code sandboxes and approval-gated change workflows. The project does not imply previous n8n employment experience.
