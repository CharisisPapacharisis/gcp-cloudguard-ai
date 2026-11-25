
resource "google_model_armor_template" "cloudguard" {
  project     = var.project_id
  location    = "europe-west4"
  template_id = "cloudguard-ai-security"

  filter_config {
    pi_and_jailbreak_filter_settings {
      filter_enforcement = "ENABLED"
      confidence_level   = "HIGH"
    }

    rai_settings {
      rai_filters {
        filter_type      = "HATE_SPEECH"
        confidence_level = "HIGH"
      }

      rai_filters {
        filter_type      = "DANGEROUS"
        confidence_level = "HIGH"
      }

      rai_filters {
        filter_type      = "SEXUALLY_EXPLICIT"
        confidence_level = "HIGH"
      }

      rai_filters {
        filter_type      = "HARASSMENT"
        confidence_level = "HIGH"
      }
    }
  }

  template_metadata {
    enforcement_type        = "INSPECT_AND_BLOCK"
    log_template_operations = false
    log_sanitize_operations = false

    filter_version_selector {
      alias = "FILTER_VERSION_ALIAS_STABLE"
    }

    multi_language_detection {
      enable_multi_language_detection = false
    }
  }
}
