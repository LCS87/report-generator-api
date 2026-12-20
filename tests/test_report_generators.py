import pytest

from worker.src.report_generator import generate_report


@pytest.mark.parametrize(
    ("slug", "suffix"),
    [
        ("sales_csv", ".csv"),
        ("sales_xlsx", ".xlsx"),
        ("sales_pdf", ".pdf"),
    ],
)
def test_generates_supported_formats(tmp_path, slug, suffix):
    progress: list[int] = []
    destination = tmp_path / f"report{suffix}"

    generate_report(slug, destination, progress.append)

    assert destination.exists()
    assert destination.stat().st_size > 0
    assert progress[-1] == 100
    assert all(0 <= value <= 100 for value in progress)


def test_unsupported_type_raises(tmp_path):
    with pytest.raises(ValueError, match="não suportado"):
        generate_report("nao-existe", tmp_path / "report.dat", lambda progress: None)
