
locals {
  name_prefix = "cloudguard-${var.environment}"
}

resource "google_project_service" "required" {
  for_each = toset([
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "aiplatform.googleapis.com",
    "bigquery.googleapis.com",
    "storage.googleapis.com",
    "secretmanager.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
    "iam.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "iap.googleapis.com",
    "modelarmor.googleapis.com",
    "dlp.googleapis.com",
    "billingbudgets.googleapis.com",
  ])

  project = var.project_id
  service = each.value

  disable_on_destroy = false
}

resource "google_service_account" "app_runtime" {
  account_id   = "cloudguard-runtime"
  display_name = "CloudGuard AI runtime identity"

  depends_on = [
    google_project_service.required
  ]
}

resource "google_artifact_registry_repository" "containers" {
  location      = var.region
  repository_id = local.name_prefix
  description   = "CloudGuard AI container images"
  format        = "DOCKER"

  depends_on = [
    google_project_service.required
  ]
}


resource "google_project_iam_member" "runtime_model_access" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.app_runtime.email}"
}


resource "google_project_iam_member" "runtime_model_armor" {
  project = var.project_id
  role    = "roles/modelarmor.user"

  member = "serviceAccount:${google_service_account.app_runtime.email}"

  depends_on = [
    google_project_service.required
  ]
}
