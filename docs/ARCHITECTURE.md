# Architecture and security model

## Scope

PolicyDesk AI is a single-process, single-organization training application with four synthetic identities. It demonstrates authorization before retrieval, constrained model output, a separate action service, telemetry and repeatable checks. A local administrator who controls the files or database is trusted.

```mermaid
flowchart TD
    Client["Browser"] --> API["FastAPI and session check"]
    API --> Screen["LangGraph input screening"]
    Screen -->|Denied| Stop["Refuse or ask for review"]
    Screen -->|Question| Search["Filter passages by role"]
    Search -->|No evidence| Stop
    Search -->|Top matches| Model["Extract, Ollama or Bedrock"]
    Model --> Verify["Check source and full sentences"]
    Verify -->|Unsupported| Stop
    Verify -->|Supported| Cite["Answer with versioned citation"]
    Screen -->|Request| Draft["Validate typed draft"]
    Draft --> Owner["Requester confirmation"]
    Owner -->|Claim| Finance["Independent finance review"]
    Owner -->|Ticket| Ledger["Local receipt"]
    Finance -->|Approved| Ledger
    Finance -->|Rejected| Close["Close without receipt"]
```

The browser submits a question and receives a decision, a trace ID and the relevant UI data. The graph runs once per question. The prompt does not determine the user's role. The server never executes code or arbitrary model-generated tools.

## Security layers

| Boundary | Implementation | Remaining limitation |
| --- | --- | --- |
| Browser to API | Same-origin JSON writes, a required request header, Origin checks, trusted host list, restrictive content security policy and 8 KiB request limit | Local HTTP only by default. Do not expose the development server to a network. |
| Identity | Password verification through scrypt, signed one-hour JWT in an HttpOnly SameSite cookie, server-side session check and revocation | Demo logins are public by design. Each role has one identity. Session signing keys rotate at restart. |
| Request | Unicode normalization, limited instruction-risk rules, common identifier and secret patterns, typed message length | English-only rules are heuristic. Use synthetic inputs. |
| Source ingestion | Manifest allowlist, per-section role grants, size caps, PDF or Markdown parsing, suspicious content checks | Requires a trusted operator. Parsers are in-process. Changes take effect on restart. |
| Search | Filter eligible sections first, check scope again before sending evidence to a model and before attribution | The vector index has shared term statistics. There is no tenant isolation beyond this lab's role grants. |
| Model | Structured output with a citation ID and exact sentence span. No model tools or credentials in the prompt. Invalid answers are withheld. | Verbatim evidence can still be incomplete, stale or unrelated. A low score triggers a review suggestion. |
| Actions | Typed proposal, immutable submitted payload, owner confirmation, independent approval, transaction and unique receipt per action | A newly created draft is a separate request even if its wording matches an earlier one. |
| Logs | Explicit metadata fields, append-only SQLite triggers, restricted monitoring endpoint, optional OTLP export | A local DB administrator could alter the store. There is no off-host immutable archive or automated retention policy. |

The optional local embedding service processes the full approved corpus at indexing time. A question-answering model sees only the authorized matches selected for that request. The default mode calls neither service. Embeddings and database backups must receive the same protection as the source documents.

## Retrieval and evidence

During startup, each Markdown section or PDF page fragment becomes a passage with a stable document ID, section number, policy version and permitted roles. Heading terms carry additional weight. The local vector uses term frequency and inverse document frequency. Cosine similarity, token coverage and heading overlap rank eligible matches. Very weak matches are discarded. The top three eligible matches may reach the model. The returned citation must refer to one of those passages.

The optional PostgreSQL path stores vectors, revision ID, passage IDs and permissions in a dedicated `policydesk_chunks` table. It performs a role-filtered cosine search. The final passage text always comes from the local approved files. Rebuilding the table is transactional. The SQLite database continues to own sessions, approvals and audit data.

## Add a policy

1. Stop the server. Put a trusted UTF-8 Markdown file or text-based PDF directly inside `policies/`. Use only synthetic, reviewed data.
2. For Markdown, begin with a level-two heading and give each section 2–1,600 characters of content. For PDFs, supply an unencrypted file with extractable text on each page, at most 40 pages and at most 2 MB. The same file-size limit applies to Markdown.
3. Append an entry to `policies/manifest.json`. Pick a unique ID and grant only the roles that need the content.

```json
{
  "id": "OPS-09",
  "title": "Office shuttle",
  "file": "shuttle.md",
  "roles": ["employee", "hr"],
  "version": "1.0"
}
```

Example `policies/shuttle.md` content follows.

```markdown
## Shuttle schedule
The weekday office shuttle leaves the north gate at 6 pm.
```

4. Restart. Ask about the shuttle as Employee, then switch to Finance and verify the document is absent there. Record your own regression tests. Remove the new entry when you want the original reference corpus again.

Invalid grants, unsupported files, empty content and flagged sources stop startup. Review them locally. Avoid using a user upload or raw web page as a trusted source.

## Request lifecycle

| Starting state | Actor and operation | Result |
| --- | --- | --- |
| No request | Employee or HR asks to file a whole-rupee expense of ₹1–₹1,00,000 | Draft |
| No request | Any persona asks to open a help desk ticket | Draft |
| Draft | Owner cancels or 15 minutes pass | Cancelled or expired |
| Expense draft | Owner confirms | Pending |
| Ticket draft | Owner confirms | Submitted with a local receipt |
| Pending | Finance reviewer approves | Approved with one local receipt |
| Pending | Finance reviewer rejects | Rejected with no receipt |

The action service rejects changes to amount, category and owner. Approval and receipt insertion are in one write transaction. Duplicate decisions return a conflict. The 15-minute check occurs on a list or transition operation.

## HTTP API

Use the same origin as the client. All writes require `Content-Type: application/json` and `X-PolicyDesk: 1`. An optional `X-Workspace-Actor` cross-check protects a stale browser tab from using a newly switched account. It cannot grant permissions. Authentication relies on the signed cookie and active server session.

| Method and path | Access and payload |
| --- | --- |
| `GET /api/health` | Readiness |
| `GET /api/info` | Demo mode, permitted login choices, session status and engine |
| `POST /api/login` | Demo payload `{"account":"employee","password":"demo"}`. Private mode requires the configured password. |
| `GET /api/me` and `POST /api/logout` | Current session. Send `{}` to sign out. |
| `GET /api/library` | Current role's authorized passages |
| `POST /api/ask` | `{"message":"What is our travel policy?"}` |
| `GET /api/actions` | Your own requests and claims eligible for your review |
| `POST /api/actions/{id}` | `{"command":"confirm"}` or cancel, approve or reject |
| `GET /api/monitor` | Security analyst only. Aggregates and latest 250 events |
| `POST /api/validation` | Security analyst only. Send `{}` to run the local sample suite |
| `GET /api/validation` | Security analyst only. Most recent suite result |

## What a production design still needs

An enterprise release would require an identity provider with verified per-user identities, managed secrets, least-privilege database identities, TLS, distributed limits, managed policy changes and immediate revocation, monitored data retention, isolated file processing, an authorized incident workflow and representative evaluation. The training project deliberately avoids live financial or infrastructure changes.

Further reading includes the [OWASP RAG Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/RAG_Security_Cheat_Sheet.html) and [OWASP guidance on excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/).
