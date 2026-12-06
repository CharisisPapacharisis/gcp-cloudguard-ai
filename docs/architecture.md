# Architecture

CloudGuard AI prepares classified documents offline and retrieves evidence for
authenticated questions at request time. BigQuery connects those paths.
Start with the system map for the deployed components, then follow the
evidence flow to see where identity, document permissions, and content
screening apply.

## Architecture diagrams

### System map

Read this diagram by layer. The top shows how employee requests reach FastAPI
and which managed services it calls. The middle shows how the operator publishes
the corpus. The bottom shows deployment ownership, logs, alerts, and billing.

[![System map showing online requests, ingestion, and operations](architecture/system-map.svg)](architecture/system-map.svg)

### Evidence and access flow

Start at the top to follow a synthetic email from its private source object
through optional redaction, chunking, and embedding. At the BigQuery handoff,
switch to the request path to see identity verification, authorization before
ranking, the checks before Gemini, and which outcomes the API returns.

[![Document lineage and request checks connected by the BigQuery evidence store](architecture/evidence-flow.svg)](architecture/evidence-flow.svg)

## System context

CloudGuard AI is a FastAPI service running locally or as a private Cloud Run
service. Managed GCP services provide container storage, source-document
storage, vector storage/search, and model inference.

```text
Developer/operator
    | Terraform, ingestion, image deployment
    v
Google Cloud
    +-- Artifact Registry: application images
    +-- Cloud Storage: source documents.json
    +-- BigQuery: chunks, metadata, and embeddings
    +-- Vertex AI: embeddings and Gemini generation
    +-- Model Armor: optional prompt, context, and response inspection
    +-- IAP: browser authentication and access policy
    +-- Cloud Run: private FastAPI container
```

Terraform provisions foundational resources and IAM. Cloud Run is currently
deployed through `gcloud run deploy`, not managed as a Terraform resource.

## Runtime components

| Component | Responsibility |
|---|---|
| `app/main.py` | HTTP schemas, feature guards, and dependency wiring |
| `app/core/config.py` | Typed, cached environment configuration |
| `app/security/identity.py` | IAP assertion verification, role mapping, and guarded local identity |
| `app/security/authorization.py` | Role-to-classification policy |
| `app/security/model_armor.py` | Optional prompt, retrieved-text, and response inspection |
| `app/security/pii.py` | Standalone Sensitive Data Protection experiment |
| `app/rag/chunking.py` | Stable chunks that inherit document metadata |
| `app/rag/retrieval.py` | Deterministic local lexical baseline |
| `app/rag/bigquery_retrieval.py` | Authorized BigQuery vector search |
| `app/services/embeddings.py` | Vertex document/query embeddings |
| `app/services/gemini.py` | Managed generation and usage metadata |
| `app/services/rag.py` | Retrieval-to-generation orchestration |
| `app/evaluation/` | Retrieval metrics and citation validation helpers |
| `scripts/ingest_cloud.py` | Full-replacement cloud ingestion |

Services are created through cached FastAPI dependencies. This keeps external
clients reusable and lets tests replace them with fakes.

## Data lifecycle

### Ingestion

```text
data/documents/documents.json
    -> upload to Cloud Storage
    -> validate Document records
    -> optionally redact the document body
    -> chunk_document()
    -> preserve ID, title, classification, version, department
    -> generate RETRIEVAL_DOCUMENT embedding once per chunk
    -> WRITE_TRUNCATE BigQuery document_chunks
```

Document embeddings are generated during ingestion, not on every question.
Rerunning ingestion replaces all table rows, which is simple and repeatable for
the lab but not an incremental production strategy.

### Authenticated Cloud RAG request

```text
Google sign-in through IAP
    -> verify the signed IAP JWT, audience, issuer, subject, and email
    -> map the verified email to exactly one application role
    -> map the role to allowed document classifications
    -> optionally inspect the question with Model Armor
    -> generate one RETRIEVAL_QUERY embedding
    -> filter BigQuery base rows by classification
    -> vector-search the filtered rows
    -> recheck every returned chunk against the role permissions
    -> reject chunks outside the configured cosine-distance threshold
    -> optionally inspect retained chunks with Model Armor
    -> build a prompt from retrieved chunks
    -> Gemini is instructed to answer only from context and cite chunk IDs
    -> optionally inspect the generated response with Model Armor
    -> API returns the answer and retrieved source metadata
```

Authorization occurs before ranking. Restricted chunks do not enter the
candidate relation and therefore should not enter model context. `RAGService`
then performs a second authorization check before building the prompt, so a
faulty or replaced retriever cannot silently pass a restricted chunk to Gemini.
The model never decides which documents a user may access.

The final generation step is a prompt-level grounding control, not a proven
groundedness guarantee. Evaluation tooling validates citation IDs and supports
manual correctness, groundedness, and completeness review, but the live API
does not independently verify every claim before returning it.

## Request paths

### `GET /health`

Checks only that the API process can respond. It does not verify BigQuery,
Vertex AI, or document availability.

### `POST /query`

Runs the authenticated RAG workflow. In Cloud Run, `get_identity` verifies the
IAP assertion and maps its email to one configured application role. The role
is passed to BigQuery retrieval and the secondary authorization check; clients
cannot submit or override it. Locally, the guarded synthetic employee identity
can exercise the same endpoint when local development is explicitly enabled.

### `POST /model-test`

Sends a fixed least-privilege prompt to Gemini and reports model, latency, and
token usage. It is hidden unless `ENABLE_MODEL_TEST=1`.

### `POST /rag-test`

Runs a fixed employee question through BigQuery retrieval and Gemini. It is
also hidden by `ENABLE_MODEL_TEST`. The fixed role and question make it a cloud
smoke test, not an end-user RAG API.

## Identity and authorization boundaries

Two identities must not be confused:

1. **Workload identity:** Cloud Run uses `cloudguard-runtime` to create
   BigQuery jobs, read the RAG dataset, and call Vertex AI.
2. **End-user identity:** IAP authenticates the person, the application verifies
   the signed assertion, and the verified email is mapped to exactly one role
   that determines which document classifications may be accessed.

The service account's ability to read BigQuery does not authorize an employee
to read every row. Application authorization derives the role from the verified
IAP email and applies it both in the BigQuery query and immediately before model
context is constructed. The `/rag-test` smoke test remains a separate fixed-role
diagnostic path and is disabled by the standard cloud deployment.

The local identity is allowed only when `APP_ENV=local`,
`CLOUDGUARD_LOCAL_DEV=1`, and the Cloud Run marker `K_SERVICE` is absent.

## Configuration and caching

`load_dotenv()` populates local process environment variables. `get_settings()`
parses them into a Pydantic model and uses `lru_cache` so all dependencies share
one configuration snapshot per process. Tests clear this cache after changing
environment variables.

Embedding model and dimensions are part of the stored-vector contract. If
either changes, all document embeddings must be regenerated before query
retrieval uses the new configuration.

## Key decisions

### Separate infrastructure IAM from application RBAC

GCP IAM limits what the running workload can do: `cloudguard-runtime` may create
BigQuery jobs, read the RAG dataset, and call Vertex AI. Application RBAC limits
which document classifications a verified user may see. These controls answer
different questions and neither replaces the other.

The runtime service account's dataset-level `roles/bigquery.dataViewer` grant
can read rows across all classifications, including classifications restricted
for a particular user at the application layer. The pre-search classification
filter and pre-LLM authorization recheck are therefore essential controls. This
also leaves a residual risk: a defect or compromise that bypasses both
application checks could use the workload identity to read restricted rows.
BigQuery row-level security or authorized views remain a future
defense-in-depth improvement.

### Keep orchestration as ordinary services

The workflow is a bounded retrieve-then-generate pipeline, so explicit Python
services are easier to test and reason about than an autonomous agent
framework.

### Separate evaluation baselines from cloud retrieval

Lexical retrieval provides deterministic security and regression tests without
cloud access. The `/query` API uses the managed BigQuery semantic path in both
local and cloud modes; local mode changes identity handling, not retrieval.

### Filter before vector search

Authorization is a deterministic policy applied to the BigQuery base relation.
Prompt instructions and post-generation filtering are not access controls.

### Treat retrieved content as untrusted

The RAG prompt identifies document text as reference material rather than
instructions. Optional Model Armor inspection covers the question, retained
chunks, and response. Experiments show incomplete attack detection, so these
remain defense-in-depth controls rather than guarantees.

### Start with brute-force vector search

The synthetic corpus is small, so BigQuery uses brute-force cosine search.
Approximate indexing should be introduced only after dataset size and latency
justify it.

## Known architectural gaps

- IAP identity is implemented, but role membership is maintained manually in
  environment-variable email lists rather than an organizational directory or
  group source.
- The `0.32` relevance threshold is calibrated only on a small synthetic set
  and one negative case still returns context.
- Citation validation and manual groundedness review are offline checks, not a
  live independent answer-quality gate.
- Gemini uses an SDK HTTP timeout and bounded retries for selected transient
  responses. A fallback model and circuit breaker remain open.
- No incremental ingestion, deletion reconciliation, or policy-version sync.
- No BigQuery row-level security as defense in depth.
- Sensitive Data Protection can redact document bodies during cloud ingestion
  when enabled. RAG responses and document metadata are outside that control.
- Cloud Run configuration is CLI-managed, so Terraform is not yet the complete
  desired-state definition.

Security implications and prioritized mitigations are tracked in the
[security guide](security.md).
