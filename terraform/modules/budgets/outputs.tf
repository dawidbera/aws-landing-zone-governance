output "budget_name" {
  description = "Name of the configured monthly AWS Budget."
  value       = aws_budgets_budget.monthly.name
}

output "budget_arn" {
  description = "ARN of the configured monthly AWS Budget."
  value       = aws_budgets_budget.monthly.arn
}

output "sns_topic_arn" {
  description = "ARN of the SNS topic for budget alerts."
  value       = aws_sns_topic.budget_alerts.arn
}

output "sns_topic_name" {
  description = "Name of the SNS topic for budget alerts."
  value       = aws_sns_topic.budget_alerts.name
}

output "sqs_queue_url" {
  description = "URL of the SQS alert log queue subscribed to budget notifications."
  value       = aws_sqs_queue.budget_alerts_log.url
}

output "sqs_queue_arn" {
  description = "ARN of the SQS alert log queue subscribed to budget notifications."
  value       = aws_sqs_queue.budget_alerts_log.arn
}
