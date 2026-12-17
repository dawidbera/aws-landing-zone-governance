locals {
  policies = {
    deny_outside_allowed_regions = {
      name        = "DenyOutsideAllowedRegions"
      description = "Restrict workload API calls to approved AWS regions while exempting global control-plane services."
      content = jsonencode({
        Version = "2012-10-17"
        Statement = [
          {
            Sid       = "DenyOutsideAllowedRegions"
            Effect    = "Deny"
            NotAction = var.exempt_global_actions
            Resource  = "*"
            Condition = {
              StringNotEquals = {
                "aws:RequestedRegion" = var.allowed_regions
              }
            }
          }
        ]
      })
    }

    require_project_name_tag = {
      name        = "RequireProjectNameTag"
      description = "Deny workload resource creation when the mandatory ProjectName tag is missing."
      content = jsonencode({
        Version = "2012-10-17"
        Statement = [
          {
            Sid      = "RequireProjectNameTag"
            Effect   = "Deny"
            Action   = var.tagged_creation_actions
            Resource = "*"
            Condition = {
              Null = {
                "aws:RequestTag/${var.required_tag_key}" = "true"
              }
            }
          }
        ]
      })
    }
  }
}

resource "aws_organizations_policy" "this" {
  for_each = local.policies

  name        = each.value.name
  description = each.value.description
  type        = "SERVICE_CONTROL_POLICY"
  content     = each.value.content
}

resource "aws_organizations_policy_attachment" "workloads" {
  for_each = aws_organizations_policy.this

  policy_id = each.value.id
  target_id = var.target_ou_id
}
