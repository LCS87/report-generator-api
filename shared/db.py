import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from shared.config import get_settings


class Base(DeclarativeBase):
    pass


def _engine_kwargs() -> dict:
    kwargs: dict = {"pool_pre_ping": True}
    # Em Lambda cada invocação pode reaproveitar o processo, mas não faz sentido
    # manter conexões de banco no pool entre eventos.
    if os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        kwargs["poolclass"] = NullPool
    return kwargs


engine = create_engine(get_settings().database_url, **_engine_kwargs())
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
