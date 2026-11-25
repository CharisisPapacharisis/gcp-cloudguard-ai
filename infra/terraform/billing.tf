variable "budget_billing_account_id" {
  description = "Billing account ID for monthly budget alerts. Leave null to disable them."
  type        = string
  default     = null
}

variable "budget_service_ids" {
  description = "Cloud Billing Catalog service IDs keyed by cloud-run and ge-agent-platform."
  type        = map(string)
  default     = {}

  validation {
    condition = alltrue([
      for key, id in var.budget_service_ids :
      contains(["cloud-run", "ge-agent-platform"], key) && can(regex("^[0-9A-Fa-f]{4}(-[0-9A-Fa-f]{4}){2}$", id))
    ])
    error_message = "Use cloud-run or ge-agent-platform as keys and Cloud Billing Catalog IDs as values."
  }
}

locals {
  monthly_budget_amounts = {
    cloud-run         = 100
    ge-agent-platform = 300
  }
  monthly_budget_services = var.budget_billing_account_id == null ? {} : var.budget_service_ids
}

provider "google" {
  alias                 = "billing"
  project               = var.project_id
  region                = var.region
  billing_project       = var.project_id
  user_project_override = true
}

data "google_project" "budget_project" {
  count      = length(local.monthly_budget_services) == 0 ? 0 : 1
  project_id = var.project_id
}

resource "google_billing_budget" "monthly" {
  for_each = local.monthly_budget_services
  provider = google.billing

  depends_on = [google_project_service.required["billingbudgets.googleapis.com"]]

  billing_account = var.budget_billing_account_id
  display_name    = "${each.key}-monthly-alerts"

  budget_filter {
    projects        = ["projects/${data.google_project.budget_project[0].number}"]
    services        = ["services/${each.value}"]
    calendar_period = "MONTH"
  }

  amount {
    specified_amount {
      currency_code = "SEK"
      units         = tostring(local.monthly_budget_amounts[each.key])
    }
  }

  dynamic "threshold_rules" {
    for_each = [0.50, 0.80, 1.00]
    content {
      threshold_percent = threshold_rules.value
      spend_basis       = "CURRENT_SPEND"
    }
  }

}
