# Verification report · 26 December 2026

| Check | Observed result |
| --- | --- |
| Python 3 standard-library unit and HTTP integration suite | 12/12 passed |
| Exported n8n Code node VM and workflow structure | 9 assertions passed |
| Actual bundled fixture execution | 3 of 4 baseline assertions failed; 4 of 4 corrected assertions passed |
| Worker HTTP integration | Actual loopback requests returned fixture and denied out-of-scope/cross-site/rebinding requests |
| Browser dashboard | Desktop 1440 x 1000 and mobile 390 x 844 passed: real saved artifact, stage click and replay, no horizontal viewport overflow, no JS errors or external requests |
| Public repository review | Tested with mocked GitHub API response; no real repository scan verified |
| n8n server runtime | Official pinned npm package 2.23.4 exists. Installation attempted, but dependency resolution did not finish during this verification window. Actual n8n import, publish and webhook execution are **not verified** |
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

The last command is a supplied future smoke test, not an executed result of the current verification.
