output "organization_id" {
  description = "AWS Organization ID."
  value       = aws_organizations_organization.this.id
}

output "organization_arn" {
  description = "AWS Organization ARN."
  value       = aws_organizations_organization.this.arn
}

output "root_id" {
  description = "AWS Organization root ID."
  value       = local.root_id
}

output "workloads_ou_id" {
  description = "ID of the Workloads Organizational Unit."
  value       = aws_organizations_organizational_unit.this["workloads"].id
}

output "security_ou_id" {
  description = "ID of the Security Organizational Unit."
  value       = aws_organizations_organizational_unit.this["security"].id
}

output "shared_services_ou_id" {
  description = "ID of the SharedServices Organizational Unit."
  value       = aws_organizations_organizational_unit.this["shared_services"].id
}

output "account_ids" {
  description = "Map of landing zone account names to AWS account IDs."
  value       = { for k, acct in aws_organizations_account.this : k => acct.id }
}
