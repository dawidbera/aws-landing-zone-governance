variable "target_ou_id" {
  description = "Organizational Unit ID to which the governance SCPs are attached."
  type        = string
}

variable "allowed_regions" {
  description = "List of AWS regions allowed for workload resource provisioning."
  type        = list(string)
  default     = ["us-east-1", "eu-central-1"]
}

variable "required_tag_key" {
  description = "Mandatory resource tag key enforced on resource creation."
  type        = string
  default     = "ProjectName"
}

variable "exempt_global_actions" {
  description = "Global control-plane actions exempted from regional restriction SCP."
  type        = list(string)
  default = [
    "iam:*",
    "sts:*",
    "organizations:*",
    "budgets:*",
    "support:*",
    "cloudfront:*",
    "route53:*"
  ]
}

variable "tagged_creation_actions" {
  description = "Resource-creation actions requiring the mandatory governance tag."
  type        = list(string)
  default = [
    "ec2:RunInstances",
    "s3:CreateBucket",
    "rds:CreateDBInstance",
    "lambda:CreateFunction"
  ]
}
