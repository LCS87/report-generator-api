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
