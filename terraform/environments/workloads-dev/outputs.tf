output "compliant_bucket_name" {
  description = "Compliant private S3 bucket simulating Workloads/Dev Java Backend (Proj 1)."
  value       = aws_s3_bucket.app_artifacts.id
}

output "compliant_bucket_arn" {
  description = "ARN of the compliant Workloads/Dev S3 bucket."
  value       = aws_s3_bucket.app_artifacts.arn
}

output "kms_key_arn" {
  description = "ARN of the Workloads/Dev KMS CMK."
  value       = aws_kms_key.workloads_dev.arn
}
