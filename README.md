# CloudGuard AI

CloudGuard AI is a Google Cloud lab for an internal knowledge assistant. At fictional Northstar Financial, employees ask policy questions and get answers with citations, while risk and compliance teams can also retrieve documents restricted to their roles. The corpus is synthetic.

## Start here

| If you want to… | Go to |
|---|---|
| Understand the design and data flow | [Architecture](docs/architecture.md) · [Evidence and access flow](docs/architecture.md#evidence-and-access-flow) |
| Run locally, build, or test | [Development](docs/development.md#start-or-verify-local-development) |
| Deploy to Google Cloud or update an existing service | [Operations](docs/operations.md) · [Routine release](docs/operations.md#routine-release) |
| Review controls, measured results, or cost | [Security](docs/security.md) · [Evaluation](docs/evaluation.md) · [Costing](docs/costing.md) |

## What we built

[![System map showing the employee request, offline ingestion, and Google Cloud services](docs/architecture/system-map.svg)](docs/architecture/system-map.svg)

The offline pipeline publishes classified passages and embeddings to BigQuery. For each question, FastAPI derives a role from the verified IAP assertion, filters document classifications before vector ranking, and checks returned passages again before sending evidence to Gemini. If no eligible evidence remains, the service skips generation. The [evidence and access flow](docs/architecture.md#evidence-and-access-flow) shows where redaction, authorization, and optional screening apply.

## What we used and why

| Technology | Design choice |
|---|---|
| Python and FastAPI on Cloud Run, behind IAP | Keep the request pipeline explicit and testable, with Google sign-in and server-side role mapping. |
| Cloud Storage, BigQuery, and Vertex AI embeddings | Preserve original documents separately and use BigQuery SQL to apply classification policy before cosine search. |
| Gemini, Model Armor, and Sensitive Data Protection | Generate cited answers from retained passages, optionally screen content, and redact document bodies before embedding when enabled. |
| Terraform, Docker, Artifact Registry, Cloud Logging, and Cloud Monitoring | Provision cloud resources, publish the service image, and investigate releases through request IDs, stage timings, and token usage. |

## What the lab showed

Across 15 synthetic cases, a cosine-distance threshold of `0.32` at `top_k=3` preserved observed document recall and reduced Gemini input tokens from 3,285 to 2,529. One authorized question still received a false refusal. [Evaluation findings](docs/evaluation.md)

Production priorities include managed role membership, stronger dataset-level isolation, and independent answer-grounding checks. [Security and residual risks](docs/security.md)
