from uuid import uuid4

from shared.models import ReportType


def _create_report_type(session_factory) -> None:
    with session_factory() as session:
        session.add(ReportType(slug="sales_csv", name="Vendas (CSV)"))
        session.commit()


def test_generate_and_check_status(client, session_factory):
    _create_report_type(session_factory)

    response = client.post("/api/v1/reports/generate", json={"report_type": "sales_csv"})
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    task_id = body["task_id"]

    status_response = client.get(f"/api/v1/reports/{task_id}/status")
    assert status_response.status_code == 200
    status_body = status_response.json()
    assert status_body["task_id"] == task_id
    assert status_body["status"] == "queued"
    assert status_body["progress"] == 0


def test_generate_unknown_report_type(client):
    response = client.post("/api/v1/reports/generate", json={"report_type": "nao-existe"})
    assert response.status_code == 404


def test_download_before_completion_conflicts(client, session_factory):
    _create_report_type(session_factory)

    task_id = client.post(
        "/api/v1/reports/generate", json={"report_type": "sales_csv"}
    ).json()["task_id"]

    response = client.get(f"/api/v1/reports/{task_id}/download")
    assert response.status_code == 409


def test_status_unknown_task_returns_404(client):
    response = client.get(f"/api/v1/reports/{uuid4()}/status")
    assert response.status_code == 404
