"""Popula o banco com os tipos de relatório disponíveis.

Uso (com o compose rodando):
    docker compose -f infra/docker-compose.yml exec api python -m scripts.seed_data
"""

from sqlalchemy import select

from shared.db import SessionLocal
from shared.models import ReportType

REPORT_TYPES = [
    {
        "slug": "sales_csv",
        "name": "Vendas (CSV)",
        "description": "Relatório de vendas sintético em CSV, gerado em chunks.",
    },
    {
        "slug": "sales_xlsx",
        "name": "Vendas (Excel)",
        "description": "Mesmo dados em XLSX, escrito em modo write-only.",
    },
    {
        "slug": "sales_pdf",
        "name": "Resumo de vendas (PDF)",
        "description": "Resumo agregado por produto em PDF.",
    },
]


def main() -> None:
    with SessionLocal() as session:
        for data in REPORT_TYPES:
            exists = session.scalar(select(ReportType).where(ReportType.slug == data["slug"]))
            if exists is not None:
                print(f"Tipo '{data['slug']}' já existe, pulando")
                continue
            session.add(ReportType(**data))
            print(f"Tipo '{data['slug']}' criado")
        session.commit()
    print("Seed concluído")


if __name__ == "__main__":
    main()
