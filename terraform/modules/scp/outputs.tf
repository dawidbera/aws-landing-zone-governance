output "policy_ids" {
  description = "Map of SCP logical names to AWS Organizations policy IDs."
  value       = { for k, p in aws_organizations_policy.this : k => p.id }
}

output "policy_arns" {
  description = "Map of SCP logical names to AWS Organizations policy ARNs."
  value       = { for k, p in aws_organizations_policy.this : k => p.arn }
}

output "attachment_ids" {
  description = "Map of SCP attachment IDs on the target OU."
  value       = { for k, a in aws_organizations_policy_attachment.workloads : k => a.id }
}
