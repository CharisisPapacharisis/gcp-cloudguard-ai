# Security and data protection

CloudGuard AI uses synthetic documents to demonstrate access controls for
an internal knowledge assistant. The threat register describes the controls
implemented in the lab. The residual risks identify where those controls need
more verification or stronger safeguards before a production rollout.

## Security model

```text
Google sign-in and Identity-Aware Proxy (IAP)
  -> signed assertion verification and server-side role mapping
  -> classification filter before BigQuery vector ranking
  -> application authorization recheck
  -> relevance and optional Model Armor checks
  -> authorized chunks become untrusted reference context
  -> Gemini generation and optional response inspection
```

Workload identity and end-user identity are different. The Cloud Run service
account can read the dataset and call managed APIs; the verified user's mapped
role determines which classifications may enter retrieval and model context.
Clients cannot supply a role. The runtime dataset grant spans classifications,
so both application authorization checks are essential.

Protected assets include document content and metadata, identity and roles,
embeddings and retrieval results, prompts and answers, credentials, runtime
permissions, Terraform state, and deployment configuration.

### Identity-Aware Proxy

The IAP console shows IAP enabled for the lab's Cloud Run service, with IAM as
the access method.

[![Identity-Aware Proxy enabled for the cloudguard-dev Cloud Run service in europe-north1](images/iap-enabled.png)](images/iap-enabled.png)

### Model Armor

The lab's regional Model Armor template has prompt-injection and jailbreak
detection enabled at high confidence.

[![Model Armor template showing the europe-west4 location and prompt-injection detection settings](images/model-armor-template.png)](images/model-armor-template.png)

## Threat register

| ID | Threat | Current defense | Status |
|---|---|---|---|
| T-01 | Unauthenticated request | Private Cloud Run plus IAP | Implemented; some setup is Console-managed |
| T-02 | Forged identity | Signed IAP JWT verification | Implemented; expand dedicated JWT tests |
| T-03 | Client chooses another role | Trusted email-to-role mapping | Implemented and tested |
| T-04 | Restricted retrieval | Role-derived SQL filter before ranking | Implemented and negatively tested |
| T-05 | Faulty retriever leaks a chunk | Pre-LLM authorization recheck | Implemented and tested |
| T-06 | Prompt injection | Untrusted-context prompt boundary plus Model Armor | Partial; detection was incomplete |
| T-07 | Sensitive-data disclosure | Optional ingestion-time body redaction | Partial; metadata, queries, and responses are out of scope |
| T-08 | Excessive cloud privilege | Dedicated runtime identity | Partial; dataset read spans classifications |

Supporting controls include Application Default Credentials, public-access
prevention on the source bucket, generic downstream error responses, stable
classification metadata on chunks, and guards that prevent the synthetic local
identity from activating on Cloud Run.

## Sensitive Data Protection

Set `INGEST_REDACT_PII=1` to redact configured findings in each document body
before chunking and embedding:

```powershell
uv run python -m scripts.ingest_cloud
```

The integration uses the regional Sensitive Data Protection endpoint in
`europe`. Original Cloud Storage objects and metadata such as titles remain
unchanged; keep sensitive values out of metadata. Query and answer redaction
are not part of this control. A redaction failure stops ingestion before
embedding or replacing the table.

The standalone live experiment is billable and requires Application Default
Credentials:

```powershell
uv run python -m scripts.evaluate_pii
```

It uses synthetic text, reports finding types rather than sensitive values,
and verifies that a test email is transformed. `tests/test_pii.py` verifies
request construction without cloud calls. The initial wider detector set
(email, phone, person name, location, and date) showed that generic entities
can over-redact ordinary policy text. Enable only detectors justified by the
data classification and review precision before deployment.

## Security invariants

Changes must preserve these properties:

1. Unauthorized chunks never enter retrieval results or model context.
2. A client cannot choose or override its role.
3. Unknown classifications fail closed.
4. Synthetic local identity never activates on Cloud Run.
5. Document or model instructions cannot grant data access.
6. Automated tests require no cloud credentials and expose no secrets.

## Prioritized residual risks

1. **Grounding and relevance — high.** The `0.32` distance threshold is based
   on a small synthetic set; one negative case still retained context. Citation
   checks and manual scoring are offline, not an independent runtime gate.
2. **Defense-in-depth authorization — high.** Add BigQuery row-level security
   or authorized views so bypassing both application checks does not expose all
   classifications through the workload identity.
3. **Prompt injection — high.** Model Armor blocked one of two tested malicious
   retrieved passages. Treat screening as defense in depth, expand repeatable
   adversarial tests, and preserve the trusted prompt boundary.
4. **Ingestion integrity — medium.** Full replacement lacks signed provenance,
   versioned rollback, incremental deletion handling, and policy synchronization.
5. **Telemetry — medium.** Formalize redaction and retention policy; do not log
   prompts, chunks, answers, credentials, or sensitive provider errors.
6. **Availability and cost abuse — medium.** Add per-user limits, broader quota
   monitoring, production SLOs, and enforced budget controls.
7. **Reproducibility — medium.** Move Terraform state to a protected backend,
   use immutable image tags, and bring remaining IAP/Cloud Run setup into code.

Recalibrate retrieval and security evaluations whenever the corpus, models,
prompt, detectors, or authorization policy changes. See
[Evaluation](evaluation.md) for the evidence behind current claims.
