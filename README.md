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
- **Autenticação JWT** (argon2 para senhas) e relatórios sempre filtrados pelo dono (`user_id`).
- **`shared/`**: config, modelos e clientes AWS usados pela API, worker, scripts e Alembic, evitando duplicação.

## Estrutura

```
report-generator-api/
├── api/                 # serviço FastAPI
│   └── app/
│       ├── core/        # dependências (DB), Redis async e segurança (JWT/senha)
│       ├── routers/     # health, auth, reports, websocket
│       ├── schemas/     # modelos Pydantic
│       └── services/    # fila, storage, progresso
├── worker/              # consumidor SQS
│   ├── Dockerfile
│   ├── Dockerfile.lambda # worker como Lambda container
│   ├── lambda_handler.py # trigger SQS com partial batch
│   └── src/             # main (loop), geradores, S3, progresso
├── shared/              # config, models SQLAlchemy, enums, clientes AWS
├── infra/               # docker-compose.yml + localstack_init.sh
├── migrations/          # Alembic
├── scripts/             # seed_data.py, deploy_ec2.sh
├── tests/               # pytest
├── alembic.ini
├── Dockerfile(s) em api/ e worker/
└── Makefile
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
| POST | `/api/v1/reports/generate` | Solicita a geração (202) 🔒 |
| GET | `/api/v1/reports/{task_id}/status` | Status + progresso 🔒 |
| GET | `/api/v1/reports/{task_id}/download` | URL assinada (409 se não estiver pronto) 🔒 |
| WS | `/ws/{task_id}?token=` | Progresso em tempo real (Pub/Sub) 🔒 |
| GET | `/health/live` | Processo vivo |
| GET | `/health/ready` | DB e Redis acessíveis |

Tipos de relatório disponíveis após o seed: `sales_csv`, `sales_xlsx`, `sales_pdf`.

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

```bash
EC2_HOST=ec2-user@1.2.3.4 KEY_FILE=~/.ssh/minha-chave.pem ./scripts/deploy_ec2.sh
```

O script envia o código via `rsync` e sobe o compose no servidor. Em produção, o ideal é o CI buildar a imagem, publicar no ECR e a EC2 apenas fazer `pull`.

## CI/CD (GitHub Actions)

| Workflow | Gatilho | O que faz |
|----------|---------|-----------|
| `ci.yml` | push em `main` e pull requests | ruff + pytest e build das imagens da API e do worker (sem push) |
| `cd.yml` | push em `main` (ou manual) | build e push das imagens para o ECR com tag `latest` e `github.sha` |

O CD usa **OIDC** (sem chaves estáticas). Configure no repositório:

- Secret `AWS_ROLE_ARN`: role com trust policy para o provedor OIDC do GitHub e permissão de push no ECR.
- Variables (opcionais): `AWS_REGION`, `ECR_API_REPOSITORY`, `ECR_WORKER_REPOSITORY`.

Pré-requisitos na AWS: os repositórios ECR precisam existir antes do primeiro push.

## Worker como Lambda (container)

```bash
docker build -f worker/Dockerfile.lambda -t report-generator-worker-lambda .
# publique no ECR e crie a função Lambda apontando para a imagem
```

Na função, configure o trigger SQS com **Report batch item failures** habilitado (o handler devolve `batchItemFailures`), `batchSize` pequeno e timeout maior que o visibility timeout da fila. Em Lambda o pool de conexões do banco usa `NullPool` automaticamente. Limites: 15 min por execução e cold start; para relatórios longos prefira ECS/Fargate. Redis/Postgres em VPC exigem NAT ou VPC endpoints.

## Próximos passos

- Testes de integração ponta a ponta (LocalStack + Postgres no CI).
- Métricas (Prometheus/CloudWatch), logs estruturados e tracing.
- Deploy contínuo: da ECR para EC2/ECS no CD e infraestrutura com Terraform.
- Observabilidade de produção e alarmes na DLQ.
