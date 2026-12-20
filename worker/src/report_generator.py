import csv
import random
from collections import defaultdict
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ProgressCallback = Callable[[int], None]

TOTAL_ROWS = 10_000
CHUNK_ROWS = 500
PRODUCTS = ["Notebook", "Mouse", "Teclado", "Monitor", "Headset"]
HEADER = ["order_id", "order_date", "customer", "product", "quantity", "unit_price", "total"]


def _iter_sales_rows() -> Iterator[tuple]:
    """Fonte única de dados sintéticos, consumida em streaming por cada formato."""
    rng = random.Random(42)
    start = date(2026, 1, 1)
    for index in range(TOTAL_ROWS):
        quantity = rng.randint(1, 5)
        unit_price = round(rng.uniform(50, 5000), 2)
        yield (
            index + 1,
            (start + timedelta(days=rng.randint(0, 364))).isoformat(),
            f"Cliente {rng.randint(1, 800):04d}",
            rng.choice(PRODUCTS),
            quantity,
            unit_price,
            round(quantity * unit_price, 2),
        )


def _tick(index: int, on_progress: ProgressCallback) -> None:
    if index % CHUNK_ROWS == 0:
        on_progress(min(int(index / TOTAL_ROWS * 100), 99))


def generate_sales_csv(destination: Path, on_progress: ProgressCallback) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        for index, row in enumerate(_iter_sales_rows()):
            writer.writerow(row)
            _tick(index, on_progress)
    on_progress(100)
    return destination


def generate_sales_excel(destination: Path, on_progress: ProgressCallback) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    # write_only mantém a memória baixa mesmo com muitas linhas.
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Vendas")
    sheet.append(HEADER)
    for index, row in enumerate(_iter_sales_rows()):
        sheet.append(list(row))
        _tick(index, on_progress)
    workbook.save(destination)
    on_progress(100)
    return destination


def generate_sales_pdf(destination: Path, on_progress: ProgressCallback) -> Path:
    """Resumo agregado por produto: um PDF com 10k linhas não seria útil."""
    totals: dict[str, float] = defaultdict(float)
    items: dict[str, int] = defaultdict(int)
    for row in _iter_sales_rows():
        product = row[3]
        items[product] += row[4]
        totals[product] += row[6]
    on_progress(50)

    destination.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    data = [["Produto", "Itens", "Receita (R$)"]]
    data += [
        [product, str(items[product]), f"{totals[product]:,.2f}"]
        for product in sorted(totals)
    ]
    table = Table(data, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f4f6")]),
            ]
        )
    )

    document = SimpleDocTemplate(str(destination), pagesize=A4, title="Resumo de vendas")
    document.build(
        [
            Paragraph("Resumo de vendas", styles["Title"]),
            Spacer(1, 12),
            table,
        ]
    )
    on_progress(100)
    return destination


GENERATORS: dict[str, Callable[[Path, ProgressCallback], Path]] = {
    "sales_csv": generate_sales_csv,
    "sales_xlsx": generate_sales_excel,
    "sales_pdf": generate_sales_pdf,
}

EXTENSIONS: dict[str, str] = {
    "sales_csv": ".csv",
    "sales_xlsx": ".xlsx",
    "sales_pdf": ".pdf",
}


def generate_report(report_type: str, destination: Path, on_progress: ProgressCallback) -> Path:
    """Despacha a geração pelo slug do tipo de relatório."""
    generator = GENERATORS.get(report_type)
    if generator is None:
        raise ValueError(f"Tipo de relatório não suportado: {report_type}")
    return generator(destination, on_progress)
