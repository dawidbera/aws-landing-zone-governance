variable "budget_name" {
  description = "Name of the monthly AWS FinOps cost budget."
  type        = string
  default     = "enterprise-monthly-finops-guardrail"
}

variable "limit_amount" {
  description = "Monthly budget limit amount."
  type        = string
  default     = "10"
}

variable "limit_unit" {
  description = "Currency unit for the budget limit."
  type        = string
  default     = "USD"
}

variable "time_unit" {
  description = "Budget evaluation period."
  type        = string
  default     = "MONTHLY"
}

variable "threshold_percentage" {
  description = "Budget spend percentage threshold triggering SNS alerts."
  type        = number
  default     = 80
}

variable "sns_topic_name" {
  description = "Name of the SNS topic receiving AWS Budgets alert notifications."
  type        = string
  default     = "finops-budget-alerts"
}

variable "sqs_queue_name" {
  description = "Name of the SQS queue subscribed to budget alerts for deterministic verification."
  type        = string
  default     = "finops-budget-alerts-log"
}

variable "alert_email" {
  description = "Email endpoint subscribed to the FinOps budget alert SNS topic (empty to skip)."
  type        = string
  default     = "finops-alerts@example.com"
}

variable "project_name_filter" {
  description = "Optional ProjectName tag value to scope the budget via TagKeyValue cost filter."
  type        = string
  default     = ""
}
