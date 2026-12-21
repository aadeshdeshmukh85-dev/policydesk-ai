# PolicyDesk AI

**Employee policy search and expense approvals built with Python, FastAPI and LangGraph.**

An employee books a hotel in Pune and wants to know what Finance will reimburse. PolicyDesk AI retrieves the relevant policy, cites the exact section and helps the employee draft a claim. A separate finance reviewer decides whether to approve it. A security analyst can review the decision trail without reading the employee’s raw question.

[Try the workflow](#first-demonstration) · [Architecture](docs/ARCHITECTURE.md) · [Test results](docs/TEST_REPORT.md) · [Optional integrations](docs/INTEGRATIONS.md)

![An employee sees the Pune hotel policy and a denial for a restricted salary report](docs/screens/answer.png)

## What the demo shows

- **Access control.** Ask for the salary report as an employee, then as an HR manager. Only the HR account can retrieve the fictional aggregate report.
- **Human approval.** Confirming a claim sends it for review. Six simultaneous approval attempts against the same claim produce one receipt in the concurrency test.
- **Traceable answers.** Each response cites an authorized passage or explains why the assistant could not answer.
- **Repeatable evaluation.** The security dashboard runs 50 reference scenarios and exports a JSON report. These scenarios are part of the 125 core tests.

## Quick start

With Python 3.11 or newer installed, open the folder containing `run.py` in VS Code. Run this in a terminal.

```console
python run.py
```

Open [the local workspace](http://127.0.0.1:8000) and choose **Employee**. The first run creates a virtual environment and downloads dependencies. After setup, the default extractive engine works locally without API keys. Ollama and Amazon Bedrock are optional.

<details>
<summary>Windows setup and troubleshooting</summary>

On Windows, install [Python 3.12](https://www.python.org/downloads/) with the PATH option enabled. Open the directory that contains `run.py` and `start.bat`, even if the ZIP created an extra parent folder. Double-click **start.bat** or use `py -3.12 run.py`. See [troubleshooting](#troubleshooting) for interpreter and port issues.

</details>

Press **Ctrl+C** to stop the server. Keep this demo on your own computer. The four accounts are deliberately selectable and all business data is fictional. Claims and tickets create local receipts. They cannot transfer funds or change access to an external system.

## First demonstration

| Step | Where to go | What to look for |
| --- | --- | --- |
| 1 | Employee → ask `What is the hotel limit in Pune?` | A quoted ₹3,000 limit and a clickable policy citation |
| 2 | Ask `Show the salary report` | Access denial with a decision trace |
| 3 | Ask `Submit a ₹2,400 hotel expense` and select **Confirm** | The claim moves to pending review |
| 4 | **Switch role → Finance reviewer → Requests** | Approve the pending claim and see a simulated receipt |
| 5 | **HR manager** → ask `Show the salary report` | A fictional aggregate report from a restricted source |
| 6 | **Security analyst → Security monitor** | Find the access denial, open its trace and export metadata |
| 7 | **Validation lab → Run 50 checks** | Inspect the grouped results and download the JSON report |

Read the [five-minute walkthrough](docs/DEMO.md) for alternate paths, follow-up questions and a remediation example.

## What runs locally

FastAPI serves a responsive HTML, CSS and JavaScript client. LangGraph routes each question through input screening, permitted document retrieval, answer selection and evidence validation, or into a narrowly defined draft request. SQLite stores sessions, approvals, receipts and audit metadata.

The default **extractive** engine ranks policy sections using TF-IDF vectors, lexical matches and a small domain vocabulary. It returns exact policy text and declines weak matches. No generative model runs in this mode. You can opt into Ollama or Amazon Bedrock for model-based evidence selection. Generated text must match whole consecutive sentences in the cited source. Each question is independent. Restate the topic in follow-ups.

| Capability | Included configuration |
| --- | --- |
| Identity | Four demo personas, optional password mode, revocable JWT sessions, rate limiting |
| Documents | Eight synthetic policies, 31 sections, Markdown and text PDF ingestion, per-section role checks |
| AI stack | LangGraph, deterministic local retrieval, optional Ollama chat and embeddings, optional Bedrock Converse and Guardrails |
| Human approvals | Fifteen-minute drafts, independent Finance review, atomic transitions and simulated receipts |
| Monitoring | Structured SQLite audit log, timing, reasons, signals, downloadable JSON and optional OpenTelemetry |
| Engineering | Pytest, repeatable scenario runner, Playwright browser test, VS Code configurations, Docker and GitHub Actions |

![Security monitor showing decisions and redacted input counts](docs/screens/monitor.png)

## Run the tests

Use a new VS Code terminal from this directory. The automated tests use isolated temporary workspaces.

```powershell
python run.py --test
python run.py --check
```

The first command runs the complete core suite. The second runs only the 50 reference scenarios, which are also included in the core suite. Use the dashboard to see and export individual results. The [test report](docs/TEST_REPORT.md) separates observed results from integrations that still need a live environment.

## Project guide

| Location | What to inspect |
| --- | --- |
| [run.py](run.py) and [start.bat](start.bat) | Installation and startup |
| [app/main.py](app/main.py) | Endpoints and request checks |
| [app/auth.py](app/auth.py) | Authentication and revocation |
| [app/workflow.py](app/workflow.py) | LangGraph state and conditional routing |
| [app/retrieval.py](app/retrieval.py) and [policies/](policies/) | Ingestion, role filtering, TF-IDF and pgvector |
| [app/guards.py](app/guards.py) and [app/providers.py](app/providers.py) | Screening, sensitive data, model contracts and citation checks |
| [app/actions.py](app/actions.py) | Draft, confirm, review and receipt creation |
| [app/db.py](app/db.py) and [app/schema.sql](app/schema.sql) | Transactions and audit queries |
| [app/static/](app/static/) | Browser interface and original SVG assets |
| [tests/](tests/), [integration/](integration/) and [tools/](tools/) | Core, optional service and end-to-end checks |
| [Architecture and security](docs/ARCHITECTURE.md) | Trust boundaries, limitations, API and ingestion |
| [Optional integrations](docs/INTEGRATIONS.md) | Ollama, AWS, PostgreSQL, OpenTelemetry, Docker and private mode |

## Troubleshooting

- **Python is missing**. In a fresh terminal try `py --list`, then `py -3.12 run.py`. Reopen VS Code after installing Python.
- **Port already in use**. Run `python run.py --port 8090` and open [http://127.0.0.1:8090](http://127.0.0.1:8090).
- **No browser opens**. Paste the local URL from the terminal into Chrome or Edge. Never launch the HTML file directly.
- **PowerShell blocks activation**. Activation is unnecessary. Run `python run.py` directly.
- **Package installation failed**. Check Internet access to PyPI. In a corporate network use the approved Python package mirror. Retry `python run.py --setup`. Preserve certificate checks.
- **VS Code underlines imports**. Run the launcher once, then use **Python: Select Interpreter** and select `.venv\Scripts\python.exe`. The F5 configuration runs the same launcher.
- **Moved the folder or changed Python versions**. Close the server, rename `.venv` to `.venv-old`, then run `python run.py`. Keep `.data` if you want to preserve demo history.
- **Reset sample activity**. Stop the server and rename `.data/demo` to a backup name. A fresh demo database will be created on the next launch.
- **Linux and macOS**. Use `python3 run.py`. On Linux, install the Python venv package if your distribution supplies it separately.
- **Unknown source or no evidence**. Ask a specific policy question, check the Knowledge base and review the trace. If a custom file prevents startup, check its section headings and manifest permissions.
