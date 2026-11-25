
variable "project_id" {
  description = "Existing Google Cloud project ID"
  type        = string
}

variable "region" {
  description = "Primary Google Cloud region"
  type        = string
  default     = "europe-north1"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}


variable "iap_user_email" {
  type        = string
  description = "Google account authorized to access CloudGuard AI through IAP"
}
