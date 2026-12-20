#!/usr/bin/env bash
# Deploy simples em EC2 (Linux). Prefira CI publicando no ECR + pull no servidor.
# Uso: EC2_HOST=ec2-user@1.2.3.4 KEY_FILE=~/.ssh/key.pem ./scripts/deploy_ec2.sh
set -euo pipefail

EC2_HOST="${EC2_HOST:?defina EC2_HOST=ec2-user@IP}"
KEY_FILE="${KEY_FILE:-$HOME/.ssh/my-key.pem}"
APP_DIR="${APP_DIR:-/home/ec2-user/report-generator-api}"
LOCAL_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "Iniciando deploy em $EC2_HOST"

# 1. Prepara o servidor (Docker + git).
ssh -i "$KEY_FILE" "$EC2_HOST" 'sudo yum update -y && sudo yum install -y docker git && sudo systemctl enable --now docker'

# 2. Envia o código (sem .git, venv, caches etc.).
rsync -az --delete \
  --exclude '.git' --exclude '.venv' --exclude '__pycache__' --exclude '.env' \
  -e "ssh -i $KEY_FILE" "$LOCAL_DIR/" "$EC2_HOST:$APP_DIR/"

# 3. Sobe os containers no servidor.
ssh -i "$KEY_FILE" "$EC2_HOST" "cd $APP_DIR/infra && sudo docker compose up -d --build && sudo docker compose ps"

echo "Deploy concluído: http://${EC2_HOST#*@}:8000"
