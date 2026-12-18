variable "recorder_name" {
  description = "Name of the AWS Config configuration recorder."
  type        = string
  default     = "enterprise-config-recorder"
}

variable "delivery_channel_name" {
  description = "Name of the AWS Config delivery channel."
  type        = string
  default     = "enterprise-config-delivery-channel"
}

variable "delivery_bucket_name" {
  description = "Name of the S3 bucket receiving AWS Config snapshots and history."
  type        = string
  default     = "enterprise-security-config-snapshots-000000000000"
}

variable "kms_alias_name" {
  description = "KMS key alias for AWS Config snapshot encryption."
  type        = string
  default     = "alias/enterprise-config-snapshots"
}

variable "rule_name" {
  description = "Name of the AWS Config managed rule checking public S3 read access."
  type        = string
  default     = "s3-bucket-public-read-prohibited"
}
