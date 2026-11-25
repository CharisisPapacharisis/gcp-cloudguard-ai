# GCP Deployment Runbook

This is the operator playbook for provisioning, ingesting, deploying, and
verifying CloudGuard AI. Run commands from the repository root in PowerShell.
For design rationale, see [Architecture](architecture.md).

## 1. Prerequisites

Install Google Cloud CLI, Terraform 1.6 or newer, Docker Desktop, Python 3.13,
`uv`, and GNU Make. Authenticate both gcloud and local Python clients:

```powershell
gcloud auth login
gcloud auth application-default login
```

Copy `.env.example` to `.env` and configure the project, resource names,
models, locations, and embedding dimensions. `.env` must not be committed.

Terraform uses `infra/terraform/terraform.tfvars`, not `.env`:

```hcl
project_id  = "your-project-id"
region      = "europe-north1"
environment = "dev"
```

## 2. Provision foundational resources

```powershell
terraform -chdir=infra/terraform init
terraform -chdir=infra/terraform fmt -check -recursive
terraform -chdir=infra/terraform validate
terraform -chdir=infra/terraform plan
terraform -chdir=infra/terraform apply
```

Terraform enables APIs and creates the Artifact Registry repository, private
source bucket, BigQuery dataset/table, runtime service account, Model Armor
template, IAP user-access binding, and required IAM grants. The Model Armor
resource was imported after its initial Console creation; future changes are
managed from `infra/terraform/model_armor.tf`.

State is currently local at `infra/terraform/terraform.tfstate`. Do not commit
it. Move shared environments to a protected remote backend before multiple
operators manage infrastructure.

## 3. Upload and ingest documents

Load `.env` if you want to use its values in manual PowerShell commands:

```powershell
. .\scripts\load_env.ps1
```

Upload the synthetic collection to the object expected by ingestion:

```powershell
gcloud storage cp data/documents/documents.json `
  "gs://$($env:GCP_PROJECT_ID)-documents/source/documents.json"
```

Run ingestion:

```powershell
uv run python -m scripts.ingest_cloud
```

The script downloads the JSON, reuses application chunking, embeds each chunk,
and loads BigQuery with `WRITE_TRUNCATE`. Every rerun replaces the table and
incurs embedding API usage.

Changing `EMBEDDING_MODEL` or `EMBEDDING_DIMENSIONS` requires complete
re-ingestion so stored document vectors match future query vectors.

## 4. Build and push the container

Configure Docker authentication once per machine or credential reset:

```powershell
make docker-auth
```

Build and push the image configured in `.env`:

```powershell
make docker-push
```

The image URI is:

```text
REGION-docker.pkg.dev/PROJECT/ARTIFACT_REPOSITORY/IMAGE:TAG
```

Pushing updates Artifact Registry only. Existing Cloud Run revisions continue
using their resolved image digest.

## 5. Deploy a Cloud Run revision

```powershell
make cloud-deploy
```

The target deploys the configured image with private invocation, the
Terraform-created runtime identity, bounded CPU/memory/scaling, and model,
embedding, BigQuery, and feature settings from `.env`. It explicitly disables
the local development identity.

`cloud-deploy` does not build or push. The release sequence is:

```powershell
make docker-push
make cloud-deploy
```

Prefer immutable release tags such as a version or commit SHA over `latest`
when repeatable rollback matters.

### Current IAP ownership

IAP was enabled manually from the Cloud Run Security tab. During that action,
the Google Cloud Console created the Google-managed IAP service agent and
automatically granted it `roles/run.invoker` on this Cloud Run service:

```text
service-PROJECT_NUMBER@gcp-sa-iap.iam.gserviceaccount.com
```

This is a service-level IAM binding, so it does not necessarily appear in the
project-level IAM principal list. Inspect it with:

```powershell
gcloud run services get-iam-policy "cloudguard-dev" `
  --project "YOUR_PROJECT_ID" `
  --region "europe-north1"
```

IAP enablement, Custom OAuth, and the service-agent invoker binding are
Console-managed. Authorized end-user access is declared in
`infra/terraform/iap.tf` through `iap_user_email`. This is deliberately split
ownership because Cloud Run itself is CLI-managed; if Cloud Run moves under
Terraform, migrate IAP enablement and the service-agent binding as well.

## 6. Verify the private service

Start an authenticated local proxy and leave it running:

```powershell
make cloud-proxy
```

Use another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8081/health
```

Open <http://127.0.0.1:8081/docs>. If the port is occupied:

```powershell
make cloud-proxy CLOUD_PROXY_PORT=8082
```

When a deliberately deployed revision has `ENABLE_MODEL_TEST=1`, run the smoke
tests:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8081/model-test
Invoke-RestMethod -Method Post http://127.0.0.1:8081/rag-test
```

For direct browser access, open the IAP-protected Cloud Run URL and sign in with
an email assigned to exactly one configured application role. `/query` derives
its user and role from the verified IAP assertion; missing or invalid identity
returns `401`, while an authenticated email without one unambiguous role mapping
returns `403`.

## 7. Operational verification

After deployment, verify:

- the service reports the expected image digest and newest revision;
- unauthenticated requests to the public service URL are rejected;
- the runtime service account is `cloudguard-runtime`;
- `/model-test` reports the expected model and usage when enabled;
- `/rag-test` returns only employee-authorized sources;
- logs contain no document bodies, prompts, credentials, or sensitive output;
- billing, quota, and budget alerts reflect embedding and generation usage.

## Troubleshooting

### Proxy port is already in use

Use another `CLOUD_PROXY_PORT` or stop the existing listener. The proxy is a
local authenticated tunnel, not a deployment.

### Test endpoint returns 404

`/model-test` and `/rag-test` are hidden when `ENABLE_MODEL_TEST=0`. The
standard Make target deliberately forces this value for Cloud Run, regardless
of `.env`. Temporarily change the deployment setting and create a new revision
only when an intentional cloud smoke test requires these endpoints.

### Cloud Run still serves old code

Push the image, then deploy a new revision. Cloud Run pins revisions to image
digests and does not watch a mutable registry tag.

### Embedding or vector dimension error

Align the embedding model and dimensions used by ingestion and Cloud Run, then
rerun ingestion.

### BigQuery location error

`BIGQUERY_LOCATION` must match the dataset location provisioned by Terraform
(`EU` in the current configuration).

### Local ingestion authentication error

Run `gcloud auth application-default login` and confirm the account can read
Storage, write BigQuery data, and call Vertex AI.

## Teardown caution

Review a destroy plan before removing resources:

```powershell
terraform -chdir=infra/terraform plan -destroy
```

The bucket does not force deletion and the BigQuery dataset does not delete
contents automatically. These safeguards may block destruction while data
exists, which is preferable to accidental loss.


### Manual Setup — IAP Authentication

CloudGuard AI uses Identity-Aware Proxy (IAP) to protect browser access to Cloud Run.

Because the GCP project uses a personal Google account rather than a Google Workspace organization, additional configuration was required:

1. Enabled IAP for the Cloud Run service `cloudguard-dev`.
2. Configured **Custom OAuth** instead of Google-managed OAuth.
3. Configured Google Auth Platform for external users and authorized the personal Gmail account.
4. Granted the account **IAP-secured Web App User** (`roles/iap.httpsResourceAccessor`).
5. Verified Google sign-in and access to the application's `/docs` endpoint.

**Infrastructure-as-code status:**
- IAP activation is preserved through the Makefile's `--iap` deployment flag.
- Custom OAuth configuration remains manually managed.
- IAP end-user access is managed through Terraform's `iap_user_email` variable.
- The Google-managed IAP service agent's Cloud Run invoker binding remains
  attached to the service and is not currently declared in Terraform.
- OAuth client secrets must never be committed to GitHub.

**Reproducibility:** A new deployment requires recreating the Custom OAuth configuration and granting authorized users IAP access.
