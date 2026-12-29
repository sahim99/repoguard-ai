# Verification report · 26 December 2026

| Check | Observed result |
| --- | --- |
| Python 3 standard-library unit and HTTP integration suite | 12/12 passed |
| Exported n8n Code node VM and workflow structure | 9 assertions passed |
| Actual bundled fixture execution | 3 of 4 baseline assertions failed; 4 of 4 corrected assertions passed |
| Worker HTTP integration | Actual loopback requests returned fixture and denied out-of-scope/cross-site/rebinding requests |
| Browser dashboard | Desktop 1440 x 1000 and mobile 390 x 844 passed: real saved artifact, stage click and replay, no horizontal viewport overflow, no JS errors or external requests |
| Public repository review | Tested with mocked GitHub API response; no real repository scan verified |
| n8n server runtime | **Passed** on GitHub Actions using n8n 2.23.4 in a disposable Docker container. CLI import and publish, restart, actual registered webhook and unsupported-field rejection verified. |
| Temporal/LLM | Not implemented; extension design only |
| GitHub remote write | No remote writes from the application. No PR creation or merge |

The fixture runner executes only the project's exact known source and proposed version in separate temporary Python processes; it does not execute remote code, install remote dependencies, or modify the original fixture. Subprocess checks are bounded and this is not a general sandbox for third-party code.

Reproduce:

    python -m unittest discover -s tests -v
    node tests/verify_workflow.mjs
    python repoguard.py > docs/fixture-report.json

With Playwright + Chromium installed:

    CHROMIUM_PATH=/path/to/chromium python tests/browser_smoke.py

After manually importing and activating the workflow in a private local n8n server, with the review worker running:

    python tests/n8n_smoke.py

## Actual runtime verification (26 December 2026)

[GitHub Actions run 51929862903](https://github.com/sahim99/repoguard-ai/actions/runs/51929862903) passed on commit `dd3e65397dc4fa72cb384a79c03208e5f0163965`. The job imported one workflow, published it, restarted the disposable n8n instance, and executed `tests/n8n_smoke.py` through the real loopback webhook. The fixture returned HTTP 200 with `draft_ready`, three failed baseline assertions, four passing corrected assertions, six stages and a patch. An unsupported command field returned HTTP 422 with `rejected`. The smoke process exited 0.

This verifies the bundled synthetic workflow in a private CI environment, not a public always-on n8n server, a live third-party repository audit, personal hands-on experience, or LLM/Temporal integration.


## 29 December 2026 gateway revision (local verification)

| Check | Observed result |
| --- | --- |
| Python backend + ASGI gateway unit and integration tests | 21/21 passed |
| n8n exported workflow code/contract assertions | 12/12 passed (VM) |
| Actual browser -> ASGI -> Python fixture worker | Fresh fixture, repeated runs, correct 3/4 failing baseline and 4/4 corrected checks; report replaced only after full validation |
| Desktop / mobile | 1440 × 1000 and 390 × 844 observed, no overflow/errors or external browser requests |
| Real authorized public metadata | Own public RepoGuard repository verified read-only at commit 261da3a4ba4808e9af6722462c9545069b4da9bb, no remote tests/patch |
| Denial | Unallowlisted repo rejected, previous valid report preserved |
| Docker Compose | YAML and private network configuration validated, Docker unavailable locally |
| New n8n gateway runtime | CI added; not yet verified until exact revision workflow succeeds |
| Vercel preview | Deployable configuration prepared; hosted runtime not yet verified |

Prior actual n8n webhook verification on the earlier revision remains historical evidence. No claim of a hosted n8n server or arbitrary repository repair.
