# ClearGate

**An enterprise policy assistant with role-aware retrieval, human approvals and an AI security dashboard.** Open this directory in VS Code. The project includes the web interface, API, sample policies, application logic, tests and demo data.

![Assistant with scoped retrieval and a decision trace](docs/screens/assistant.png)

## Run on Windows

1. Install [64-bit Python 3.12](https://www.python.org/downloads/) if you need it. The launcher supports Python 3.11 or newer. Select the option to add Python to PATH during installation.
2. Extract the ZIP to a writable location such as `C:\Projects\ClearGate`. In VS Code select **File → Open Folder** and choose the directory containing `run.py`.
3. Open **Terminal → New Terminal** and run the following command.

```powershell
python run.py
```

Alternatively, double-click **start.bat** in File Explorer or run `.\start.bat` in the PowerShell terminal. If Windows only recognises the Python launcher, use `py -3.12 run.py`.

The first launch creates `.venv` and downloads the Python packages. Allow a few minutes and keep the terminal open. Your browser should open [http://127.0.0.1:8000](http://127.0.0.1:8000). Start with **Employee → Enter workspace**. No passwords are needed in demo mode.

Press **Ctrl+C** in the server terminal to stop. Run the same command to restart. The default mode runs locally after setup. You do not need Node.js, Docker, PostgreSQL, a GPU, AWS credentials or an API key.

**Local demo only.** All four accounts are intentionally selectable. Use fictional data, keep the server on your own machine and avoid sharing the port. The expense ledger and IT help desk are simulations. They cannot issue real payments, send messages or grant access.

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

Read the [interview walkthrough](docs/DEMO.md) for alternate paths, follow-up questions and a remediation example.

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

![Example of a cited answer and an access denial](docs/screens/answer.png)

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

