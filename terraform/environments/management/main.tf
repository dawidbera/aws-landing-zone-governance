module "organization" {
  source = "../../modules/organization"

  organization_name = var.project_name
}

module "scp" {
  source = "../../modules/scp"

  target_ou_id = module.organization.workloads_ou_id
}

module "budgets" {
  source = "../../modules/budgets"
}
