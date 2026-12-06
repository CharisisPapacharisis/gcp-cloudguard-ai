# Development Guide

This is the practical workflow for changing and debugging CloudGuard AI. The
README explains the product, architecture explains the design, and operations
covers GCP deployment and support. Run commands from the repository root.

## Restore the project after time away

```powershell
uv sync --frozen
make check
uv run python -m app.evaluation.run
```

Review `.env.example` for new configuration. Keep `.env` private and remember
that cached settings require a process restart after values change.

## Command reference

Run `make help` for the current target list.

| Goal | Command |
|---|---|
| Install locked dependencies | `make sync` |
| Start local API with reload | `make dev` |
| Start local API without reload | `make serve` |
| Run tests | `make test` |
| Run lint and formatting checks | `make lint` |
| Format source | `make format` |
| Apply safe fixes and format | `make fix` |
| Run the local quality gate | `make check` |
| Build and push the cloud image | `make docker-push` |
| Deploy an already-pushed image | `make cloud-deploy` |
| Proxy the private service | `make cloud-proxy` |

## Common workflows

### Start or verify local development

Install Python 3.13, `uv`, and GNU Make. Create a private `.env` from
`.env.example` if you do not already have one.

```powershell
make sync
make check
make dev
```

`make sync` restores the locked Python environment, `make check` runs linting,
format verification, and tests, and `make dev` starts FastAPI with reload at
<http://127.0.0.1:8000>. Routine work normally needs only `make check` and
`make dev` after the first setup.

Open <http://127.0.0.1:8000/docs> or call `GET /health`. Health, automated
tests, and the local lexical baseline work without cloud credentials. To use
`POST /query` locally, configure Application Default Credentials and ingest
the corpus first. Set `APP_ENV=local` and `CLOUDGUARD_LOCAL_DEV=1` to enable the
guarded synthetic employee identity.

### Build an image without publishing it

```powershell
make docker-build
```

This builds and tags the image locally using the URI assembled from `.env`. It
does not contact Cloud Run or change the deployed service.

### Publish and deploy an application change

```powershell
make docker-auth
make docker-push
make cloud-deploy
```

`docker-auth` is normally required only on a new machine or after credentials
expire. `docker-push` runs `docker-build` first and then uploads the image to
Artifact Registry. `cloud-deploy` does not build or push; it creates a new
Cloud Run revision from the already-published image and runtime values in
`.env`.

Therefore the normal repeat deployment is only:

```powershell
make docker-push
make cloud-deploy
```

Pushing alone does not update Cloud Run, even when reusing the `latest` tag.
Cloud Run revisions resolve tags to immutable image digests during deployment.

### Access and inspect the deployed service

Browser access uses the IAP-protected Cloud Run URL. For terminal testing,
start the authenticated proxy and leave that terminal open:

```powershell
make cloud-proxy
```

Then use <http://127.0.0.1:8081/docs> from a browser or call the local proxy
from another terminal. The proxy is only a tunnel; it does not deploy or run a
second copy of the application. Use `make cloud-proxy CLOUD_PROXY_PORT=8082`
when port 8081 is occupied.

### Update infrastructure or RAG data

Application code changes need the image push/deploy workflow above. Terraform
changes instead require `terraform plan` and `terraform apply`. Source-document,
chunking, embedding-model, or embedding-dimension changes require rerunning
`uv run python -m scripts.ingest_cloud`; ordinary API changes do not.

For first-time provisioning, ingestion details, smoke tests, and
troubleshooting, use the [operations guide](operations.md).

## Development sequence

Work from deterministic inner layers toward external integrations:

```text
document model and chunking
    -> authorization policy
    -> local retrieval and evaluation
    -> embedding and BigQuery retrieval
    -> RAG orchestration
    -> FastAPI dependency wiring
    -> cloud smoke test
```

This keeps most verification free of cloud credentials and usage charges.

## Change document processing

The bundled source is `data/documents/documents.json`. Validation lives in
`app/rag/documents.py`; metadata propagation lives in `app/rag/chunking.py`.

When changing either:

1. Preserve ID, classification, version, and department on chunks.
2. Keep chunk IDs stable for unchanged input.
3. Run `tests/test_chunking.py`.
4. Rerun local retrieval evaluation.
5. Re-ingest cloud data because chunks and embeddings are derived data.

## Change authorization or retrieval

The role matrix is in `app/security/authorization.py`. Local retrieval
authorizes before chunking. BigQuery retrieval converts the same permissions
into an `allowed` parameter and filters before vector search.

```powershell
uv run pytest tests/test_authorization.py tests/test_retrieval.py -v
uv run python -m app.evaluation.run
```

Do not move authorization after ranking or generation. A response filter
cannot undo exposing a restricted chunk to the model.

## Change embeddings

`EmbeddingService` uses `RETRIEVAL_DOCUMENT` during ingestion and
`RETRIEVAL_QUERY` once per question. Model, location, and dimensions come from
settings. If model or dimensions change, rerun ingestion before retrieval.

Use fakes in automated tests. Real embedding smoke tests are manual because
they consume credentials, quota, and billable API calls.

## Change RAG generation

`RAGService.answer()` owns retrieve-then-generate. Preserve these invariants:

- no chunks means no Gemini call;
- context is labeled as untrusted reference material;
- answers are instructed to cite chunk IDs;
- API sources are the chunks supplied to Gemini.

```powershell
uv run pytest tests/test_rag.py tests/test_gemini.py tests/test_api.py -v
```

The live endpoint accepts questions from authorized users. Use the evaluation
rubric to check groundedness and citations after changing the prompt or model.

## Change configuration

Add a typed field and environment parsing in `app/core/config.py`, document it
in `.env.example`, pass it through Cloud Run when needed, and add a config test.

`get_settings()` is cached. Tests that mutate environment variables must call
`get_settings.cache_clear()` before reading and during cleanup.

### Environment variable reference

`.env` is used by local processes and Make. `make cloud-deploy` copies the
application runtime values into a new Cloud Run revision; changing `.env` alone
does not update an already-deployed revision.

| Variable | Purpose |
|---|---|
| `APP_ENV` | Selects `local` or `cloud` identity handling. Use `cloud` in Cloud Run. |
| `CLOUDGUARD_LOCAL_DEV` | Explicitly enables the synthetic `local-employee` identity. It is accepted only with `APP_ENV=local` and when Cloud Run's `K_SERVICE` marker is absent. |
| `ENABLE_MODEL_TEST` | Feature flag for the diagnostic `/model-test` and `/rag-test` endpoints. It does not select local or cloud mode. Keep it `0` unless deliberately smoke-testing. |
| `GCP_PROJECT_ID` | GCP project used by application clients and deployment commands. |
| `GCP_REGION` | Cloud Run and Artifact Registry region used by Make; also available to application settings. |
| `GCP_ARTIFACT_REPOSITORY` | Artifact Registry repository used to construct the image URI. This is not the GitHub source repository. |
| `GCP_SERVICE` | Cloud Run service name used by deployment and proxy commands. |
| `GCP_IMAGE_NAME` | Container image name inside Artifact Registry. |
| `GCP_IMAGE_TAG` | Image version/tag deployed by `make cloud-deploy`. |
| `GEMINI_MODEL` | Gemini generation model used by `GeminiService`. |
| `GEMINI_LOCATION` | Vertex AI location for Gemini generation. |
| `BIGQUERY_DATASET` | Dataset containing the ingested RAG chunks and embeddings. |
| `BIGQUERY_LOCATION` | BigQuery dataset/job location; it must match the dataset. |
| `GCP_BUCKET` | Cloud Storage bucket used by ingestion/storage workflows. |
| `EMBEDDING_MODEL` | Vertex AI model used for document and query embeddings. |
| `EMBEDDING_LOCATION` | Vertex AI location for embedding requests. |
| `EMBEDDING_DIMENSIONS` | Stored vector width. Changing it requires regenerating document embeddings. |
| `RAG_MAX_DISTANCE` | Optional maximum cosine distance for retrieved chunks; empty disables filtering. Valid range: `0` to `2`. |
| `INGEST_REDACT_PII` | Set to `1` to redact document bodies before chunking and embedding during cloud ingestion. |
| `DLP_LOCATION` | Sensitive Data Protection processing location. The lab client expects `europe`. |
| `IAP_AUDIENCE` | Expected audience of the signed IAP assertion for this Cloud Run service. |
| `IAP_EMPLOYEE_EMAILS` | Comma-separated emails mapped to the employee role. |
| `IAP_RISK_EMAILS` | Comma-separated emails mapped to the risk-analyst role. |
| `IAP_COMPLIANCE_EMAILS` | Comma-separated emails mapped to the compliance-officer role. |
| `MODEL_ARMOR_ENABLED` | Enables Model Armor inspection of user questions, retrieved chunks, and model responses when set to `1`. |
| `MODEL_ARMOR_LOCATION` | Region containing the Model Armor template and used for its regional API endpoint. |
| `MODEL_ARMOR_TEMPLATE` | Name of the Model Armor template whose configured filters are applied. |

Each authorized email must appear in exactly one IAP role list. No match or
membership in multiple lists is rejected with `403`. `K_SERVICE` is set by
Cloud Run itself and should not be added to `.env`.

## Test strategy

The normal suite must not call live Google services. FastAPI dependency
overrides and small fakes isolate endpoint behavior.

```powershell
uv run pytest -q
uv run pytest tests/test_rag.py -v
uv run pytest tests/test_api.py::test_health -v
uv run pytest -k "authorization" -v
```

The local evaluation is a regression baseline, not proof of vector quality. It
measures lexical recall, empty-case behavior, and authorization violations.

### Compare BigQuery retrieval limits

Run the same cloud retrieval cases with one, three, and five returned chunks:

```powershell
uv run python -m scripts.evaluate_retrieval --top-k 1
uv run python -m scripts.evaluate_retrieval --top-k 3
uv run python -m scripts.evaluate_retrieval --top-k 5
```

Each run calls the embedding and BigQuery APIs, but does not call Gemini. The
reports are saved separately so one experiment does not overwrite another:

```text
reports/retrieval-evaluation-top-k-1.json
reports/retrieval-evaluation-top-k-3.json
reports/retrieval-evaluation-top-k-5.json
```

Compare recall, chunk precision, unique-document precision, abstention,
unauthorized chunks, and latency. A larger `top_k` may improve multi-document
recall but also adds irrelevant context, Model Armor calls, Gemini input tokens,
and latency in the full RAG path. These reports evaluate retrieval only; run a
separate Gemini evaluation after selecting promising settings.

### Compare retrieval-distance thresholds

Hold `top_k` at three and compare no threshold with conservative and aggressive
candidates derived from the initial distance distribution:

```powershell
uv run python -m scripts.evaluate_retrieval --top-k 3
uv run python -m scripts.evaluate_retrieval --top-k 3 --max-distance 0.32
uv run python -m scripts.evaluate_retrieval --top-k 3 --max-distance 0.27
```

The thresholded reports use names such as
`reports/retrieval-evaluation-top-k-3-max-distance-0.32.json`. Compare recall,
precision, abstention and retained expected chunks. `0.32` is the selected lab
value: it preserved the observed end-to-end answer quality while improving
abstention. `0.27` is intentionally aggressive and removed passages required
for complete answers. Recalibrate rather than assuming `0.32` remains correct
after changing the corpus, embeddings, or evaluation questions.

### Run the end-to-end Gemini evaluation

Set the selected threshold in the process environment (or `.env`) and run:

```powershell
$env:RAG_MAX_DISTANCE = "0.32"
uv run python -m scripts.evaluate_rag
```

This invokes embedding, BigQuery, Model Armor when enabled, and Gemini. It may
incur charges and is not part of `make check`. The script writes raw evidence
to `reports/rag-evaluation.json`; review it using the rubric and process in
[evaluation guide](evaluation.md), which also records the durable experiment
conclusions and configuration decision.

### Run manual security experiments

The following evaluation scripts call managed GCP services and are deliberately
separate from pytest:

```powershell
uv run python -m scripts.evaluate_prompt_injection
uv run python -m scripts.evaluate_pii
```

Use synthetic data only. Record durable results in the [evaluation](evaluation.md)
guide; update [security](security.md) when a result changes a control claim or
residual risk.

## CI quality gates

GitHub Actions installs locked dependencies, runs Ruff, pytest, local retrieval
evaluation, Terraform formatting/validation, and a container build. It does not
authenticate to GCP or deploy. Future deployment automation should use Workload
Identity Federation rather than long-lived keys.

## Debugging checklist

- **Settings seem stale:** restart the process or clear the settings cache.
- **Local `/query` returns 503:** verify local flags and that `K_SERVICE` is
  absent.
- **Cloud test endpoint returns 404:** this is expected because the standard
  deployment target forces `ENABLE_MODEL_TEST=0`.
- **RAG context is irrelevant:** inspect distances and verify the configured
  `RAG_MAX_DISTANCE`; an empty value disables filtering.
- **BigQuery location error:** align the setting with the dataset.
- **Vector dimension error:** align embedding config and re-ingest.
- **Cloud Run serves old code:** push, then deploy a new revision.
- **A test calls a real service:** override the declared FastAPI dependency.

## Definition of done

- Tests include success, denial, and failure behavior.
- Unauthorized content cannot reach results or model context.
- External cloud calls are mocked in automated tests.
- `make check` and local retrieval evaluation pass.
- Terraform validates for infrastructure changes.
- Documentation and `.env.example` match behavior.
- A manual cloud smoke test runs only when crossing that boundary.
