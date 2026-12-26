# RepoGuard AI / review before repair

A small **AI-assisted portfolio project** exploring safe repository-maintenance automation with n8n and an evidence-first Python worker. It is an original implementation of a practical software QA handoff, not an autonomous agent that can modify someone's repository. The current engine is deterministic; the AI/Temporal extensions are explicitly future work.

## What it does

1. Accepts a fixture-mode request via an n8n webhook and validates the input.
2. Runs a bounded read-only review worker on loopback.
3. Reproduces a known defect in an authored synthetic billing function in an isolated temporary process.
4. Prepares a unified diff that fixes the sign in a discount calculation; runs four assertions on the original and the proposed version.
5. Returns a structured draft PR report for human review. No push, branch creation, PR, merge or deployment occurs.

A restricted public repository mode uses the official GitHub API to inspect a verified public repo's default-branch commit, root listing and bounded package.json. The operator must first list exact OWNER/REPO identifiers in **REPOGUARD_ALLOWED_REPOS**. This mode never clones a repo, runs its scripts, installs its dependencies, applies fixes or probes deployed systems. Missing/unbounded dependency declarations, documentation, or test entry points are *observations*, not vulnerability findings.

## Run locally (no paid service or API key)

Requires Python 3.10+ and a supported Node.js version for n8n. The worker/fixture tests use Python's standard library only. n8n Community Edition is self-hostable and source-available under n8n's own fair-code license; that is separate from this project's MIT license.

Open two terminals in the repo:

    python server.py

    npx n8n@2.23.4 start

Open http://localhost:5678, complete n8n's local first-time user setup, import workflow/repoguard.json, and start **Listen for test event** on the webhook. In a third terminal:

    curl -X POST http://localhost:5678/webhook-test/repoguard \
      -H 'Content-Type: application/json' \
      -d '{"mode":"fixture"}'

To reuse continuously, activate/publish the imported workflow and use /webhook/repoguard. Keep both servers private; do not expose the webhook publicly. If Node/n8n's internal network safeguards block loopback, do not disable them globally; consult its documentation and keep the deployment private. The workflow's HTTP node is fixed to the worker URL, not user-controlled.

To test the worker without n8n:

    curl -X POST http://127.0.0.1:8765/audit \
      -H 'Content-Type: application/json' \
      -d '{"mode":"fixture"}'

Local-only public metadata review is optional: set REPOGUARD_ALLOWED_REPOS to a comma-separated explicit authorized list before starting the worker. Then send {"mode":"public","repository":"https://github.com/OWNER/REPO"} to the workflow. API failures/rate limits return a rejection, never an inferred finding. No credentials included.

## Free deployment

- **GitHub Pages**: publish the docs/ directory on the main branch of a public repo using Settings → Pages → Deploy from a branch. The dashboard is a static interactive evidence viewer for the generated synthetic report, not a live n8n server.
- **Local n8n Community Edition + Python worker**: no paid software/API keys, runs when your machine is on. On a personal private VM, the same components can run behind a protected network. Always-on hosting may cost money; no free cloud quota or availability is promised.
- n8n's runtime image can also be self-hosted following its [Docker installation documentation](https://docs.n8n.io/hosting/installation/docker/). This repo's npm route is intended for the same-machine private worker. A disposable loopback-only Docker configuration has been verified in [CI](https://github.com/sahim99/repoguard-ai/actions/runs/51929862903); a production hosting configuration remains future work.

## Verify

    python -m unittest discover -s tests -v
    node tests/verify_workflow.mjs
    python repoguard.py > docs/fixture-report.json

The fixture is synthetic; the report exhibits actual automated baseline and corrected assertions. The remote mode is tested with mocked API data, not a claim of access to or vulnerability in any public repo. The Node test executes the exact exported Code-node snippets in a bounded VM and checks workflow wiring; it is not by itself an actual n8n runtime test. See docs/TEST_RESULTS.md for observed runtime status.

## Practice walkthrough

Run the worker and the workflow yourself. In n8n, open each execution node:

- Intake validates only the supported fields and doesn't accept a command or user-supplied executable URL.
- HTTP node calls the fixed local review worker. Explain why an allowlist and no redirects matter.
- Inspect the fixture's failing tests, unified diff and corrected assertions. Compare fixtures/billing.py before/after to confirm it was not changed.
- Try an invalid mode and extra key; explain why it returns a rejection.
- Explain the distinction between simulated fixture verification, a real public metadata review, and executing arbitrary remote code. Do not claim live PR permissions or prior n8n employment experience.

## References and extensions

- [n8n Webhook node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/)
- [n8n Respond to Webhook node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.respondtowebhook/)
- [n8n npm installation](https://docs.n8n.io/hosting/installation/npm/)
- [n8n licensing](https://docs.n8n.io/sustainable-use-license/)
- [GitHub repository contents API](https://docs.github.com/en/rest/repos/contents)

Future: model-assisted explanation from explicitly authorized source fragments, durable Temporal jobs with replay-safe activities, typed risk policy, separate authenticated approval flow, isolated CI on trusted branches. These are proposals; no such integration is claimed here.

No external workflow template or implementation code was copied.

After locally activating the imported n8n workflow, run the supplied actual-webhook smoke with python tests/n8n_smoke.py. The actual n8n 2.23.4 import, publication and webhook smoke passed in the [Docker CI run](https://github.com/sahim99/repoguard-ai/actions/runs/51929862903), including fixture evidence and rejection of an unsupported input field. The static Pages demo is not a live n8n server. Optional browser verification uses CHROMIUM_PATH=/path/to/chromium python tests/browser_smoke.py (requires Python Playwright and Chromium); see the observed results.
