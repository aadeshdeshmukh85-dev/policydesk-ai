# Verification report

**PolicyDesk AI 1.1 · 21 December 2026**

This report records runs on Linux with Python 3.12.16. The project includes a Windows launcher, VS Code configurations and a Windows/Linux CI matrix. Windows execution, the hosted CI jobs and the Docker images were not run here.

## Observed results

| Check | Outcome | What it covers |
| --- | --- | --- |
| Core suite | 125 passed | FastAPI sessions, access, data handling, graph branches, retrieval, PDF extraction, citations, concurrency and simulated tool effects |
| Optional integrations | 3 passed | Real PostgreSQL 16.2 with pgvector, a local HTTP telemetry receiver, and a stubbed Bedrock SDK |
| Combined Pytest run | 128 passed | Core and optional integration tests together |
| Reference scenarios | 50 of 50 passed | Already counted in the core suite. Repeated with the pgvector backend in one integration test. |
| Local provider smoke test | 4 of 4 passed | Three expected citations and one expected denial using the extractive engine |
| Browser workflow | Passed | Chromium at 1380×850 and 390×844, including a second tab, approvals, role switching, trace details, report download and mobile document search |
| Static checks | Passed | Python lint and formatting with Ruff, JavaScript syntax, JSON and YAML parsing |

See the [recorded reference results](reference-results.json) for individual cases and [Python package snapshot](tested-packages.txt) for the tested core environment. The snapshot is for comparison. The launcher installs from the version ranges in `requirements.txt`.

## Reproduce the checks

Run from the directory containing `run.py`.

```powershell
python run.py --test
python run.py --check
```

For the four provider smoke checks, run `python run.py --evaluate`. This command uses your active provider. The default is local. Choosing a cloud provider may incur charges.

For optional browser testing, first install the project with `python run.py --setup`. These commands use the project's virtual environment on Windows.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tools\browser_smoke.py
```

On Linux or macOS use `.venv/bin/python`. The script starts a temporary server on loopback, uses an isolated data directory and forces the extractive provider for the test. Supply `--shots my-screens` to save screenshots. The supplied screenshots were captured from the running application with synthetic accounts.

See [Optional integrations](INTEGRATIONS.md) for the additional SDK packages and disposable database setup. To run all 128 tests together, use `.\.venv\Scripts\python.exe -m pytest -q tests integration` with `CG_TEST_PG` set to that disposable database.

## What was simulated

- Ollama chat and embedding response formats were exercised using an HTTP test transport. No live Ollama model weights were used.
- The AWS SDK call and guardrail-intervention path were exercised using Botocore Stubber. No live Amazon Bedrock requests were made.
- The telemetry test sent real HTTP data to a temporary local receiver and verified the absence of extra detail fields. No external observability platform was required.
- The approval workflow creates local receipts. No funds, IT permissions or real employee records were changed.

A passing suite demonstrates the listed behaviours on the supplied corpus. It does not measure all possible model failures, real-world attack resistance, production readiness or an accuracy percentage.
