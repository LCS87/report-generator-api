import itertools

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import shared.models  # noqa: F401  (registra as tabelas)
from api.app.core.deps import get_db
from api.app.main import app
from shared.db import Base


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture()
def client(session_factory, monkeypatch):
    def override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    # Não toca em SQS/Redis reais nos testes unitários.
    monkeypatch.setattr("api.app.routers.reports.enqueue_report", lambda task_id: None)

    async def fake_read_progress(task_id: str) -> dict:
        return {}

    monkeypatch.setattr("api.app.routers.reports.read_progress", fake_read_progress)

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers(client):
    """Cria usuários únicos e devolve o header Authorization."""
    counter = itertools.count()

    def _create(email: str | None = None, password: str = "senha12345") -> dict:
        email = email or f"user{next(counter)}@example.com"
        register = client.post(
            "/api/v1/auth/register", json={"email": email, "password": password}
        )
        assert register.status_code == 201, register.text

        token = client.post(
            "/api/v1/auth/token", data={"username": email, "password": password}
        )
        assert token.status_code == 200, token.text
        return {"Authorization": f"Bearer {token.json()['access_token']}"}

    return _create
