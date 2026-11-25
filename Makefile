PYTHON := uv run python
PYTEST := uv run pytest
RUFF := uv run ruff
UVICORN := uv run uvicorn

HOST ?= 127.0.0.1
PORT ?= 8000
CLOUD_PROXY_PORT ?= 8081

include .env

GCP_IMAGE_URI = $(GCP_REGION)-docker.pkg.dev/$(GCP_PROJECT_ID)/$(GCP_ARTIFACT_REPOSITORY)/$(GCP_IMAGE_NAME):$(GCP_IMAGE_TAG)
GCP_RUNTIME_SERVICE_ACCOUNT = $(shell terraform -chdir=infra/terraform output -raw runtime_service_account)
CLOUD_RUN_CORE_ENV = APP_ENV=cloud|CLOUDGUARD_LOCAL_DEV=0|GCP_PROJECT_ID=$(GCP_PROJECT_ID)|GEMINI_MODEL=$(GEMINI_MODEL)|GEMINI_LOCATION=$(GEMINI_LOCATION)|ENABLE_MODEL_TEST=0
CLOUD_RUN_RAG_ENV = BIGQUERY_DATASET=$(BIGQUERY_DATASET)|BIGQUERY_LOCATION=$(BIGQUERY_LOCATION)|EMBEDDING_MODEL=$(EMBEDDING_MODEL)|EMBEDDING_LOCATION=$(EMBEDDING_LOCATION)|EMBEDDING_DIMENSIONS=$(EMBEDDING_DIMENSIONS)|RAG_MAX_DISTANCE=$(RAG_MAX_DISTANCE)
CLOUD_RUN_IAP_ENV = IAP_AUDIENCE=$(IAP_AUDIENCE)|IAP_EMPLOYEE_EMAILS=$(IAP_EMPLOYEE_EMAILS)|IAP_RISK_EMAILS=$(IAP_RISK_EMAILS)|IAP_COMPLIANCE_EMAILS=$(IAP_COMPLIANCE_EMAILS)
CLOUD_RUN_MODEL_ARMOR_ENV = MODEL_ARMOR_ENABLED=$(MODEL_ARMOR_ENABLED)|MODEL_ARMOR_LOCATION=$(MODEL_ARMOR_LOCATION)|MODEL_ARMOR_TEMPLATE=$(MODEL_ARMOR_TEMPLATE)

.DEFAULT_GOAL := help

.PHONY: help sync dev serve test test-verbose lint format fix check load-env docker-auth docker-build docker-push cloud-deploy cloud-proxy

# List the supported development and cloud operations.
help:
	@echo make sync         - Install or update the locked environment
	@echo make dev          - Start the API with automatic reload
	@echo make serve        - Start the API without automatic reload
	@echo make test         - Run the pytest suite
	@echo make test-verbose - Run tests with verbose output
	@echo make lint         - Check Ruff linting and formatting
	@echo make format       - Format the Python code with Ruff
	@echo make fix          - Apply safe Ruff fixes and formatting
	@echo make check        - Run all linting, formatting, and test checks
	@echo make load-env     - Open PowerShell with variables loaded from .env
	@echo make docker-auth  - Sign in to GCP and configure Docker authentication
	@echo make docker-build - Build the container image locally
	@echo make docker-push  - Build and push the image to Artifact Registry
	@echo make cloud-deploy - Deploy the configured image to Cloud Run
	@echo make cloud-proxy  - Proxy the private Cloud Run service locally

# Synchronize the virtual environment from uv.lock.
sync:
	uv sync

# Run FastAPI locally with automatic source reload.
dev:
	$(UVICORN) app.main:app --reload --host $(HOST) --port $(PORT)

# Run FastAPI locally without automatic reload.
serve:
	$(UVICORN) app.main:app --host $(HOST) --port $(PORT)

# Run the complete automated test suite quietly.
test:
	$(PYTEST) -q

# Run the complete automated test suite with verbose output.
test-verbose:
	$(PYTEST) -v

# Check Python lint and formatting without changing files.
lint:
	$(RUFF) check .
	$(RUFF) format --check .

# Format Python source files with Ruff.
format:
	$(RUFF) format .

# Apply safe Ruff fixes and then format Python source files.
fix:
	$(RUFF) check --fix .
	$(RUFF) format .

# Combine lint, formatting, and tests as the local quality gate.
check: lint test

# Open a child PowerShell session populated from .env.
load-env:
	powershell.exe -NoProfile -NoExit -Command ". ./scripts/load_env.ps1"

# Configure gcloud and Docker authentication for Artifact Registry.
docker-auth:
	gcloud config set project "$(GCP_PROJECT_ID)"
	gcloud auth configure-docker "$(GCP_REGION)-docker.pkg.dev"

# Build and tag the application image for Artifact Registry.
docker-build:
	docker build --tag "$(GCP_IMAGE_URI)" .

# Build and push the configured image to Artifact Registry.
docker-push: docker-build
	docker push "$(GCP_IMAGE_URI)"

# Deploy the already-pushed image as a new private Cloud Run revision.
cloud-deploy:
	gcloud run deploy "$(GCP_SERVICE)" \
		--project "$(GCP_PROJECT_ID)" \
		--image "$(GCP_IMAGE_URI)" \
		--region "$(GCP_REGION)" \
		--platform managed \
		--service-account "$(GCP_RUNTIME_SERVICE_ACCOUNT)" \
		--no-allow-unauthenticated \
		--iap \
		--ingress all \
		--min 0 \
		--max 2 \
		--cpu 1 \
		--memory 512Mi \
		--port 8080 \
		--set-env-vars "^|^$(CLOUD_RUN_CORE_ENV)|$(CLOUD_RUN_RAG_ENV)|$(CLOUD_RUN_IAP_ENV)|$(CLOUD_RUN_MODEL_ARMOR_ENV)"

# Proxy the private Cloud Run service to a local authenticated port.
cloud-proxy:
	gcloud run services proxy "$(GCP_SERVICE)" \
		--project "$(GCP_PROJECT_ID)" \
		--region "$(GCP_REGION)" \
		--port "$(CLOUD_PROXY_PORT)"
