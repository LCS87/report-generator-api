import csv
import random
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

ProgressCallback = Callable[[int], None]

TOTAL_ROWS = 10_000
CHUNK_ROWS = 500


def generate_sales_report(destination: Path, on_progress: ProgressCallback) -> Path:
    """Gera um CSV de vendas em chunks, reportando progresso de 0 a 100.

    No futuro este módulo pode ganhar outros geradores (Excel, PDF) por slug de
    tipo de relatório; a interface `on_progress` continua a mesma.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)
    products = ["Notebook", "Mouse", "Teclado", "Monitor", "Headset"]
    start = date(2026, 1, 1)

    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["order_id", "order_date", "customer", "product", "quantity", "unit_price", "total"]
        )
        for index in range(TOTAL_ROWS):
            quantity = rng.randint(1, 5)
            unit_price = round(rng.uniform(50, 5000), 2)
            writer.writerow(
                [
                    index + 1,
                    start + timedelta(days=rng.randint(0, 364)),
                    f"Cliente {rng.randint(1, 800):04d}",
                    rng.choice(products),
                    quantity,
                    unit_price,
                    round(quantity * unit_price, 2),
                ]
            )
            if index % CHUNK_ROWS == 0:
                on_progress(min(int(index / TOTAL_ROWS * 100), 99))

    on_progress(100)
    return destination
