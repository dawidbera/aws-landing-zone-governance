variable "trail_name" {
  description = "Name of the global multi-region CloudTrail audit trail."
  type        = string
  default     = "enterprise-global-audit-trail"
}

variable "bucket_name" {
  description = "Name of the centralized Security S3 bucket for CloudTrail logs."
  type        = string
  default     = "enterprise-security-cloudtrail-logs-000000000000"
}

variable "kms_alias_name" {
  description = "Alias for the KMS CMK encrypting CloudTrail logs."
  type        = string
  default     = "alias/enterprise-cloudtrail-logs"
}

variable "s3_key_prefix" {
  description = "Optional S3 key prefix for CloudTrail log delivery."
  type        = string
  default     = "org-audit"
}
