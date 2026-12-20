locals {
  name = var.project_name
  tags = {
    Project   = var.project_name
    ManagedBy = "terraform"
  }
}

# --- ECR (nomes batem com os defaults do cd.yml) ------------------------------

resource "aws_ecr_repository" "api" {
  name                 = "${local.name}-api"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = local.tags
}

resource "aws_ecr_repository" "worker" {
  name                 = "${local.name}-worker"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = local.tags
}

# --- S3 para os relatórios -----------------------------------------------------

resource "aws_s3_bucket" "reports" {
  bucket_prefix = "${local.name}-reports-"

  tags = local.tags
}

resource "aws_s3_bucket_public_access_block" "reports" {
  bucket = aws_s3_bucket.reports.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "reports" {
  bucket = aws_s3_bucket.reports.id

  versioning_configuration {
    status = "Enabled"
  }
}

# --- SQS (nomes batem com os defaults da aplicação e do LocalStack) ------------

resource "aws_sqs_queue" "dlq" {
  name                      = "report-generation-queue-dlq"
  message_retention_seconds = 1209600 # 14 dias
}

resource "aws_sqs_queue" "reports" {
  name                       = "report-generation-queue"
  visibility_timeout_seconds = 300

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 3
  })
}
