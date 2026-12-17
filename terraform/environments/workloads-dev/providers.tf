provider "aws" {
  region                      = var.aws_region
  access_key                  = var.aws_access_key
  secret_key                  = var.aws_secret_key
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
  s3_use_path_style           = true

  endpoints {
    organizations = var.localstack_endpoint
    cloudtrail    = var.localstack_endpoint
    s3            = var.localstack_endpoint
    sns           = var.localstack_endpoint
    sqs           = var.localstack_endpoint
    budgets       = var.localstack_endpoint
    configservice = var.localstack_endpoint
    sts           = var.localstack_endpoint
    iam           = var.localstack_endpoint
    kms           = var.localstack_endpoint
  }

  default_tags {
    tags = {
      ProjectName = var.project_name
      Environment = "workloads-dev"
      ManagedBy   = "terraform"
    }
  }
}
