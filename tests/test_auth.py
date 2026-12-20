def test_register_and_login(client):
    register = client.post(
        "/api/v1/auth/register",
        json={"email": "maria@example.com", "password": "senha-segura"},
    )
    assert register.status_code == 201
    body = register.json()
    assert body["email"] == "maria@example.com"
    assert body["is_active"] is True
    assert "hashed_password" not in body

    login = client.post(
        "/api/v1/auth/token",
        data={"username": "maria@example.com", "password": "senha-segura"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    assert login.json()["access_token"]


def test_duplicate_email_conflicts(client):
    payload = {"email": "joao@example.com", "password": "senha-segura"}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409


def test_wrong_password_is_rejected(client):
    client.post(
        "/api/v1/auth/register",
        json={"email": "ana@example.com", "password": "senha-segura"},
    )
    response = client.post(
        "/api/v1/auth/token",
        data={"username": "ana@example.com", "password": "errada"},
    )
    assert response.status_code == 401


def test_short_password_is_rejected(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "curta@example.com", "password": "123"},
    )
    assert response.status_code == 422


def test_protected_endpoint_requires_token(client):
    response = client.post("/api/v1/reports/generate", json={"report_type": "sales_csv"})
    assert response.status_code == 401


def test_invalid_token_is_rejected(client):
    response = client.get(
        "/api/v1/reports/00000000-0000-0000-0000-000000000000/status",
        headers={"Authorization": "Bearer token-invalido"},
    )
    assert response.status_code == 401
