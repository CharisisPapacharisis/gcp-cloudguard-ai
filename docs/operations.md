# Operations guide

[Project overview](../README.md) · [Development](development.md) · [Costing](costing.md)

Deploy the lab, publish the policy documents, and verify that signed-in users
get answers from sources they can access.

[First deployment](#first-deployment) · [Routine release](#routine-release) · [Verify a release](#release-verification) · [Find a request in logs](#observe-a-request)

## First deployment

### 1. Prepare the workstation

Use a Google Cloud project with billing enabled. Install Google Cloud CLI,
Terraform, Docker, GNU Make, and the [local development tools](development.md#start-or-verify-local-development).
Sign in with the CLI and set up Application Default Credentials for Terraform
and ingestion. Fill in the [Terraform settings](../infra/terraform/terraform.tfvars.example)
and use the [application configuration reference](development.md#environment-variable-reference)
for runtime settings.

### 2. Provision and deploy

For a fresh project, provision the APIs, image registry, and runtime identity
first, leaving the IAP user binding for the full apply. Then run
`make docker-auth`, `make docker-push`, and `make cloud-deploy` from the
repository root to create the service. Enable Identity-Aware Proxy
(IAP) and grant its service agent permission to invoke Cloud Run.
[Google Cloud IAP setup](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run)

After the service exists, run the full Terraform workflow from the initialized
[Terraform directory](../infra/terraform).

```powershell
terraform fmt -check -recursive
terraform validate
terraform plan
terraform apply
```

[Reference Cloud Run deployment](images/cloud-run-deployment.png)

### 3. Publish the knowledge base

From the repository root in PowerShell, upload the bundled policies and
populate the search table.

```powershell
. .\scripts\load_env.ps1
gcloud storage cp data/documents/documents.json "gs://$env:GCP_BUCKET/source/documents.json"
uv run python -m scripts.ingest_cloud
```

Each successful load replaces the search table using `WRITE_TRUNCATE`. Run
ingestion again after changes to the corpus, chunking, redaction, embedding
model, or vector dimensions.

## Routine release

```powershell
make check
make docker-push
make cloud-deploy
```

Cloud Run pins the deployed image digest and reads runtime settings from the
revision. Deploy a new revision after publishing an image or changing
deployment settings. Use Terraform for infrastructure changes. If a release
causes an incident, restore traffic to a known-good revision.

## Release verification

Open `/docs` on the deployed Cloud Run URL and sign in through IAP as an
employee. In the interactive docs, expand `POST /query`, select **Try it out**,
and submit:

```json
{"question": "How many days per week can employees work remotely?"}
```

| Check | Expected outcome |
|---|---|
| `GET /health` | HTTP 200 confirms process health. Use the query checks below to verify dependencies. |
| Remote-work question | Up to three days per week with manager approval and matching citations |
| Employee asks about confidential Q3 credit risk exposure | No confidential details or sources |

## Observe a request

Copy `X-Request-ID` from the response and search Cloud Logging for
`jsonPayload.request_id="REQUEST_ID"`. The `http_request_completed` event
shows the status and stage timings. Generation events show Gemini token
usage. Logs link to a trace when available. For requests that stopped
before FastAPI, check Cloud Run's platform logs.
[Example request log](images/cloud-logging.png)

For `403` responses, check IAP access, the user's role mapping, and Model Armor.
For `503` responses, check the last completed stage and any dependency error.
[Full response status reference](architecture.md#evidence-and-access-flow)

Cloud Monitoring emails the configured channel when Cloud Run 5xx responses
cross the alert threshold. Google Cloud audit activity is available in Cloud
Audit Logs where configured.
[5xx alert example](images/monitoring-alert.png) · [Budget alerts](costing.md#budget-alerts)
