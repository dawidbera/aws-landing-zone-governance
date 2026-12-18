output "cloudtrail_name" {
  description = "Name of the global CloudTrail audit trail."
  value       = module.cloudtrail.trail_name
}

output "cloudtrail_arn" {
  description = "ARN of the global CloudTrail audit trail."
  value       = module.cloudtrail.trail_arn
}

output "audit_bucket_name" {
  description = "Centralized encrypted CloudTrail audit S3 bucket name."
  value       = module.cloudtrail.audit_bucket_name
}

output "kms_key_arn" {
  description = "KMS CMK ARN encrypting CloudTrail logs."
  value       = module.cloudtrail.kms_key_arn
}

output "config_recorder_name" {
  description = "AWS Config configuration recorder name."
  value       = module.config.recorder_name
}

output "config_delivery_bucket_name" {
  description = "AWS Config delivery S3 bucket name."
  value       = module.config.delivery_bucket_name
}

output "config_rule_name" {
  description = "AWS Config compliance rule name."
  value       = module.config.config_rule_name
}
