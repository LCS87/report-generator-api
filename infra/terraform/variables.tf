variable "aws_region" {
  description = "Região da AWS."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Prefixo dos recursos (ECR, S3...)."
  type        = string
  default     = "report-generator"
}
