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

An operator prepares searchable passages ahead of time. FastAPI uses the signed IAP assertion to determine the caller's role, searches only the document classifications that role can access, and rechecks every returned passage before using it as evidence. If nothing eligible remains, FastAPI skips Gemini. The architecture guide follows both processes step by step. [Evidence and access flow](docs/architecture.md#evidence-and-access-flow)

## What we used and why

| Technology | Design choice |
|---|---|
| Python and FastAPI on Cloud Run, behind IAP | Keep the request pipeline explicit and testable, with Google sign-in and server-side role mapping. |
| Cloud Storage, BigQuery, and Vertex AI embeddings | Preserve original documents separately and use BigQuery SQL to apply classification policy before cosine search. |
| Gemini, Model Armor, and Sensitive Data Protection | Generate cited answers from retained passages, optionally screen content, and redact document bodies before embedding when enabled. |
| Terraform, Docker, Artifact Registry, Cloud Logging, and Cloud Monitoring | Provision cloud resources, publish the service image, and investigate releases through request IDs, stage timings, and token usage. |

## Deployment and request examples

### Cloud Run deployment

The lab service runs in `europe-north1` with request-based billing and autoscaling from zero to two instances.

[![Cloud Run service details showing the region, autoscaling limits, and billing mode](docs/images/cloud-run-deployment.png)](docs/images/cloud-run-deployment.png)

### Successful RAG response

A `POST /query` request about the synthetic remote working policy returns HTTP 200 with an answer and source chunk IDs.

[![HTTP 200 response with a synthetic policy answer, inline citations, and a list of source chunks](docs/images/rag-success.png)](docs/images/rag-success.png)

### Model Armor block

In this test, Model Armor flags a prompt-injection attempt and the API returns HTTP 403 with a security-policy message.

[![HTTP 403 response showing that the security policy blocked a prompt-injection attempt](docs/images/model-armor-block.png)](docs/images/model-armor-block.png)

## What the lab showed

Across 15 synthetic cases, a cosine-distance threshold of `0.32` at `top_k=3` preserved observed document recall and reduced Gemini input tokens from 3,285 to 2,529. One authorized question still received a false refusal. [Evaluation findings](docs/evaluation.md)

Production priorities include managed role membership, stronger dataset-level isolation, and independent answer-grounding checks. [Security and residual risks](docs/security.md)
