from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from mapu_api.core.config import settings

STATEMENT_TIMEOUT_MS = 15_000


class Base(DeclarativeBase):
    pass


def create_database_engine(url: str | None) -> Engine | None:
    if not url:
        return None
    connect_args: dict[str, object] = {}
    if url.startswith("postgresql"):
        connect_args["options"] = f"-c statement_timeout={STATEMENT_TIMEOUT_MS}"
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=10,
        pool_timeout=15,
        pool_recycle=1800,
        connect_args=connect_args,
    )


engine = create_database_engine(settings.database_url)
SessionLocal = (
    sessionmaker(bind=engine, autoflush=False, expire_on_commit=False) if engine else None
)


def get_db() -> Generator[Session, None, None]:
    if SessionLocal is None:
        raise RuntimeError("Database is not configured")
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database() -> bool:
    if engine is None:
        return False
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False
