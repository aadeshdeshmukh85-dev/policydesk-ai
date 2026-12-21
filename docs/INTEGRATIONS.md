# Optional integrations

Start with `python run.py`. These options are independent. Stop the application before changing the configuration. On Windows, create a local configuration file once with `Copy-Item .env.example .env`. Keep `.env` private. Existing environment variables take precedence over that file.

## Ollama on the same computer

1. Install [Ollama](https://ollama.com/) and make sure its local service is running.
2. Download a chat model with `ollama pull qwen2.5:3b`. Downloads use bandwidth and disk space. A smaller supported model can be substituted.
3. Change these lines in `.env`.

```dotenv
CG_PROVIDER=ollama
CG_MODEL=qwen2.5:3b
```

4. Run `python run.py --evaluate` for three sample policy questions and one access denial, then `python run.py`. Check the provider name near the bottom of the sidebar.

For local dense embeddings, run `ollama pull nomic-embed-text` and set `CG_EMBED_MODEL=nomic-embed-text`. This makes the local embedding service process all approved sections at startup and each permitted search query. Leave the variable empty to keep TF-IDF.

The adapter connects to the local Ollama service at `127.0.0.1:11434`. It requests schema-constrained JSON. A model that paraphrases text instead of quoting it may cause escalation. Check the console for startup failures, the configured tag in `ollama list` and the service status. Clear the embedding setting and set `CG_PROVIDER=extract` to return to deterministic mode.

API references include [Ollama chat](https://docs.ollama.com/api/chat) and [Ollama embeddings](https://docs.ollama.com/api/embed).

## Amazon Bedrock

Only use an approved AWS environment and synthetic data. **This option makes external API calls and may cost money.** Eligible policy passages and the screened question are sent to the provider. Heuristic redaction can miss sensitive data. Review account logging and data residency before use.

1. Use an existing authorized AWS profile or short-lived role. Provide permission to invoke the chosen model and use any configured guardrail. Keep access keys out of this repository.
2. Run `python run.py --extras --setup`.
3. Set `CG_PROVIDER=bedrock`, `AWS_REGION` and `CG_MODEL` to the region and Converse-compatible model or inference profile ID enabled for your account.
4. If you have a configured Bedrock Guardrail, set both `CG_GUARDRAIL` and `CG_GUARDRAIL_VERSION`. Empty values omit this service. Configure both values together.
5. Run `python run.py --evaluate` to test the configured provider with synthetic questions. Check the results and start the application.

The adapter uses the AWS SDK Converse operation. Guardrail intervention stops the response. The local reference suite always uses the extractive engine and never bills a model provider. The project does not create AWS infrastructure or claim an ECS, Cognito, IAM or CloudWatch deployment. See [Bedrock Converse and guardrails](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-use-converse-api.html).

## PostgreSQL and pgvector

Use a dedicated empty development database with the vector extension installed or available. The configured account needs access to create and populate the lab table. A startup rebuild replaces the contents of `policydesk_chunks`. Store no other data in that table. Run one workspace per database.

```powershell
python run.py --extras --setup
```

Supply `CG_POSTGRES` with a psycopg connection string, for example `host=127.0.0.1 port=5432 dbname=policydesk user=policydesk`. Supply credentials through PostgreSQL's normal local configuration. Restart the server. The sidebar shows **pgvector** when this index is active.

For a disposable integration database, set `CG_TEST_PG` separately in the shell before running `.\.venv\Scripts\python.exe -m pytest -q integration`. The test rebuilds that database's lab table. Without it, the PostgreSQL test is skipped. The other two checks use an SDK stub and a local telemetry receiver.

## OpenTelemetry

After installing extras, set `CG_OTLP` to the full URL of a trusted OTLP HTTP traces receiver, for example `http://127.0.0.1:4318/v1/traces`. Restart and ask a question. The exporter emits a question span with the request ID, decision and per-stage status and timing. The SDK may add normal service and environment metadata. Check your collector configuration and sampling settings if no traces appear. Leaving the field empty keeps the built-in audit dashboard only.

## Password mode

Set `CG_DEMO=0` and four unique local passwords of 14–256 characters in `CG_PASSWORD_EMPLOYEE`, `CG_PASSWORD_FINANCE`, `CG_PASSWORD_HR` and `CG_PASSWORD_SECURITY`. Accounts are `employee`, `finance`, `hr` and `security`. This mode uses a separate SQLite directory and removes the demo role picker. Keep the lab on loopback and protect configuration files. The passwords in your local configuration are sensitive.

## Docker Compose

The Docker build serves the extractive demo at [http://127.0.0.1:8000](http://127.0.0.1:8000) using a non-root container. Install Docker Desktop with Compose, then run the following commands in separate terminals as needed.

```powershell
docker compose up --build
docker compose down
```

To add an isolated PostgreSQL service, first set a unique `CG_DB_PASSWORD` in `.env`. Use the same Compose files when starting and stopping.

```powershell
docker compose -f compose.yaml -f compose.pg.yaml up --build
docker compose -f compose.yaml -f compose.pg.yaml down
```

The default Compose file publishes only the loopback port and keeps the database in a volume. The project `.env` is excluded from the image. Compose uses `CG_DB_PASSWORD` for interpolation in the PostgreSQL override. Other optional settings are for the Python launcher and are not automatically forwarded into containers. Use the native launcher for local Ollama.
