variable "aws_region" {
  description = "Primary AWS region for the simulated Workloads/Dev account."
  type        = string
  default     = "us-east-1"
}

variable "aws_access_key" {
  description = "Dummy AWS access key for LocalStack."
  type        = string
  default     = "test"
}

variable "aws_secret_key" {
  description = "Dummy AWS secret key for LocalStack."
  type        = string
  default     = "test"
}

variable "localstack_endpoint" {
  description = "LocalStack edge endpoint URL."
  type        = string
  default     = "http://localhost:4566"
}

variable "project_name" {
  description = "Mandatory ProjectName governance tag value for Java Backend (Proj 1)."
  type        = string
  default     = "proj1-java-backend"
}
