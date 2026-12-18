output "recorder_name" {
  description = "Name of the AWS Config configuration recorder."
  value       = aws_config_configuration_recorder.this.name
}

output "delivery_channel_name" {
  description = "Name of the AWS Config delivery channel."
  value       = aws_config_delivery_channel.this.name
}

output "delivery_bucket_name" {
  description = "Name of the AWS Config S3 delivery bucket."
  value       = aws_s3_bucket.config_delivery.id
}

output "config_role_arn" {
  description = "ARN of the IAM role assumed by AWS Config."
  value       = aws_iam_role.config.arn
}

output "config_rule_name" {
  description = "Name of the S3 public-read prohibition Config rule."
  value       = aws_config_config_rule.s3_public_read_prohibited.name
}

output "config_rule_arn" {
  description = "ARN of the S3 public-read prohibition Config rule."
  value       = aws_config_config_rule.s3_public_read_prohibited.arn
}
