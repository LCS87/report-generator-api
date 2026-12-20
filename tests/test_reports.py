from uuid import uuid4

from shared.models import ReportType


def _create_report_type(session_factory) -> None:
    with session_factory() as session:
        session.add(ReportType(slug="sales_csv", name="Vendas (CSV)"))
        session.commit()


def test_generate_and_check_status(client, session_factory, auth_headers):
    _create_report_type(session_factory)
    headers = auth_headers()

    response = client.post(
        "/api/v1/reports/generate",
        json={"report_type": "sales_csv"},
        headers=headers,
    )
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    task_id = body["task_id"]

    status_response = client.get(f"/api/v1/reports/{task_id}/status", headers=headers)
    assert status_response.status_code == 200
    status_body = status_response.json()
    assert status_body["task_id"] == task_id
    assert status_body["status"] == "queued"
    assert status_body["progress"] == 0


def test_generate_unknown_report_type(client, auth_headers):
    response = client.post(
        "/api/v1/reports/generate",
        json={"report_type": "nao-existe"},
        headers=auth_headers(),
    )
    assert response.status_code == 404


def test_download_before_completion_conflicts(client, session_factory, auth_headers):
    _create_report_type(session_factory)
    headers = auth_headers()

    task_id = client.post(
        "/api/v1/reports/generate",
        json={"report_type": "sales_csv"},
        headers=headers,
    ).json()["task_id"]

    response = client.get(f"/api/v1/reports/{task_id}/download", headers=headers)
    assert response.status_code == 409


def test_status_unknown_task_returns_404(client, auth_headers):
    response = client.get(f"/api/v1/reports/{uuid4()}/status", headers=auth_headers())
    assert response.status_code == 404


def test_cannot_access_another_users_report(client, session_factory, auth_headers):
    _create_report_type(session_factory)
    owner_headers = auth_headers()
    other_headers = auth_headers()

    task_id = client.post(
        "/api/v1/reports/generate",
        json={"report_type": "sales_csv"},
        headers=owner_headers,
    ).json()["task_id"]

    assert client.get(f"/api/v1/reports/{task_id}/status", headers=other_headers).status_code == 404
    assert (
        client.get(f"/api/v1/reports/{task_id}/download", headers=other_headers).status_code == 404
    )


def test_list_reports_is_paginated_and_scoped_to_user(client, session_factory, auth_headers):
    _create_report_type(session_factory)
    owner_headers = auth_headers()
    other_headers = auth_headers()

    created = {
        client.post(
            "/api/v1/reports/generate",
            json={"report_type": "sales_csv"},
            headers=owner_headers,
        ).json()["task_id"]
        for _ in range(3)
    }
    client.post(
        "/api/v1/reports/generate", json={"report_type": "sales_csv"}, headers=other_headers
    )

    first_page = client.get("/api/v1/reports?limit=2&offset=0", headers=owner_headers).json()
    second_page = client.get("/api/v1/reports?limit=2&offset=2", headers=owner_headers).json()

    assert first_page["total"] == 3
    assert second_page["total"] == 3
    assert len(first_page["items"]) == 2
    assert len(second_page["items"]) == 1
    # Só relatórios do dono, sem repetição entre as páginas.
    returned = {item["task_id"] for item in first_page["items"] + second_page["items"]}
    assert returned == created


def test_list_reports_rejects_invalid_pagination(client, auth_headers):
    assert client.get("/api/v1/reports?limit=0", headers=auth_headers()).status_code == 422
