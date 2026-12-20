# report-generator-api

[![CI](https://github.com/LCS87/report-generator-api/actions/workflows/ci.yml/badge.svg)](https://github.com/LCS87/report-generator-api/actions/workflows/ci.yml)

API de geração assíncrona de relatórios: o cliente pede o relatório, o processamento pesado roda em um worker fora do request HTTP, e o resultado fica no S3 para download por URL assinada.

**Stack:** FastAPI · PostgreSQL · Redis · SQS · S3 · Docker Compose · LocalStack (dev) · AWS (prod) · pytest · Alembic

## Como funciona

```
POST /api/v1/reports/generate
        │
        ▼
   [ FastAPI ] ── pedido ──▶ Postgres (status = queued)
        │
        └── enfileira {report_request_id} ──▶ SQS (+ DLQ)
                                                  │
                                                  ▼
                                            [ Worker ]
                                              │  ▼ status/progresso no Redis (hash + TTL)
                                              │  ▼ publica no canal Pub/Sub
                                              │  ▼ gera o arquivo (CSV/Excel/PDF)
                                              ▼
                                            S3 ──▶ URL pré-assinada no /download
                                                  │
      WebSocket /ws/{task_id} ◀── Pub/Sub ────────┘
```

Decisões importantes:

- **Postgres é a fonte da verdade**; o Redis é só cache de progresso (TTL) e canal de notificação.
- **Idempotência**: o SQS entrega *ao menos uma vez*; o worker ignora mensagens de pedidos já concluídos.
- **Retry + DLQ**: falha volta para a fila até 3 tentativas; depois vai para a DLQ.
- **URL assinada sob demanda**: nunca é salva no banco (ela expira).
- **CSV em streaming direto para o S3** (multipart), sem arquivo temporário; `REPORT_ROWS` controla o volume gerado.
- **Autenticação JWT** (argon2 para senhas) e relatórios sempre filtrados pelo dono (`user_id`).
- **`shared/`**: config, modelos e clientes AWS usados pela API, worker, scripts e Alembic, evitando duplicação.

## Estrutura

```
report-generator-api/
├── .github/             # workflows de CI/CD
├── api/                 # serviço FastAPI
│   ├── Dockerfile
│   └── app/
│       ├── core/        # dependências (DB), Redis async, segurança e observabilidade
│       ├── routers/     # health, auth, reports, websocket
│       ├── schemas/     # modelos Pydantic
│       └── services/    # fila, storage, progresso
├── worker/              # consumidor SQS
│   ├── Dockerfile
│   ├── Dockerfile.lambda # worker como Lambda container
│   ├── lambda_handler.py # trigger SQS com partial batch
│   └── src/             # main (loop), geradores, S3, progresso
├── shared/              # config, models, enums, clientes AWS, logging e tracing
├── infra/               # compose dev/prod, nginx.conf, localstack_init.sh, terraform/
├── migrations/          # Alembic
├── scripts/             # seed_data.py, deploy_ec2.sh
├── tests/               # pytest (integration/ exige serviços reais)
├── alembic.ini
├── pyproject.toml       # configuração de ruff e pytest
├── Makefile
└── README.md
```

## Rodando localmente (Docker)

```bash
docker compose -f infra/docker-compose.yml up -d --build
docker compose -f infra/docker-compose.yml exec api python -m scripts.seed_data
```

- API: http://localhost:8000 (docs em `/docs`)
- Postgres: `localhost:5432` · Redis: `localhost:6379` · LocalStack: `localhost:4566`

Fluxo de teste:

```bash
# 0. criar usuário e obter o token
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" -d '{"email": "demo@example.com", "password": "senha12345"}'

TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/token \
  -d "username=demo@example.com&password=senha12345" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 1. pedir relatório
curl -X POST http://localhost:8000/api/v1/reports/generate \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"report_type": "sales_csv"}'

# 2. consultar status (use o task_id retornado)
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/v1/reports/<task_id>/status

# 3. baixar quando concluído
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/v1/reports/<task_id>/download
```

WebSocket: `ws://localhost:8000/ws/<task_id>?token=<jwt>` recebe `{status, progress}` em tempo real.

## Endpoints

| Método | Rota | Descrição |
|--------|------|-----------|
| POST | `/api/v1/auth/register` | Cria usuário (201) |
| POST | `/api/v1/auth/token` | Login (form `username`/`password`) → JWT |
| GET | `/api/v1/reports` | Histórico do usuário, paginado (`limit`/`offset`) 🔒 |
| POST | `/api/v1/reports/generate` | Solicita a geração (202) 🔒 |
| GET | `/api/v1/reports/{task_id}/status` | Status + progresso 🔒 |
| GET | `/api/v1/reports/{task_id}/download` | URL assinada (409 se não estiver pronto) 🔒 |
| WS | `/ws/{task_id}?token=` | Progresso em tempo real (Pub/Sub) 🔒 |
| GET | `/health/live` | Processo vivo |
| GET | `/health/ready` | DB e Redis acessíveis |
| GET | `/metrics` | Métricas Prometheus |

Tipos de relatório disponíveis após o seed: `sales_csv`, `sales_xlsx`, `sales_pdf`.

## Observabilidade

- **Métricas Prometheus** em `/metrics` (requests, latência, status) via `prometheus-fastapi-instrumentator`.
- **`X-Request-ID`**: aceito do cliente ou gerado, devolvido no header e em todos os logs do request.
- **Logs em JSON** (uma linha por evento) na API e no worker, com campos extras (`request_id`, `task_id`, `duration_ms`...).
- **Tracing OpenTelemetry** (FastAPI, SQLAlchemy, Redis e boto3) exportado via OTLP quando `OTEL_EXPORTER_OTLP_ENDPOINT` está definido. No compose local o Jaeger está em http://localhost:16686.

## Testes

```bash
pytest -q                 # unitários (sem Docker, sem serviços)
pytest -m integration     # fluxo real API -> SQS -> worker -> S3 -> Postgres/Redis
```

Os testes de integração exigem Postgres, Redis e LocalStack acessíveis (o job `integration` do CI sobe esses serviços, ou use o compose local com as variáveis de ambiente apontando para `localhost`).

## Desenvolvimento sem Docker

```bash
python -m venv .venv && .venv\Scripts\activate    # Windows
pip install -r requirements-dev.txt
cp .env.example .env                             # ajuste os endereços
pytest -q
ruff check .
uvicorn api.app.main:app --reload                 # precisa de Postgres/Redis/SQS acessíveis
```

> No Windows, prefira rodar tudo pelo Docker. O `Makefile` assume um shell Linux (Git Bash/WSL).

## Banco de dados

```bash
alembic upgrade head
alembic revision --autogenerate -m "descrição"
```

## Deploy na EC2

O deploy usa imagens publicadas no ECR. A API roda em **2 réplicas atrás do nginx** (porta 80, com WebSocket), e as migrações rodam uma única vez antes do `up`. No servidor, configure `infra/.env` (base em `infra/.env.prod.example`).

```bash
EC2_HOST=ec2-user@1.2.3.4 \
ECR_REGISTRY=123456789012.dkr.ecr.us-east-1.amazonaws.com \
IMAGE_TAG=$(git rev-parse --short HEAD) \
./scripts/deploy_ec2.sh
```

## CI/CD (GitHub Actions)

| Workflow | Gatilho | O que faz |
|----------|---------|-----------|
| `ci.yml` | push em `main` e pull requests | ruff + pytest; testes de integração com Postgres/Redis/LocalStack; build das imagens |
| `cd.yml` | push em `main` (ou manual) | build e push para o ECR (tag `latest` e `github.sha`) e deploy opcional na EC2 |

O CD usa **OIDC** (sem chaves estáticas). Configure no repositório:

- Secret `AWS_ROLE_ARN`: role com trust policy para o provedor OIDC do GitHub e permissão de push no ECR.
- Variables (opcionais): `AWS_REGION`, `ECR_API_REPOSITORY`, `ECR_WORKER_REPOSITORY`.
- Para o deploy na EC2: secrets `EC2_HOST`, `EC2_USER`, `EC2_SSH_KEY` e a variable `ENABLE_EC2_DEPLOY=true`.

## Terraform

Infraestrutura base (ECR, S3, SQS com DLQ) e observabilidade (alarmes de DLQ/fila parada + dashboard CloudWatch) em `infra/terraform`:

```bash
cd infra/terraform
terraform init
terraform plan -var="alert_email=voce@example.com"
terraform apply
```

Os nomes de ECR e SQS batem com os defaults da aplicação e do `cd.yml`; o bucket S3 é exposto em `terraform output s3_bucket`.

## Worker como Lambda (container)

```bash
docker build -f worker/Dockerfile.lambda -t report-generator-worker-lambda .
# publique no ECR e crie a função Lambda apontando para a imagem
```

Na função, configure o trigger SQS com **Report batch item failures** habilitado (o handler devolve `batchItemFailures`), `batchSize` pequeno e timeout maior que o visibility timeout da fila. Em Lambda o pool de conexões do banco usa `NullPool` automaticamente. Limites: 15 min por execução e cold start; para relatórios longos prefira ECS/Fargate. Redis/Postgres em VPC exigem NAT ou VPC endpoints.

## Pendências e próximos passos

### Dependem de uma conta AWS (não executado ainda)
- `terraform apply` para criar ECR, S3, SQS/DLQ, alarmes e dashboard.
- Primeiro deploy na EC2 e execução do CD no GitHub Actions.
- Autoscaling real (métricas de CPU/fila) em vez de réplicas fixas.
- Backend gerenciado de métricas/traces em produção (hoje o tracing OTLP é opcional).

### Backlog de produto
- Mais tipos de relatório e fontes de dados.
- Retenção/limpeza automática de relatórios antigos (S3 + banco).
- Backend gerenciado de observabilidade.

### Decisões pendentes
- Adicionar um `LICENSE` ao repositório.
- Configurar os secrets/variables do GitHub para o CD: `AWS_ROLE_ARN`, `EC2_HOST`, `EC2_USER`, `EC2_SSH_KEY` e `ENABLE_EC2_DEPLOY=true`.
