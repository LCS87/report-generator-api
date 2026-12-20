def test_request_id_header(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.headers["X-Request-ID"]


def test_request_id_is_propagated(client):
    response = client.get("/health/live", headers={"X-Request-ID": "abc-123"})
    assert response.headers["X-Request-ID"] == "abc-123"


def test_metrics_endpoint(client):
    client.get("/health/live")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
