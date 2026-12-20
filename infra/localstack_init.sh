#!/usr/bin/env bash
# Cria a fila SQS principal (com DLQ) e o bucket S3 no LocalStack.
# Rodado pelo serviço localstack-init do docker-compose (imagem amazon/aws-cli).
set -euo pipefail

ENDPOINT_URL="${AWS_ENDPOINT_URL:-http://localstack:4566}"
QUEUE_NAME="${SQS_QUEUE_NAME:-report-generation-queue}"
BUCKET_NAME="${S3_BUCKET:-report-outputs}"
MAX_RECEIVE_COUNT="${MAX_RECEIVE_COUNT:-3}"

aws_local() {
  aws --endpoint-url "$ENDPOINT_URL" "$@"
}

echo "Inicializando LocalStack em $ENDPOINT_URL"

# Fila de dead-letter: mensagens que falharem MAX_RECEIVE_COUNT vezes vão para cá.
aws_local sqs create-queue --queue-name "${QUEUE_NAME}-dlq" >/dev/null
DLQ_URL=$(aws_local sqs get-queue-url --queue-name "${QUEUE_NAME}-dlq" --query QueueUrl --output text)
DLQ_ARN=$(aws_local sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names QueueArn \
  --query 'Attributes.QueueArn' --output text)

aws_local sqs create-queue \
  --queue-name "$QUEUE_NAME" \
  --attributes "{\"VisibilityTimeout\":\"300\",\"RedrivePolicy\":\"{\\\"deadLetterTargetArn\\\":\\\"$DLQ_ARN\\\",\\\"maxReceiveCount\\\":\\\"$MAX_RECEIVE_COUNT\\\"}\"}" \
  >/dev/null

aws_local s3 mb "s3://$BUCKET_NAME" 2>/dev/null || echo "Bucket s3://$BUCKET_NAME já existe"

echo "Pronto: fila $QUEUE_NAME (+ $QUEUE_NAME-dlq) e bucket $BUCKET_NAME"
