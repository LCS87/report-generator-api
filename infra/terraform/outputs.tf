output "ecr_api_repository_url" {
  value = aws_ecr_repository.api.repository_url
}

output "ecr_worker_repository_url" {
  value = aws_ecr_repository.worker.repository_url
}

output "s3_bucket" {
  value = aws_s3_bucket.reports.bucket
}

output "sqs_queue_url" {
  value = aws_sqs_queue.reports.url
}

output "sqs_queue_arn" {
  value = aws_sqs_queue.reports.arn
}

output "sqs_dlq_arn" {
  value = aws_sqs_queue.dlq.arn
}

output "alerts_topic_arn" {
  value = aws_sns_topic.alerts.arn
}

output "dashboard_name" {
  value = aws_cloudwatch_dashboard.main.dashboard_name
}
