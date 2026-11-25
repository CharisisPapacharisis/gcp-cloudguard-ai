# Threat Model

This document tracks what CloudGuard AI protects, where trust changes, which
controls exist today, and which risks remain. It describes the current system,
not a future production claim.

## Scope and assumptions

- The corpus contains synthetic internal, risk, and compliance documents.
- Cloud Run is private and invoked by authenticated Google identities.
- The Cloud Run service account is machine identity, not employee identity.
- `/model-test` and `/rag-test` are temporary fixed-input smoke-test routes.
- The `/query` path verifies IAP identity and derives application roles from
  configured email mappings.

## Protected assets

- Document contents, classifications, versions, and departmental metadata.
- Trusted user identity and derived authorization role.
- Stored embeddings and BigQuery retrieval results.
- Model prompts, generated answers, and token-usage metadata.
- Runtime service-account permissions and developer credentials.
- Terraform state and deployment configuration.

## Trust boundaries

```text
Client
  | Google sign-in and IAP access policy
  v
FastAPI
  | signed IAP JWT verification and trusted email-to-role mapping
  v
Authorization policy
  | allowed classification filter
  v
BigQuery retrieval
  | secondary authorization check
  v
Relevance and Model Armor checks
  | retained authorized context only
  v
Prompt construction
  | authorized chunks become untrusted reference context
  v
Vertex AI Gemini
```

A separate operator boundary covers source upload and ingestion through Cloud
Storage, Vertex embeddings, and BigQuery.

## Threat register

This table is the canonical summary of application threats and defenses.
"Planned" means the control must not yet be relied upon as a security boundary.

| Threat ID | Threat | Primary defense | Verification | Status |
|---|---|---|---|---|
| T-01 | Unauthenticated requests | Cloud Run IAP | Anonymous browser test | Implemented; activation is Console-managed |
| T-02 | Forged user identity | Signed IAP JWT verification | Invalid JWT test | Implemented; dedicated JWT tests pending |
| T-03 | User claims another role | Trusted server-side role mapping | Role-spoofing test | Implemented with mapping tests |
| T-04 | Restricted document retrieval | Role-derived classification filter in BigQuery | Negative retrieval tests | Implemented in the authenticated RAG path |
| T-05 | Retriever leaks restricted chunks | Pre-LLM authorization recheck | Faulty-retriever test | Implemented and tested |
| T-06 | Prompt injection | Trusted prompt boundary and Model Armor | Adversarial cases | Partial: integrated, but experiments show incomplete detection |
| T-07 | Sensitive information disclosure | PII detection and redaction | Synthetic PII tests | Partial: opt-in ingestion body redaction; runtime queries and responses are outside its scope |
| T-08 | Excessive cloud privileges | Least-privilege IAM | Permission review | Partial: dedicated runtime identity |

## Supporting controls

- Application Default Credentials avoid static model API keys.
- `APP_ENV`, `CLOUDGUARD_LOCAL_DEV`, and `K_SERVICE` prevent the synthetic
  local identity from activating on Cloud Run.
- Chunks retain parent document ID, classification, version, and department.
- The current API accepts no client-supplied role field.
- Model-provider failures return a generic response instead of provider detail.
- The source bucket enforces uniform access and public-access prevention.
- Authorization, chunking, retrieval, API, and evaluation tests guard current
  invariants.

## Additional open risks

### Irrelevant nearest-neighbor results - high

Vector search always produces nearest neighbors, but `RAG_MAX_DISTANCE` removes
results beyond a configured cosine distance. The selected lab value `0.32`
preserved observed positive-case recall and made three of four negative cases
abstain. One negative still returned irrelevant context, and the small
synthetic calibration set does not establish a production-safe boundary.

### Ungrounded output - high

Offline citation validation and manual answer scoring now exist, and empty
retrieval produces a safe no-context answer. Add an independent runtime
groundedness gate, stronger citation parsing, and repeated model evaluation
before treating arbitrary cloud-user answers as reliable. Prompt injection is
tracked separately as T-06.

### Defense-in-depth data authorization - high

The runtime service account has dataset-level `roles/bigquery.dataViewer`, so
GCP IAM permits it to read rows across all document classifications. User-level
classification restrictions currently live in application SQL plus the
pre-LLM authorization recheck. Consider authorized views or row-level security
so a defect or compromise that bypasses both application checks cannot expose
all rows through the runtime identity.

### Ingestion integrity and policy synchronization - medium

Full replacement has no signed source, incremental change detection, tombstone
handling, or policy-version reconciliation. Add provenance, atomic publication,
validation, and auditable ingestion records.

### Logging and sensitive telemetry - medium

There is no formal redaction policy or log-based alerting. Ensure prompts,
chunks, credentials, and sensitive answers are never logged by default.

### Availability and cost abuse - medium

There are no application quotas, rate limits, retries, provider timeouts, or
budget enforcement. Add per-user limits, bounded retries, quota monitoring,
and billing alerts.

### Mutable tags and local Terraform state - medium

`latest` obscures which image was deployed, and Terraform state is local. Use
immutable tags, record image digests, and move shared state to a protected
remote backend.

## Security invariants

Changes must preserve these properties:

1. An unauthorized chunk never enters retrieval results or model context.
2. A client cannot choose or override its trusted role.
3. Unknown classifications fail validation rather than defaulting to access.
4. Local synthetic identity never activates on Cloud Run.
5. Model or document instructions cannot grant access to additional data.
6. Automated tests require no live cloud credentials and expose no secrets.

## Verification backlog

- Add unit tests for BigQuery query parameters and pre-search filtering.
- Add cloud integration tests for separate user roles after authentication.
- Recalibrate the retrieval threshold on larger, separated calibration and
  validation sets as the corpus changes.
- Expand and repeat prompt-injection, groundedness, and citation-correctness
  evaluations; automate only after the rubric is stable.
- Verify Cloud Audit Logs, retention, budgets, and alert routes.
- Review IAM permissions against actual access and reduce where possible.
