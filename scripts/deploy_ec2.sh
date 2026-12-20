#!/usr/bin/env bash
# Deploy manual na EC2 com imagens do ECR (o CD faz o mesmo via GitHub Actions).
#
# Pré-requisitos no servidor: Docker + AWS CLI + repositório com infra/docker-compose.prod.yml
# e infra/.env configurado.
#
# Uso:
#   EC2_HOST=ec2-user@1.2.3.4 \
#   ECR_REGISTRY=123456789012.dkr.ecr.us-east-1.amazonaws.com \
#   IMAGE_TAG=$(git rev-parse --short HEAD) \
#   ./scripts/deploy_ec2.sh
set -euo pipefail

EC2_HOST="${EC2_HOST:?defina EC2_HOST=ec2-user@IP}"
ECR_REGISTRY="${ECR_REGISTRY:?defina ECR_REGISTRY=<conta>.dkr.ecr.<região>.amazonaws.com}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
AWS_REGION="${AWS_REGION:-us-east-1}"
KEY_FILE="${KEY_FILE:-$HOME/.ssh/my-key.pem}"
APP_DIR="${APP_DIR:-/home/ec2-user/report-generator-api}"

echo "Deploy de $ECR_REGISTRY (tag $IMAGE_TAG) em $EC2_HOST"

# Garante o compose de produção no servidor (o .env é gerenciado lá).
ssh -i "$KEY_FILE" "$EC2_HOST" "mkdir -p $APP_DIR/infra"
scp -i "$KEY_FILE" "$(cd "$(dirname "$0")/.." && pwd)/infra/docker-compose.prod.yml" \
  "$EC2_HOST:$APP_DIR/infra/docker-compose.prod.yml"

ssh -i "$KEY_FILE" "$EC2_HOST" \
  "set -e
   aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $ECR_REGISTRY
   cd $APP_DIR/infra
   ECR_REGISTRY=$ECR_REGISTRY IMAGE_TAG=$IMAGE_TAG docker compose -f docker-compose.prod.yml pull
   # Migração roda uma vez, antes de subir as réplicas da API.
   ECR_REGISTRY=$ECR_REGISTRY IMAGE_TAG=$IMAGE_TAG docker compose -f docker-compose.prod.yml run --rm --no-deps api alembic upgrade head
   ECR_REGISTRY=$ECR_REGISTRY IMAGE_TAG=$IMAGE_TAG docker compose -f docker-compose.prod.yml up -d
   docker compose -f docker-compose.prod.yml ps"

echo "Deploy concluído: http://${EC2_HOST#*@}"
