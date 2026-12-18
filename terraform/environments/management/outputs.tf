output "organization_id" {
  description = "AWS Organization ID."
  value       = module.organization.organization_id
}

output "organization_arn" {
  description = "AWS Organization ARN."
  value       = module.organization.organization_arn
}

output "root_id" {
  description = "AWS Organization root ID."
  value       = module.organization.root_id
}

output "workloads_ou_id" {
  description = "Workloads Organizational Unit ID."
  value       = module.organization.workloads_ou_id
}

output "security_ou_id" {
  description = "Security Organizational Unit ID."
  value       = module.organization.security_ou_id
}

output "shared_services_ou_id" {
  description = "SharedServices Organizational Unit ID."
  value       = module.organization.shared_services_ou_id
}

output "account_ids" {
  description = "Map of organization member account names to IDs."
  value       = module.organization.account_ids
}

output "scp_policy_ids" {
  description = "Map of deployed Service Control Policy IDs."
  value       = module.scp.policy_ids
}

output "scp_attachment_ids" {
  description = "Map of SCP attachment IDs on the Workloads OU."
  value       = module.scp.attachment_ids
}

output "budget_name" {
  description = "Monthly FinOps AWS Budget name."
  value       = module.budgets.budget_name
}

output "budget_arn" {
  description = "Monthly FinOps AWS Budget ARN."
  value       = module.budgets.budget_arn
}

output "budget_sns_topic_arn" {
  description = "SNS topic ARN for budget threshold alerts."
  value       = module.budgets.sns_topic_arn
}

output "budget_sqs_queue_url" {
  description = "SQS alert log queue URL subscribed to budget notifications."
  value       = module.budgets.sqs_queue_url
}
