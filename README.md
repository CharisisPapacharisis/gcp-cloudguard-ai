# CloudGuard AI

CloudGuard AI is a Google Cloud lab for answering employee questions over classified internal documents with retrieval-augmented generation (RAG). It combines verified employee identity, role-scoped BigQuery retrieval, and Gemini generation to show how an enterprise knowledge assistant can return grounded answers with citations.

## Why this project exists

At fictional Northstar Financial, employees need fast answers about policies, while risk analysts and compliance officers also need access to sensitive material specific to their roles. A shared search system has to respect those boundaries even when a question asks directly for confidential information.

CloudGuard AI applies document permissions before search ranking and rechecks the retrieved passages before any of them reach Gemini. The synthetic corpus lets us test access, answer quality, latency, and cost on the same workload.

For example, an employee asking about remote work should get a cited policy answer. If that same employee asks about confidential Q3 credit risk exposure, restricted passages are filtered out before ranking. When no eligible passages remain, the service can stop without calling Gemini.

## Architecture

[![CloudGuard AI architecture showing the authenticated request path, offline ingestion, and Google Cloud operations](docs/architecture/overall-solution.svg)](docs/architecture/overall-solution.svg)

The ingestion pipeline prepares classified passages and vectors in BigQuery. The online service retrieves eligible passages for each authenticated question and uses them as evidence for Gemini. See the [architecture guide](docs/architecture.md) for the document-lineage and security diagrams.

## Technology stack

| Layer | Technology |
|---|---|
| Application and access | Python 3.13, FastAPI, Cloud Run, and Identity-Aware Proxy (IAP) |
| Documents and retrieval | Cloud Storage for original documents, BigQuery for chunk storage and cosine vector search |
| AI and data protection | Vertex AI embeddings and Gemini, Model Armor screening, and optional Sensitive Data Protection (DLP) redaction during ingestion |
| Operations | Cloud Logging, Cloud Monitoring, and optional Cloud Billing budget alerts |
| Build, deployment, and testing | Docker, Artifact Registry, Terraform, GNU Make, `uv`, Ruff, and pytest |

## AI security and governance

- **Verified identity and application RBAC.** IAP gates browser access. FastAPI verifies the signed IAP assertion and maps the verified email to exactly one configured role. Employees see internal documents. Risk analysts and compliance officers also see their respective restricted classifications.
- **Authorization before generation.** BigQuery applies the role’s classification filter before ranking. The application independently checks each result before building the prompt.
- **Content screening and minimization.** When enabled, Model Armor screens the question, each retained passage, and the generated answer. Opt-in DLP redaction runs on full document bodies before chunking and embedding. Original source objects and metadata retain their original values.
- **Dedicated workload identity.** Cloud Run uses a runtime service account for BigQuery, Vertex AI, and Model Armor. Its dataset read permission spans classifications, so the application’s authorization checks remain essential.

## How RAG works

**Ingestion.** Read classified JSON from Cloud Storage, optionally redact document bodies, split them into passages that inherit metadata, and generate one document embedding per passage. A successful run replaces the rows in the BigQuery chunk table.

**Question answering.** `POST /query` resolves the caller’s role, screens the question when enabled, and embeds it once. BigQuery ranks eligible passages by cosine distance. The application rechecks authorization and applies the configured relevance threshold before supplying retained text to Gemini. Gemini is prompted to treat passages as untrusted evidence and cite chunk IDs. When no eligible context remains, the service returns an insufficient-evidence answer and skips Gemini.

## LLMOps, observability, and FinOps

| Capability | What the repository demonstrates |
|---|---|
| Evaluation | A deterministic local lexical baseline plus live BigQuery retrieval experiments and manual Gemini scoring for correctness, groundedness, and completeness. |
| Retrieval tuning | In the 15-case lab comparison at `top_k=3`, a maximum distance of `0.32` preserved observed document recall and reduced aggregate Gemini input tokens from 3,285 to 2,529. One authorized question still received a false refusal. |
| Observability and reliability | Structured logs correlate requests by `X-Request-ID` and optionally by Cloud Trace. Logs capture stage timings and available token counts. Gemini uses a timeout and bounded retries. Terraform defines a Cloud Run 5xx email alert. |
| Cost management | The costing guide defines three customer demand scenarios. The local estimator illustrates how inference cost changes with monthly question volume. Terraform defines optional service-scoped alerts-only budgets. |

[Evaluation findings](docs/llops-evaluation.md) · [Operations runbook](docs/runbook.md) · [Costing guide](docs/costing.md)

## Run locally

Install Python 3.13, `uv`, and GNU Make. From the repository root in PowerShell, create `.env` from the example if you don’t already have one.

```powershell
Copy-Item .env.example .env
uv sync --frozen
make dev
```

Open <http://127.0.0.1:8000/docs> or call `GET /health`. The health check, automated tests, and local lexical evaluation work without Google Cloud credentials. The live `/query` endpoint calls Google Cloud services even when FastAPI runs locally. For that path, configure the project and Application Default Credentials, ingest data first, and use `APP_ENV=local` and `CLOUDGUARD_LOCAL_DEV=1` for the guarded synthetic employee identity.

## Deploy to Google Cloud

Follow the [deployment runbook](docs/deployment.md) for credentials, configuration, source upload, and IAP setup. From the repository root:

1. Set up private `.env` and `infra/terraform/terraform.tfvars`. Initialize Terraform, review the plan, and apply the infrastructure.
2. Upload the synthetic source documents, then run `uv run python -m scripts.ingest_cloud`.
3. Build, publish, and deploy the image using the workflow below.
4. Open the deployed `/docs` behind IAP and run the browser smoke tests.

### Build → publish → deploy

```powershell
make docker-auth    # Configure Docker credentials for Artifact Registry
make docker-build   # Build and tag the image locally
make docker-push    # Build and publish the image to Artifact Registry
make cloud-deploy   # Deploy the published image as a Cloud Run revision
```

Use the standalone build step to catch Dockerfile or dependency issues before publishing. It’s optional on routine releases because `make docker-push` runs `docker-build` as a prerequisite.

Cloud Run resolves the image tag to a digest at deployment. Publishing a new image under the same tag leaves the current revision serving its original digest until you deploy again. The standard deployment disables the fixed-input `/model-test` and `/rag-test` routes.

## Testing and validation

```powershell
make check
uv run python -m app.evaluation.run
terraform -chdir=infra/terraform validate
```

`make check` runs linting, format checks, and automated tests. For a deployed revision, use the [browser checklist](docs/runbook.md#browser-smoke-tests-after-deployment) to verify normal RAG, Model Armor screening, and employee RBAC. Live retrieval and Gemini evaluations use cloud services and can incur charges.

## Limitations and production enhancements

- Replace manually maintained role email lists with managed groups or an organizational directory.
- Add defense in depth for dataset authorization and harden ingestion with incremental updates and versioned recovery.
- Expand the synthetic evaluation set, recalibrate the relevance threshold when the corpus or embedding model changes, and add an independent answer-quality gate.
- Expand sensitive-data policies to cover metadata and other data paths where appropriate. Current ingestion redaction covers configured detectors on document bodies.
- Add production SLOs, load tests, and operational procedures. Review IAM, quota settings, and billing controls before broader rollout.

## Technical documentation

| Guide | What you’ll find |
|---|---|
| [Architecture](docs/architecture.md) | System, ingestion, and security diagrams with design rationale |
| [Development](docs/development.md) · [Deployment](docs/deployment.md) | Configuration, local workflows, provisioning, and releases |
| [Operations runbook](docs/runbook.md) · [Costing](docs/costing.md) | Logs, metrics, release checks, and cost estimates |
| [Threat model](docs/threat-model.md) · [Sensitive data](docs/sensitive-data-protection.md) | Trust boundaries, residual risks, and redaction scope |
| [LLMOps report](docs/llops-evaluation.md) · [Case review](docs/evaluation-review.md) · [Prompt-injection results](docs/prompt-injection-results.md) | Retrieval trade-offs, answer scoring, and screening results |
