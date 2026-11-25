
resource "google_storage_bucket" "documents" {
  name                        = "${var.project_id}-documents"
  location                    = "EU"
  uniform_bucket_level_access = true
  force_destroy               = false

  public_access_prevention = "enforced"

  depends_on = [
    google_project_service.required
  ]
}

resource "google_bigquery_dataset" "rag" {
  dataset_id = "cloudguard_rag"
  project    = var.project_id
  location   = "EU"

  description = "CloudGuard AI RAG documents and embeddings"

  delete_contents_on_destroy = false

  depends_on = [
    google_project_service.required
  ]
}

resource "google_bigquery_table" "chunks" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.rag.dataset_id
  table_id   = "document_chunks"

  deletion_protection = false

  schema = jsonencode([
    {
      name = "chunk_id"
      type = "STRING"
      mode = "REQUIRED"
    },
    {
      name = "document_id"
      type = "STRING"
      mode = "REQUIRED"
    },
    {
      name = "title"
      type = "STRING"
      mode = "REQUIRED"
    },
    {
      name = "classification"
      type = "STRING"
      mode = "REQUIRED"
    },
    {
      name = "version"
      type = "STRING"
      mode = "NULLABLE"
    },
    {
      name = "department"
      type = "STRING"
      mode = "NULLABLE"
    },
    {
      name = "text"
      type = "STRING"
      mode = "REQUIRED"
    },
    {
      name = "embedding"
      type = "FLOAT64"
      mode = "REPEATED"
    }
  ])
}



resource "google_project_iam_member" "runtime_bigquery_jobs" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.app_runtime.email}"
}

resource "google_bigquery_dataset_iam_member" "runtime_bigquery_reader" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.rag.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.app_runtime.email}"
}
