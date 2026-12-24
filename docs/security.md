# Security and data protection

[Project overview](../README.md) · [Architecture](architecture.md) · [Evaluation](evaluation.md)

The lab shows how an internal assistant can share a knowledge base while
limiting which documents each user's request can send to the model.

## Identity and authorization boundaries

Identity-Aware Proxy (IAP) handles Google sign-in. FastAPI verifies the
signed identity and maps the verified email to one application role. The app
filters BigQuery candidates by that role before ranking passages and rechecks
every result before sending it to Gemini.

| Role | Documents it can search |
|---|---|
| Employee | Internal policies |
| Risk analyst | Internal policies and confidential risk documents |
| Compliance officer | Internal policies and compliance documents |

The Cloud Run service account can read the shared dataset. Application
checks enforce what each person can retrieve, using role membership configured
through email lists. In the reviewed evaluation run, no unauthorized source IDs
were returned. [IAP setup in the lab](images/iap-enabled.png) · [Request flow](architecture.md#evidence-and-access-flow) · [Evaluation results](evaluation.md#how-answers-were-reviewed)

## Screening questions, passages, and answers

The prompt treats retrieved text as reference material. When enabled,
Model Armor also screens the user question, the retained passages, and the
generated answer. A block stops the request with HTTP 403. In the lab
experiment, Model Armor blocked one of two tested passages with malicious
instructions before they reached Gemini.

[![HTTP 403 response showing a security-policy block](images/model-armor-block.png)](images/model-armor-block.png)

[Model Armor template](images/model-armor-template.png) · [Experiment results](evaluation.md#security-experiments)

## Sensitive Data Protection

Optional redaction during ingestion can replace detected email addresses,
phone numbers, and names in document bodies before they are split and embedded.
Set `INGEST_REDACT_PII=1` before [ingestion](operations.md#3-publish-the-knowledge-base).
For example, the synthetic address `alex@example.com` can become `EMAIL_ADDRESS`
in the searchable text. If redaction fails, ingestion stops before the search
table is replaced. Redaction applies to the working copy of the body.
Original files, titles, user questions, and generated answers are outside its scope.

The live check verified that a synthetic email was transformed. A broader
detector set also removed ordinary policy text, so enabling extra detectors
requires checking what they redact.
[Redaction experiment](evaluation.md#security-experiments)

## Operational safeguards

Original documents are stored in a private bucket with public access
prevention. The synthetic local identity is disabled on Cloud Run. Application
logs record request metadata and timings while excluding questions, passages,
answers, credentials, and raw provider errors.
[Release verification and request logs](operations.md#release-verification)
