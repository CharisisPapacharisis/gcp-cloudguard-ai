
# CloudGuard AI — Operational Monitoring

variable "alert_email" {
  description = "Email address for operational alerts"
  type        = string
  sensitive   = true
}

resource "google_monitoring_notification_channel" "email" {
  project      = var.project_id
  display_name = "CloudGuard AI Operations"
  type         = "email"

  labels = {
    email_address = var.alert_email
  }

  depends_on = [
    google_project_service.required
  ]
}

resource "google_monitoring_alert_policy" "cloud_run_5xx" {
  project      = var.project_id
  display_name = "CloudGuard AI - Cloud Run 5xx errors"
  combiner     = "OR"
  enabled      = true

  conditions {
    display_name = "Elevated 5xx response count"

    condition_threshold {
      filter = join(" AND ", [
        "resource.type=\"cloud_run_revision\"",
        "resource.labels.service_name=\"cloudguard-dev\"",
        "metric.type=\"run.googleapis.com/request_count\"",
        "metric.labels.response_code_class=\"5xx\"",
      ])

      comparison      = "COMPARISON_GT"
      threshold_value = 0.01
      duration        = "0s"

      aggregations {
        alignment_period   = "300s"
        per_series_aligner = "ALIGN_RATE"

        cross_series_reducer = "REDUCE_SUM"
        group_by_fields = [
          "resource.label.service_name"
        ]
      }

      trigger {
        count = 1
      }
    }
  }

  notification_channels = [
    google_monitoring_notification_channel.email.name
  ]

  documentation {
    content = <<-EOT
CloudGuard AI has exceeded its configured Cloud Run
5xx error threshold.

Service: cloudguard-dev
Region: europe-north1

Investigation:
1. Open Cloud Run and inspect request metrics.
2. Open Cloud Logging.
3. Filter logs to cloudguard-dev.
4. Look for http_request_completed with status_code >= 500.
5. Inspect the relevant request ID and stage timings.
6. Check Gemini, BigQuery, and Model Armor failures.

See docs/runbook.md in the CloudGuard AI repository.
EOT

    mime_type = "text/markdown"
  }

  depends_on = [
    google_project_service.required
  ]
}
