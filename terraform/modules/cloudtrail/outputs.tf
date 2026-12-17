output "trail_name" {
  description = "Name of the CloudTrail trail."
  value       = aws_cloudtrail.global.name
}

output "trail_arn" {
  description = "ARN of the CloudTrail trail."
  value       = aws_cloudtrail.global.arn
}

output "audit_bucket_name" {
  description = "Name of the encrypted Security CloudTrail S3 bucket."
  value       = aws_s3_bucket.audit_logs.id
}

output "audit_bucket_arn" {
  description = "ARN of the encrypted Security CloudTrail S3 bucket."
  value       = aws_s3_bucket.audit_logs.arn
}

output "kms_key_arn" {
  description = "ARN of the KMS CMK encrypting CloudTrail logs."
  value       = aws_kms_key.cloudtrail.arn
}
