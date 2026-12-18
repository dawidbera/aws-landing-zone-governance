data "aws_caller_identity" "current" {}

data "aws_partition" "current" {}

data "aws_iam_policy_document" "kms_budget_alerts" {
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

  statement {
    sid    = "AllowBudgetsAndSnsUseOfKey"
    effect = "Allow"
    actions = [
      "kms:Decrypt",
      "kms:GenerateDataKey*",
    ]
    resources = ["*"]

    principals {
      type = "Service"
      identifiers = [
        "budgets.amazonaws.com",
        "sns.amazonaws.com",
      ]
    }
  }
}

resource "aws_kms_key" "budget_alerts" {
  description             = "CMK for encrypting FinOps AWS Budgets SNS alert topic"
  deletion_window_in_days = 7
  enable_key_rotation     = true
  policy                  = data.aws_iam_policy_document.kms_budget_alerts.json
}

resource "aws_kms_alias" "budget_alerts" {
  name          = "alias/finops-budget-alerts"
  target_key_id = aws_kms_key.budget_alerts.key_id
}

resource "aws_sns_topic" "budget_alerts" {
  name              = var.sns_topic_name
  kms_master_key_id = aws_kms_key.budget_alerts.arn
}

data "aws_iam_policy_document" "budget_alerts_topic_policy" {
  statement {
    sid     = "AllowBudgetsPublish"
    effect  = "Allow"
    actions = ["SNS:Publish"]
    resources = [
      aws_sns_topic.budget_alerts.arn,
    ]

    principals {
      type        = "Service"
      identifiers = ["budgets.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }
}

resource "aws_sns_topic_policy" "budget_alerts" {
  arn    = aws_sns_topic.budget_alerts.arn
  policy = data.aws_iam_policy_document.budget_alerts_topic_policy.json
}

resource "aws_sqs_queue" "budget_alerts_log" {
  name                    = var.sqs_queue_name
  sqs_managed_sse_enabled = true
}

data "aws_iam_policy_document" "budget_alerts_sqs_policy" {
  statement {
    sid     = "AllowSnsDelivery"
    effect  = "Allow"
    actions = ["SQS:SendMessage"]
    resources = [
      aws_sqs_queue.budget_alerts_log.arn,
    ]

    principals {
      type        = "Service"
      identifiers = ["sns.amazonaws.com"]
    }

    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_sns_topic.budget_alerts.arn]
    }
  }
}

resource "aws_sqs_queue_policy" "budget_alerts_log" {
  queue_url = aws_sqs_queue.budget_alerts_log.id
  policy    = data.aws_iam_policy_document.budget_alerts_sqs_policy.json
}

resource "aws_sns_topic_subscription" "sqs_log" {
  topic_arn            = aws_sns_topic.budget_alerts.arn
  protocol             = "sqs"
  endpoint             = aws_sqs_queue.budget_alerts_log.arn
  raw_message_delivery = true

  depends_on = [aws_sqs_queue_policy.budget_alerts_log]
}

resource "aws_sns_topic_subscription" "email" {
  count     = var.alert_email != "" ? 1 : 0
  topic_arn = aws_sns_topic.budget_alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

resource "aws_budgets_budget" "monthly" {
  name         = var.budget_name
  account_id   = data.aws_caller_identity.current.account_id
  budget_type  = "COST"
  limit_amount = var.limit_amount
  limit_unit   = var.limit_unit
  time_unit    = var.time_unit

  dynamic "cost_filter" {
    for_each = var.project_name_filter != "" ? [1] : []
    content {
      name   = "TagKeyValue"
      values = ["ProjectName$${var.project_name_filter}"]
    }
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = var.threshold_percentage
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_sns_topic_arns  = [aws_sns_topic.budget_alerts.arn]
    subscriber_email_addresses = var.alert_email != "" ? [var.alert_email] : []
  }

  depends_on = [aws_sns_topic_policy.budget_alerts]
}
