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
