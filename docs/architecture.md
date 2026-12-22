# Architecture

CloudGuard AI prepares classified documents ahead of time. When someone asks
a question, the application searches the prepared passages that person is
allowed to see. BigQuery stores those passages and performs the vector search.

## Architecture diagrams

### System map

```mermaid
---
config:
  htmlLabels: true
  flowchart:
    nodeSpacing: 24
    rankSpacing: 30
    padding: 10
---
flowchart TB
    accTitle: CloudGuard AI system map
    accDescr: Employees sign in through Identity-Aware Proxy and send questions to FastAPI on Cloud Run. An operator separately prepares documents from Cloud Storage and writes searchable chunks to BigQuery. FastAPI searches BigQuery and calls managed AI services.

    browser["Employee browser<br/>Google sign-in"] --> iap["Identity-Aware Proxy<br/>Enforce access policy"]
    iap -->|Signed assertion| api["Private Cloud Run<br/>FastAPI · POST /query"]

    source[("Private Cloud Storage<br/>Original documents")] --> ingest["Operator runs ingestion<br/>Prepare and embed chunks"]
    ingest -->|Writes chunks| corpus[("BigQuery · EU<br/>Text, classifications,<br/>and vectors")]
    api -->|Searches by role| corpus
    api --> vertex["Vertex AI<br/>Query embeddings<br/>Gemini answers"]
    api -.-> armor["Model Armor<br/>Optional content checks"]
    api --> logs["Cloud Logging<br/>Request IDs and timings"]

    classDef request fill:#dbeafe,stroke:#2563eb,color:#172554,stroke-width:2px;
    classDef data fill:#dcfce7,stroke:#15803d,color:#052e16,stroke-width:2px;
    classDef control fill:#fef3c7,stroke:#b45309,color:#451a03,stroke-width:2px;
    classDef model fill:#ede9fe,stroke:#7c3aed,color:#2e1065,stroke-width:2px;
    classDef observe fill:#e2e8f0,stroke:#475569,color:#0f172a,stroke-width:2px;
    class browser,api request;
    class source,ingest,corpus data;
    class iap,armor control;
    class vertex model;
    class logs observe;
```

| Area | How it works |
|---|---|
| Deployment | Terraform provisions supporting cloud resources and IAM. Versioned container images are stored in Artifact Registry and deployed to Cloud Run with `gcloud run deploy`. |
| Observability | Cloud Logging collects Cloud Run platform logs and structured application events with request IDs, trace correlation when available, stage timings, Gemini token usage, and downstream error categories. Cloud Audit Logs are available where configured. Keep prompts, retrieved text, answers, and identity credentials out of application logs. |
| Alerts and spend | The Terraform-managed Cloud Monitoring policy emails the operations channel when the Cloud Run 5xx rate crosses its threshold. Optional Cloud Billing budgets send spend notifications. |

### Evidence and access flow

The ingestion job runs when an operator publishes or refreshes the corpus.
The request workflow runs for each question and searches the rows already in
`document_chunks`.

#### Prepare documents

```mermaid
---
config:
  htmlLabels: true
  flowchart:
    nodeSpacing: 30
    rankSpacing: 25
    padding: 10
    wrappingWidth: 315
---
flowchart TB
    accTitle: How documents become searchable passages
    accDescr: The ingestion job reads and validates originals from a private Cloud Storage bucket. It uses the original body or redacts configured findings when enabled. Each passage gets an embedding, and a successful load replaces the BigQuery table rows.

    original[("Private Cloud Storage · EU<br/>source/documents.json")] --> validate["Read and validate documents<br/>Use operator credentials"]
    validate --> redact{"Redact the body?"}
    redact -->|Yes| dlp["Sensitive Data Protection · europe<br/>Replace findings with type labels"]
    redact -->|No · use original body| chunk["Split the working body into passages<br/>Assign chunk IDs and copy metadata"]
    dlp -->|Redacted body| chunk
    dlp -->|Redaction failure| stop(["Stop before embedding or loading"])
    chunk --> embed["Vertex AI · RETRIEVAL_DOCUMENT<br/>Generate one vector per passage"]
    embed -->|Replace table rows| store[("BigQuery · EU<br/>document_chunks")]

    classDef data fill:#dcfce7,stroke:#15803d,color:#052e16,stroke-width:2px;
    classDef control fill:#fef3c7,stroke:#b45309,color:#451a03,stroke-width:2px;
    classDef model fill:#ede9fe,stroke:#7c3aed,color:#2e1065,stroke-width:2px;
    classDef denied fill:#fee2e2,stroke:#b91c1c,color:#450a0a,stroke-width:2px;
    class original,validate,chunk,store data;
    class redact,dlp control;
    class embed model;
    class stop denied;
```

#### Answer an authenticated question

```mermaid
---
config:
  htmlLabels: true
  flowchart:
    nodeSpacing: 30
    rankSpacing: 25
    padding: 10
    wrappingWidth: 330
---
flowchart TB
    accTitle: How CloudGuard AI answers an authenticated question
    accDescr: FastAPI verifies the IAP assertion, maps the caller to a role, and searches BigQuery within that role's document classifications. It checks the returned passages again and skips Gemini when no evidence remains. Optional Model Armor checks the question, retained passages, and generated answer.

    iap["Identity-Aware Proxy<br/>Authenticate and forward a signed assertion"]
    iap --> identity["FastAPI verifies the assertion<br/>Map the verified email to one role"]
    identity --> input["Model Armor · optional<br/>Inspect the question"]
    input --> query["Vertex AI · RETRIEVAL_QUERY<br/>Embed the question once"]
    query --> search["BigQuery searches document_chunks<br/>Filter by role, then rank by cosine distance"]
    search --> recheck["FastAPI rechecks classifications<br/>Then applies the optional distance threshold"]
    recheck --> evidence{"Passages remain?"}
    evidence -->|No| empty(["HTTP 200 · no accessible evidence<br/>Empty sources and no Gemini call"])
    evidence -->|Yes| context["Model Armor · optional<br/>Inspect each retained passage"]
    context --> generate["Gemini receives the question and retained text<br/>Use passages as reference and cite chunk IDs"]
    generate --> output["Model Armor · optional<br/>Inspect the generated answer"]
    output --> answer(["HTTP 200 · answer and source metadata"])

    classDef request fill:#dbeafe,stroke:#2563eb,color:#172554,stroke-width:2px;
    classDef data fill:#dcfce7,stroke:#15803d,color:#052e16,stroke-width:2px;
    classDef control fill:#fef3c7,stroke:#b45309,color:#451a03,stroke-width:2px;
    classDef model fill:#ede9fe,stroke:#7c3aed,color:#2e1065,stroke-width:2px;
    class iap,identity,input,recheck,evidence,context,output control;
    class query,generate model;
    class search data;
    class empty,answer request;
```

The diagram traces requests that pass the identity and security checks. IAP
can deny access before FastAPI runs. FastAPI returns the following outcomes.

| HTTP status | Condition |
|---|---|
| 401 | The signed assertion is missing or invalid. FastAPI verifies its signature, issuer, and audience and requires subject and email claims. |
| 403 | The verified email maps to zero or multiple roles, or Model Armor blocks the question, a retained passage, or the generated answer. |
| 503 | An inspection cannot complete, the authorization recheck catches a forbidden result, or a required downstream service is unavailable. |
| 200 | FastAPI returns an answer and source metadata, or a no-evidence answer with an empty source list. |

`X-Request-ID` correlates responses from FastAPI with structured application
events. [Operations guide](operations.md#observe-a-request)

## System context

The map shows the cloud deployment. FastAPI also runs locally with an
explicitly enabled synthetic employee identity. The local `/query` path still
uses the managed BigQuery and Vertex AI services.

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

The source corpus is uploaded as `source/documents.json` to a private Cloud
Storage bucket with public access prevention. When `INGEST_REDACT_PII=1`,
Sensitive Data Protection looks for email addresses, phone numbers, and
personal names in the document body. For example, a detected synthetic
`alex@example.com` becomes `EMAIL_ADDRESS` in the working text. Detection
depends on the content and context. The source object and metadata keep their
original values, so keep sensitive information out of titles and other
metadata.

The EU table `cloudguard_rag.document_chunks` stores passage text, a repeated
`FLOAT64` embedding from that same text, and metadata including chunk ID,
document ID, title, classification, version, and department. Rerun ingestion
after changes to the corpus, chunking, redaction settings, or embedding
configuration. Each successful `WRITE_TRUNCATE` load replaces the previous
rows.

In BigQuery, a query against `document_chunks` shows synthetic document and
chunk IDs, classifications, text lengths, and the 768 dimensions of each
sampled embedding.

[![BigQuery query and results showing synthetic chunk metadata and 768-dimensional embeddings](images/bigquery-vector-store.png)](images/bigquery-vector-store.png)

### Authenticated Cloud RAG request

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

1. **Workload identity:** Cloud Run uses `cloudguard-runtime` with BigQuery Job
   User, dataset-level Data Viewer, Vertex AI User, and Model Armor User.
2. **End-user identity:** IAP authenticates the person, the application verifies
   the signed assertion, and the verified email is mapped to exactly one role
   that determines which document classifications may be accessed.

| Application role | Allowed classifications |
|---|---|
| Employee | Internal |
| Risk analyst | Internal, confidential risk |
| Compliance officer | Internal, compliance |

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
