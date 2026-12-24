# Development guide

[Project overview](../README.md) · [Architecture](architecture.md) · [Evaluation](evaluation.md) · [Operations](operations.md)

## Start or verify local development

Install Python 3.13 and `uv`, then run these commands from the repository root.
This workflow uses the bundled synthetic documents and needs no Google Cloud
credentials.

```powershell
uv sync --frozen
uv run pytest -q
uv run python -m app.evaluation.run
uv run uvicorn app.main:app --reload
```

The tests check the API and core behavior. The evaluation runs a local
word-based search to check that expected documents are found and restricted
documents stay out of results. Leave Uvicorn running and open the
[interactive API docs](http://127.0.0.1:8000/docs) or check
[process health](http://127.0.0.1:8000/health).

To get a live answer from `POST /query` on your local server, configure the
cloud project and Application Default Credentials, then
[ingest the corpus](operations.md#3-publish-the-knowledge-base). The example
configuration enables a synthetic employee identity locally. Embeddings,
BigQuery search, and Gemini run in Google Cloud.

## Code map

| What you want to inspect | Start here |
|---|---|
| API routes and request handling | [`app/main.py`](../app/main.py) |
| Sign-in and document permissions | [Identity verification](../app/security/identity.py) · [Role policy](../app/security/authorization.py) |
| How source documents become searchable | [Chunking](../app/rag/chunking.py) · [Cloud ingestion](../scripts/ingest_cloud.py) |
| How a question gets a cited answer | [BigQuery search](../app/rag/bigquery_retrieval.py) · [Answer pipeline](../app/services/rag.py) |
| Screening and redaction | [Model Armor](../app/security/model_armor.py) · [Sensitive Data Protection](../app/security/pii.py) |
| Automated checks and case files | [Tests](../tests/) · [Evaluation data](../data/evaluations/) |

## Environment variable reference

Copy [`.env.example`](../.env.example) to `.env` when you need cloud access or
Make targets. The example groups settings by purpose. For cloud deployment,
match the project and region in Terraform, use the service name in the
[Terraform IAP binding](../infra/terraform/iap.tf), fill in the signed assertion
audience, and put each sign-in email in exactly one role list.

- **Local identity.** `APP_ENV=local` and `CLOUDGUARD_LOCAL_DEV=1` enable the
  synthetic employee on a local server. Cloud Run blocks that identity.
- **Retrieval and models.** Keep the document and query embedding model and
  dimensions aligned. A change to either requires re-ingestion.
  `RAG_MAX_DISTANCE` is optional. Set it to `0.32` to reproduce the evaluated
  cutoff for this corpus.
- **Diagnostics.** `ENABLE_MODEL_TEST=1` exposes two fixed checks,
  `POST /model-test` for Gemini and `POST /rag-test` for retrieval plus
  generation using an employee role. Standard releases disable both.

## Test strategy

With GNU Make and a local `.env`, run `make check` for lint, formatting, and
pytest. The automated tests replace cloud dependencies with fakes.
[CI workflow](../.github/workflows/ci.yml)

Use the [evaluation guide](evaluation.md#reproduce-the-checks) to rerun live
retrieval, answer-quality, or security checks after a change. For deployment
and release verification, use the [operations guide](operations.md).
