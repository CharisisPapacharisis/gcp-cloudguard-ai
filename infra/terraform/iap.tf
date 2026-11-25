
resource "google_iap_web_cloud_run_service_iam_member" "developer_access" {
  project                = var.project_id
  location               = var.region
  cloud_run_service_name = "cloudguard-dev"

  role   = "roles/iap.httpsResourceAccessor"
  member = "user:${var.iap_user_email}"
}
