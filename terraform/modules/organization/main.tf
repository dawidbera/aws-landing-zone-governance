resource "aws_organizations_organization" "this" {
  feature_set          = "ALL"
  enabled_policy_types = var.enabled_policy_types
}

locals {
  root_id = aws_organizations_organization.this.roots[0].id

  organizational_units = {
    workloads       = "Workloads"
    security        = "Security"
    shared_services = "SharedServices"
  }

  accounts = {
    workloads-dev = {
      name  = "workloads-dev"
      email = "workloads-dev@${var.account_email_domain}"
      ou    = "workloads"
      role  = "Dev"
    }
    workloads-test = {
      name  = "workloads-test"
      email = "workloads-test@${var.account_email_domain}"
      ou    = "workloads"
      role  = "Test"
    }
    workloads-prod = {
      name  = "workloads-prod"
      email = "workloads-prod@${var.account_email_domain}"
      ou    = "workloads"
      role  = "Prod"
    }
    security = {
      name  = "security"
      email = "security@${var.account_email_domain}"
      ou    = "security"
      role  = "Security"
    }
    shared-services = {
      name  = "shared-services"
      email = "shared-services@${var.account_email_domain}"
      ou    = "shared_services"
      role  = "SharedServices"
    }
  }
}

resource "aws_organizations_organizational_unit" "this" {
  for_each = local.organizational_units

  name      = each.value
  parent_id = local.root_id
}

resource "aws_organizations_account" "this" {
  for_each = local.accounts

  name      = each.value.name
  email     = each.value.email
  parent_id = aws_organizations_organizational_unit.this[each.value.ou].id

  tags = {
    LandingZoneRole = each.value.role
    Organization    = var.organization_name
  }
}
