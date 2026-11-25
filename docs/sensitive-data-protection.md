# CloudGuard AI — Sensitive Data Protection Assessment

## Objective

Evaluate Google Cloud Sensitive Data Protection for detecting and transforming sensitive information in fictional financial-services documents.

Cloud ingestion can use `PIIService` to redact each document body before
chunking and embedding. Set `INGEST_REDACT_PII=1` in `.env` and run
`uv run python -m scripts.ingest_cloud` with Application Default Credentials
that can call the DLP API. This rerun replaces the BigQuery chunk table on
success. A redaction error stops the run before embeddings or a table load.

The original Cloud Storage file and document metadata, including titles,
are retained as-is. Keep sensitive values out of metadata. Query and
response redaction are outside this ingestion step.

## Architecture

- Service: Google Cloud Sensitive Data Protection
- API: dlp.googleapis.com
- Processing location: `europe`
- API endpoint: dlp.eu.rep.googleapis.com
- Execution: Local Python script using Application Default Credentials
- Cloud Run integration: Not enabled

Run the experiment from the repository root after Application Default
Credentials are configured:

```powershell
uv run python -m scripts.evaluate_pii
```

The script sends synthetic text to the regional API, prints detected
information-type metadata and the transformed text, and asserts that the
email value was removed. This is a billable live-cloud check, not a pytest
unit test. `tests/test_pii.py` separately verifies request construction with a
fake client and makes no cloud calls.

## Experiment 1 — Email Detection and Redaction

**Input:** Fictional customer mortgage-review text containing an email address.

**Detection configuration:** EMAIL_ADDRESS

**Expected behavior:** Identify the email address and replace it with a non-sensitive placeholder.

**Actual result:** Pending execution.

## Experiment 2 — Multiple Information Types

**Input:** Fictional customer text containing a name, email address and telephone number.

**Detection configuration:**
- EMAIL_ADDRESS
- PHONE_NUMBER
- PERSON_NAME

**Expected behavior:** Detect supported information types and replace identified values with their information-type labels.

**Actual result:** Pending execution.

## Security and Governance Findings

1. Sensitive-data detection and de-identification are different operations.
2. Detectors may generate false positives and false negatives.
3. De-identification doesn't replace RBAC or IAM.
4. Ingestion-time de-identification can reduce the amount of personal information stored in an AI retrieval index.
5. Runtime redaction allows more flexible policies but introduces additional latency and API costs.
6. Different users may require different access to original and de-identified information.

## Recommended Architecture

For general company-policy retrieval, perform de-identification before generating embeddings when personal identifiers are unnecessary.

Preserve original data in a separately restricted repository where business or regulatory requirements justify retention.

## Current Limitations

- No production data was tested.
- No continuous detection workflow is deployed.
- Ingestion redaction requires explicit opt-in and covers configured infoTypes.
- No custom detectors for bank-specific account references.
- Detection accuracy and costs have not been benchmarked at scale.

## Next Steps

- Record actual detection and transformation results.
- Assess whether de-identification should be integrated into ingestion.
- Include sensitive-data risks and residual controls in the final security review.
