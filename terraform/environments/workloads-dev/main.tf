data "aws_caller_identity" "current" {}

data "aws_partition" "current" {}

data "aws_iam_policy_document" "kms_workloads_dev" {
  statement {
    sid       = "EnableRootKeyAdministration"
    effect    = "Allow"
    actions   = ["kms:*"]
    resources = ["*"]

    principals {
      type        = "AWS"
      identifiers = ["arn:${data.aws_partition.current.partition}:iam::${data.aws_caller_identity.current.account_id}:root"]
    }
  }
}

resource "aws_kms_key" "workloads_dev" {
  description             = "CMK for Workloads/Dev Java Backend (Proj 1) S3 artifacts"
  deletion_window_in_days = 7
  enable_key_rotation     = true
  policy                  = data.aws_iam_policy_document.kms_workloads_dev.json
}

resource "aws_kms_alias" "workloads_dev" {
  name          = "alias/proj1-java-backend-s3"
  target_key_id = aws_kms_key.workloads_dev.key_id
}

#checkov:skip=CKV_AWS_144:Cross-region replication is omitted in single-region LocalStack simulation.
resource "aws_s3_bucket" "app_artifacts" {
  bucket        = "proj1-java-backend-artifacts-000000000000"
  force_destroy = true

  tags = {
    ProjectName = var.project_name
  }
}

resource "aws_s3_bucket_public_access_block" "app_artifacts" {
  bucket = aws_s3_bucket.app_artifacts.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "app_artifacts" {
  bucket = aws_s3_bucket.app_artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "app_artifacts" {
  bucket = aws_s3_bucket.app_artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = aws_kms_key.workloads_dev.arn
      sse_algorithm     = "aws:kms"
    }
    bucket_key_enabled = true
  }
}
