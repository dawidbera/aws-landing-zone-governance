variable "organization_name" {
  description = "Descriptive prefix for organization tags and naming."
  type        = string
  default     = "enterprise-landing-zone"
}

variable "account_email_domain" {
  description = "Email domain used when provisioning organization member accounts."
  type        = string
  default     = "landingzone.internal"
}

variable "enabled_policy_types" {
  description = "Organization policy types enabled on the root."
  type        = list(string)
  default     = ["SERVICE_CONTROL_POLICY", "TAG_POLICY"]
}
